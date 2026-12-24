、"markdown
# Add Post-Scan Trace Build Issues Root-Cause DAG Flow (Original Codebase vs. Scanned Sandbox &Exclusions)

Design and implement an observable **Trace Build Issues Root-Cause DAG Flow** in this codebasethat diagnoses why a **scanned sandboxed project fails to build** after a scan, using the**original codebase on disk** ('ProjectPath' / 'RepoRoot'), the companion **scan skip/exclusionlog** ('*_skipped.log'), **Tech Stack / '.env' exclusion profiles**, and **File Table selectionstate** to prove whether a **scan exclusion rule** or **another divergence reason** is the rootcause-specifically handling cases where the **original codebase builds cleanly ('o' errors)**while the **scanned sandboxed code fails**.while the **scanned sandboxed code fails**.

---

87o ## Architectural Context & Real Failure Modes in This Codebase

1. **Existing Scan & Provenance Artifacts**:
- ‘server/utils.ts'('buildScanRootHeader',‘executeScanGenerator',‘streamScanToFile') embeds‘ProjectPath',‘RepoRoot',‘GitDir',‘Branch',‘Commit','CommitDate',and'CommitMessage' on '<Root ...>' in every generated '.xml' scan (parsed into 'store.meta' via'parseScanXml' in ‘src/utils/engine.ts').
- ‘PosT /api/scan/generate' ('server/index.ts') and ‘'PosT /api/platform/scan' ('server/platform.ts') write a companion '<scanName>_skipped.log' alongside every'<scanName>.xml'(plus ‘scans/scan_skipped.log' and ./scan_skipped.log') via'writeSkipLogToFile' / 'formatSkipLogText', recording every skipped item's ‘itemType' ('DIRECTORY＇|‘FILE'),‘categOry＇('FOLDER_RULE'|‘FILENAME_RULE'|‘EXTENSION_RULE'|'SIZE_LIMIT'|‘UNREADABLE'|‘ERROR'),‘Path',‘Rule',and ‘ReaSOon'.
- ‘server/techStack.ts' defines ‘BASE_STACK_EXCLUSIONs'('universal') and'TECH_STACK_PRoFILEs'('typescript_frontend','javascript_frontend',‘node_backend','python',etc.), persisted/overridden via '.env' ('readEnvStackExclusions' /‘writeEnvExclusions').

2. **Concrete Root Causes Observed when Original Code Builds & Sandbox Fails**:
    **Scan Exclusion Rules ('*_skipped.log' / 'techstack.ts')**:
     - *Excluded Ambient Type / Build Config Files ('FILENAME_RULE')*: 'TECH_STACK_PROFILES.typescript_frontend.files' excludes 'vite-env.d.ts', 'next-env.d.ts','env.d.ts' (breaking 'import.meta.env', Css module imports, and svG/asset module declarationswith 'Ts2339`/ ^Ts2307'),.npmrc＇ ／^.yarnrc.yml'(causing private registry ‘E401'/^E404`during sandbox 'npm install'),‘package-lock.json' /‘yarn.lock' /‘pnpm-lock.yaml'(causingtransitive version drift or 'ERESOLvE'), and '.env' / '.env.template' / 'manifest.json'.
- *Excluded Required Directories ('FOLDER_RULE')*: 'public'(excluded in'typescript_frontend.folders', breaking Vite/webpack/CRA/Storybook ‘staticDirs' or ‘/public/*'imports),‘generated'(excluded in 'node_backend.folders', omitting Prisma/OpenAPI/GraphQLgenerated code).
     - *Excluded Imported Extensions or Binary/Size Skips ('EXTENSION_RULE', 'UNREADABLE', 'SIZE_LIMIT')*:‘BASE_STACK_EXCLUSIONS.extensions' excludes '.Svg','.png',.webp',‘.woff','.woff2','.ttf','.eot','.md','.csv', causing Rollup/Vite/webpack/'tsc' resolution failureswhen '.tsx' or '.css'/'.scss' files statically 'import' or ‘url(...)' them (e.g., 'src/static/fonts/*.woff2' in ‘DIxUI_impact_skipped.log').
     **Non-Exclusion (("other Reason") Divergences**:
- *Unchecked File in Table Selection ('UNCHECKED_IN_SCAN_TABLE')*: File was **not** excluded during scan (it exists in 'store.files'), but is unchecked in 'store.selectedFileIds'or omitted from partial sandbox extraction ('extractvFsToDisk').
- *Monorepo / Parent-Root Escape ('OUTSIDE_SCAN_RooT_MONOREPo')*: ‘ProjectPath' points to asubfolder while 'tsconfig.json' 'extends: "../../tsconfig.base.json"* or workspace packages livehigher up in 'RepoRoot'.
     - *Sandbox Config Patch / Shim Side-Effect ('SANDBOX_CONFIG_PATCH_REGRESSION')*: 'patchViteConfigContent','ensureSandboxViteConfigPatched','ensureFilteredEntrypointShims', or'ensureSandboxIframeBridge' mutated 'vite.config.*' or index.html' in '.vfs_sandbox' in a waythat broke compilation.
- *Dependency / Package-Manager / Prebuild Drift ('DEPENDENCY_OR_TOOLCHAIN_DRIFT')*: Original repo uses pre-existing 'node_modules','yarn'/'pnpm', or a 'prebuild'/'postinstall'codegen step, whereas '.vfs_sandbox' ran 'npm install' with 'cI=true' or skipped 'prebuild'.
- *Git Working-Tree / Commit Drift ('GIT_DRIFT_SINCE_SCAN')*: Original repo on disk switched branches, pulled new commits, or has uncommitted edits compared to '<Root Commit="..."Branch="...">'.
- *Pre-Existing Upstream Build Error ('PRE_EXISTING_SOURCE_ERROR')*: Original codebase alsofails with the identical diagnostic.



## Implementation Requirements

### Phase 1: Backend Root-Cause Diagnostic & Skip-Log Correlation Engine('server/buildRootCauseTracer.ts' & ‘server/index.ts')

Create 'server/buildRootCauseTracer.ts' and register routes in 'server/index.ts':

1. **skip-Log & Stack-Profile Resolver**:
- Implement 'resolveAndParseskipLog(params: { scanPath?: string; projectPath?: string; ctx:ServerContext })':
- Locate the exact companion '<scanstem>_skipped.log' in 'ctx.scansDir' (including nestedplatform folders like 'scans/DevCode/DIxuI_impact_skipped.log'), falling back to'scans/scan_skipped.log' or root 'scan_skipped.log' **only** when its 'Project Root:' headermatches'projectPath'('areFsPathsEqual').
- If no skip log file exists on disk (e.g., loaded from a standalone '.md' bundle) and'projectPath' exists on disk, synthesize an equivalent exclusion map on-the-fly by evaluating'detectTechstacks(projectPath, { envRootDir: ctx.rootDir )' + 'createExclusionChecker(...)'against the original directory tree!
- Map every matched 'rule' back to its owning source ('universal' in'BASE_STACK_EXCLUSIONS', specific stack IDs in 'TECH_STACK_PROFILES' like 'typescript_frontend',

2. **6-Stage Server/Engine Diagnostic Pipeline ('traceBuildFailureRootCause')**:
Implement deterministic execution returning per-stage telemetry, timings, logs, and structured findings:

     **stage 1 - 'locate_origin' ('Origin & Provenance')**:
- Resolve 'originalProjectPath' from request 'projectPath' -> XML '<Root ProjectPath RepoRoot>' -> sibling '.xml' scan matching a loaded '_map.md' / '.md' project name ->'platform_schedules' in 'scanDb' -> explicit error prompting user path selection if unavailableon disk.
     - Inspect Git state of 'originalProjectPath' ('readFastGitMetaFromFs'/'getProjectGitStatusAsync') and compare current 'branch' + 'headCommit' + 'isDirty' against scanmetadata ('meta.branch','meta.commit').
- Load & index the skip log / active exclusion rules by normalized relative path, folderprefix, filename, and extension.

   - **stage 2 - 'sandbox_build' ('Sandbox Build Gate')**:
- Ensure the target sandbox directory in '.vfs_sandbox/<project>_<tag>' reflects the current scanned/checked vFs payload (or materialize an isolated diagnostic sandbox'.vfs_sandbox/<project>_diag' if no sandbox exists yet so active running preview slots aren'tdisrupted).
- Detect project build stack & scripts ('package.json' 'scripts.build' / 'typecheck', 'tsconfig.json','.csproj','pyproject.toml','build.gradle.kts'):
- Capture dependency installation issues ('node_modules' presence, missing packages referenced in 'package.json','.npmrc' registry errors).
        - Run actual sandbox compile/build checks ('tsc --noEmit' + bundler build dry-run such as
- Parse compiler, bundler (Vite/Rollup/esbuild/Webpack), Css ('url(...)' / '@import'), andnpm diagnostics into normalized 'NormalizedBuildFailure[j' records ('file','line','column','code','tool','message','referencedSpecifier','resolvedCandidatePaths').npm diagnostics into normalized 'NormalizedBuildFailure[j' records ('file','line','column','code','tool','message','referencedSpecifier','resolvedCandidatePaths').

    **stage 3 - 'baseline_build' ('Original Codebase Baseline')**:
- Execute an equivalent **strictly non-destructive, read-only** build/compile check against'originalProjectPath' (never mutating source files,'node_modules', git state, or overwritingproduction build outputs - e.g., 'tsc --noEmit' and/or 'vite build --outDir <osTmpDir>' orexisting build tool dry-check with bounded timeout and process-tree cleanup via'killProcessTree').
- Record 'originalBuildSucceeded: boolean','originalExitCode','originalDiagnostics', andpartition 'sandboxDiagnostics' into:
- 'regressionDiagnostics': errors occurring **only** in the scanned sandbox when originalbuilds cleanly (or errors absent from original diagnostics).
         'preExistingDiagnostics': errors occurring in **both** original and sandbox builds.

   - **stage 4 - 'diff_inventory' ('3-Way Differential & Dependency Graph Audit')**:
- Compare file presence, byte size, hash/content diff, and path structure across threesnapshots:
       1. **Original Disk ('originalProjectPath' /'repoRoot')**
2. **Full Scan Archive ('allScanFiles')**
       3. **Active Sandbox / Checked Selection ('sandboxFiles' / 'selectedFileIds')**
- Trace all unresolved specifiers, ambient global types ('ImportMeta','ImportMetaEnv',**.svg','*.module.css',*.woff2','NodeJs'),'tsconfig.json'(extends','files','include','paths','types'),'vite.config.*'('resolve.alias','publicDir'),'.storybook/main.*'('staticDirs'),'index.html' asset refs, css 'url(...)' paths, and 'package.json' / lockfile /'.npmrc' manifests back to candidate paths on Original Disk.

    **stage 5 - 'root_cause_classify' ('Root-Cause Attribution')**:
     - Attribute each 'regressionDiagnostic' (and build-level failure) to one or more typed'RootCauseFinding' entries with 'id','category','confidence'('o..1'),'severity','summary','causalChain','affectedDiagnostics','originalFilePath','relativePath','skipLogEntry','owningStackId','exclusionRule', and'recommendedFixes':
       - 'EXCLUDED_FILE_RULE' (matched 'FILENAME_RULE' in skip log, e.g., 'src/vite-enV.d.ts',.npmrc','package-lock.json','.env*')
- 'EXCLUDED_FOLDER_RULE' (matched 'FOLDER_RULE' in skip log, e.g.,'public/', 'generated/')
- 'EXCLUDED_EXTENSION_OR_BINARY'(matched'EXTENSION_RULE' or 'binary_file_detected', e.g.,'.svg','.woff2','.ttf',.png' imported by source/css)
          'EXCLUDED_SIZE_LIMIT'(matched'SIZE_LIMIT' rule)
- 'UNCHECKED_IN_SCAN_TABLE'(present in 'allScanFiles', absent from'selectedFileIds'/'.vfs_sandbox')
- 'OUTSIDE_SCAN_RooT_MONOREPo' (present in 'repoRoot' outside 'projectPath', e.g., parent'tsconfig.base.json' or sibling workspace package)
- 'SANDBOX_CONFIG_PATCH_REGRESSION' (file exists in both original and sandbox, but sandbox content differs due to Vite/HTML/shim patching)
- 'DEPENDENCY_LOCKFILE_OR_REGISTRY_DRIFT'('npm install' / module resolution failure caused by missing lockfile, private '.npmrc', 'yarn'/'pnpm' workspace protocol, or unexecuted'prebuild' codegen script)
- 'GIT_WORKING_TREE_DRIFT' (original repo commit/dirty state diverged from scan '<RootCommit>')
         'ENCODING_OR_SANITIZATION_DIFF' (content modified by XML/Markdown sanitization)
'PRE_EXISTING_SOURCE_ERROR' (reproduced in original codebase build)

     **stage 6 - 'remediation_plan' ('Actionable Remediation & Verification Plan')**:
- Synthesize ranked, concrete remediation actions ('RemediationActionj') grouped by rootcause:
- 'hydrate_excluded_files': Copy/ingest only the specific causal excluded file(s)/folder(s) from 'originalProjectPath' into '.vfs_sandbox' and return 'FileNode' payloadsso the client can append them into the active scan & table selection.
         'update_exclusion_profile': Remove or whitelist the offending rule (e.g., 'vite-
- 'synthesize_ambient_or_asset_shim': when binary fonts/images/svGs caused bundler errorsand the user wants to keep text scans lean without binary bloat, generate lightweight valid'.d.ts' ambient declarations ('vite-env.d.ts') or minimal placeholder asset shims in'.vfs_sandbox'.'.d.ts' ambient declarations ('vite-env.d.ts') or minimal placeholder asset shims in'.vfs_sandbox'.
- 'check_missing_scan_files': Auto-check 'UNCHECKED_IN_SCAN_TABLE' file IDs in'store.selectedFileIds'.
- 'restore_unpatched_config': Restore original 'vite.config.*' or adjust port flags viaCLI '--port' instead of config mutation if config patching caused syntax/plugin failure.

3. **Backend API Endpoints ('server/index.ts' & 'src/utils/engine.ts')**:
- 'posT /api/diagnostics/trace-build-root-cause': Executes the 6-stage root-cause trace(supporting abort signal cancellation and server trace logging via 'serverTrace').
- 'PosT /api/diagnostics/remediate-build-root-cause': Applies selected 'RemediationAction'IDs safely (strictly inside '.vfs_sandbox' / Analyzer '.env' / scan payload - **never* mutating'originalProjectPath'!), and optionally re-runs Stage 2 ('sandbox_build') to confirm 'o' builderrors.
     'GET /api/diagnostics/skip-log': Returns parsed skip log entries & summary for a scan path.



### Phase 2: Store State & Trace Build Issues DAG UI ('src/types/index.ts', 'src/store/useAppstore.tsx', 'src/components/TraceBuildIssuesDagPipeline.tsx', 'src/components/TraceBuildIssuesModal.tsx')

1. . **Types & Store Integration ('src/types/index.ts' & ‘src/store/useAppstore.tsx')**:
- Define 'TraceBuildstepId = 'locate_origin' | 'sandbox_build' | 'baseline_build' |'diff_inventory'|'root_cause_classify'|'remediation_plan'','TraceBuildstep','RootCauseCategory','RootCauseFinding','RemediationAction', and 'BuildRootCauseTraceResult'.
- Add consolidated state in 'useAppstore.tsx' (following the exact pattern of'astValidationsteps' / 'useAstValidationstore'):
        'traceBuildsteps: TraceBuildstep[]'
        'traceBuildRunning: boolean'
     - 'traceBuildResult: BuildRootCauseTraceResult | null'
       'isTraceBuildModalopen: boolean'
       'traceBuildoverrideOriginalPath: string'
- Actions: 'runBuildRootCauseTrace(options?)', 'applyBuildRemediation(actionIds, reverify?)','resetBuildRootCauseTrace(),'setIsTraceBuildModalOpen(open)'.
- Reset or scope trace state cleanly when switching 'selectedItemPath' so stale results fromone scan never bleed into another scan.

2. **Compact Inline DAG Bar ('src/components/TraceBuildIssuesDagPipeline.tsx')**:
- Match the compact visual design, directed svG edges, inline step tooltip inspector, and'lowFlicker'('store.presentationMode') behavior of 'AstValidationDagPipeline.tsx' and'MicroDagPipeline.tsx':
- Trigger button:'Trace Root Cause' ('idle') ->'Tracing Build...'('running') -> 'ParityVerified'(emerald, when sandbox builds cleanly) / 'N Exclusion Cause(s)'(amber/orange, whenoriginal builds & exclusion caused sandbox failure) / 'N Build Cause(s)' (rose, when otherdivergence or upstream error detected).
- 6 connected compact DAG node pills: 'Origin' → 'Sandbox' → 'Baseline' → 'Diff' → 'RootCause' → 'Fix'.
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
- Respect 'store.presentationMode’('lowFlicker') across 'TraceBuildIssuesDagPipeline' and'TraceBuildIssuesModal' (static high-contrast edges, no pulse/zoom flicker).
- Add deterministic 'data-testid' attributes ('trace-build-dag', 'trace-build-trigger-btn','trace-build-step-<id>','trace-build-modal','trace-build-finding-card','trace-build-apply-fix-btn','trace-build-copy-report-btn') and run 'npm run tour:ast-sync' if 'data-tour-id' attributes are added.
1o05 3. **Automated Unit, Integration & Regression Tests**:
- Add comprehensive tests in 'run-tests.mjs' (using temporary fixture directories in os tempspace cleaned up after test completion) verifying:
1. **Exclusion Root Cause ('EXCLUDED_FILE_RULE' & ‘EXCLUDED_EXTENSION_OR_BINARY')**: Fixture TypeScript/Vite project that builds cleanly in 'originalDir' ('src/vite-env.d.ts' +'src/logo.svg' + 'public/'), scanned with default 'typescript_frontend' +'BASE_STACK_EXCLUSIONs' rules producing '*_skipped.log' -> sandbox fails 'tsc' ->'traceBuildFailureRootCause' confirms ‘originalBuildSucceeded === true',‘sandboxBuildSucceeded=== false', and pinpoints ‘vite-env.d.ts'('FILENAME_RULE' in 'typescript_frontend') and'logo.svg' ('EXTENSION_RULE' in 'universal') with exact skip-log entry links.'src/logo.svg' + 'public/'), scanned with default 'typescript_frontend' +'BASE_sTACK_EXCLUSIONs' rules producing '*_skipped.log' -> sandbox fails 'tsc' ->'traceBuildFailureRootCause' confirms ‘originalBuildSucceeded === true',‘sandboxBuildSucceeded=== false', and pinpoints ‘vite-env.d.ts'('FILENAME_RULE' in 'typescript_frontend') and'logo.svg' ('EXTENSION_RULE' in 'universal') with exact skip-log entry links.
2. **Non-Exclusion Root Cause ('UNCHECKED_IN_SCAN_TABLE' & 'OUTSIDE_SCAN_ROOT_MONOREPO')**:Fixture where all files exist in scan XML (zero causal exclusions in '*_skipped.log'), but arequired helper module is unchecked in 'selectedFileIds' or 'tsconfig.base.json' sits in parent'repoRoot' -> 'traceBuildFailureRootCause'’ classifies 'UNCHECKED_IN_SCAN_TABLE'/'OUTSIDE_SCAN_ROoT_MONOREPo' rather than misattributing to scan exclusions.
3. **Pre-Existing Upstream Failure ('PRE_EXISTING_SOURCE_ERROR')**: Fixture where'originalDir' itself has a syntax/type error -> Stage 3 detects 'originalBuildSucceeded ===false' and classifies the shared error as 'PRE_EXISTING_SOURCE_ERROR'.
4. **Remediation & Re-Verify Loop**: Applying 'hydrate_excluded_files' /'synthesize_ambient_or_asset_shim' / 'check_missing_scan_files' makes the sandbox build pass('o' errors) without mutating 'originalDir'.
- Run 'npm test' and 'npm run build' ('tsc && vite build') and confirm all checks pass with'o' errors.

