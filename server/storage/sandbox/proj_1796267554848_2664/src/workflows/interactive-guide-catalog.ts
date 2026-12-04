import { Tourworkflow } from '../features/copilot-guide/types.js';

export interface DagNodeHelpSpec {
  id: string;
  label: string;
  region: 'Fetch' | 'Search' 'Persist' | 'Transform' | 'Display';
  telemetry: string;
  inputs: string;
  outputs: string;
  summary: string;
  configFormUsed: string;
  formControlsSummary: string[];
}

export interface ModalFormHelpSpec {
  id: string;
  title: string;
  componentPath: string;
  usedByNodes: string[];
  description: string;
  fieldsAndControls: Array<{
    name: string;
    tourId: string;
    purpose: string;
  }>;
}

/**
* Complete Reference Encyclopedia for all 23 DAG Node Types in The Matrix
*/
export const ALL_23_DAG_NODE_SPECS: DagNodeHelpSpec[] = [
  {
    id: 'fetch-work-items',
    label: 'Fetch Work Items',
    region: 'Fetch',
    telemetry: 'workItemFetch',
    inputs: 'None (Source Node)',
    outputs: 'output (work-items)',
summary: 'Queries Azure DevOps via WIQL (or skips when in Cached-Only mode) and outputs matching work item IDs with incremental ChangedDatewatermarks.',
    configFormUsed: 'WorkItemCachePanel + Guided WIQL ConfigSteps',
    formControlsSummary:[
'step 1: Local Work Item Cache status banner, 4 stat cards (Cached, Images, Newest change, In-scope count), type distribution bars, and ResetWatermark button.',
      'Step 2: Refresh work item cache boolean toggle (enabled) & Incremental Updates toggle (incrementalUpdates).',
'Step 3: WIQL where Clause chip builder (Project CxU, Changed 18od, Relisoft Support, Chimera) + WIQL textarea + ADo Project for Commentsinput.',
      'Step 4: Max Work Items to Query (maxWorkItems), ID Offset (pageoffset), IDs to Upsert This Run (pageSize).',
      'step 5: Verify Query Scope live Test Query button (/api/wiql/count).',
    ],
  },
  {
    id: 'convert-workbook-to-json',
    label: 'Convert Workbook to JSON',
    region: 'Fetch',
    telemetry: 'workbook',
    inputs: 'None (Source Node)',
    outputs: 'output (workbook)',
summary: 'streams Excel workbooks (.xlsx/.xlsm/.xls) from /input, parses sheets, columns, and row bounds with 5-stage progress, and outputsstructured workbook JSON.',
    configFormUsed: 'ConvertworkbookPanel',
    formControlsSummary:[
      'Workbook file selector dropdown populated from /api/input-files.',
      '5-Stage Streaming Load Progress bar (Find files -> Read -> Parse -> Convert -> Build controls).',
      'Worksheet multi-select checkboxes with row counts and parse duration.',
      'Per-sheet Column inclusion checkboxes and Start Row / End Row numeric range inputs.',
       'Live Transformed Rows preview table with Refresh Preview () and immediate Save to Local DB button.',
    ],
  },
  {
    id: 'convert-figma-to-json',
    label: 'Convert Figma to JSON',
    region: 'Fetch',
    telemetry: 'worksheets',
    inputs: 'data (json, optional, multiple)',
    outputs: 'output (json)',
summary: 'Discovers Figma design URLs from connected upstream inputs or manual file keys, extracts Figma node hierarchies, applies supplementalnode annotations, and persists design JSON.',
    configFormUsed: 'ConvertFigmaToJsonPanel',
    formControlsSummary: [
      'Figma URL or file key text input.',
      'Process all discovered URLs (batchAll) checkbox.',
      'Connected Figma URL queue chip checkboxes.',
      'Supplemental Figma node annotations JSON textarea (validated by validateFigmaAnnotations).',
      'Run selected / batch extraction trigger button.',
    ],
  },
  {
    id: 'query-sqlite',
    label: 'Query SQLite',
    region: 'Fetch',
    telemetry: 'worksheets',
    inputs: 'data (json, optional)',
    outputs:'output (json)',
summary: 'Executes up to 10 named read-only SQLite SELECT queries with bound JSON scalar parameters against the workflow SQLite database andattached databases.',
    configFormUsed: 'QuerySqlitePanel + DatabaseObjectPicker',
    formControlsSummary: [
      'DatabaseobjectPicker searchable dropdown of tables & views + Refresh button.',
      'Database column picker checkboxes with SQL type, PK, and NoT NULL badges + Foreign Keys viewer.',
       'Quick query builder buttons: + Add selected columns, + Figma descriptions, + Figma links (Results tab), + SQL query.',
      'Per-query fieldset: Table name input, SQL textarea, Bound parameters (JSON array) textarea, Remove query button.',
      'Maximum rows per table (1-100,000) input and live Preview button.',
    ],
  },
  {
    id: 'extract-test-metadata',
    label: 'Extract Test Project Metadata',
    region: 'Fetch',
    telemetry: 'worksheets',
    inputs: 'projectPath (json, optional)',
    outputs: 'output (test-metadata)',
summary: 'Scans uI automation test projects (feature files, step definitions, page objects, test-data csvs) and correlates test steps withspreadsheet data.',
    configFormUsed: 'Schema-Driven Configsteps (extract-test-metadata)',
    formControlsSummary:[
      'Step 1 (Project Location): Test Project Root Directory (testProjectPath) & Test Plan csv Directory (testPlanDirectory).',
      'Step 2 (Change Detection): Enable Change Detection checkbox (scanForChanges).',
      'Step 3 (Extraction Options): Extract Individual Test Steps (extractStepDetails) & Correlate with Spreadsheet Data (correlateSpreadsheetData).',
      'Step 4 (File Discovery): File Types to Scan comma-separated input (fileTypes).',
    ],
  },
  {
    id: 'qualiframe-scanner',
    label: 'Qualiframe Data to JSON',
    region: 'Fetch',
    telemetry: 'worksheets',
    inputs: 'folderPath (json, optional)',
    outputs: 'output (directory-structure)',
summary: 'Scans a root folder hierarchy for csv files and converts directory + csv contents into hierarchical, flat, nested-by-folder, or csv-array JSON.',
    configFormUsed: 'Schema-Driven ConfigSteps (qualiframe-scanner)',
    formControlsSummary: [
      'Step 1 (Directory Configuration): Root Folder Path (folderPath) & Enable Browser Folder Selection toggle.',
'Step 2 (Ooutput Options): Include Folder Hierarchy toggle, Flatten Output Structure toggle, and Output Format (hierarchical I flat I nested-by-folder I csv-array).',
      'Step 3 (Performance Tuning): Max CSV File Size MB (maxFileSize) & Max Rows Per CSv (maxRowsPerFile).',
    ],
  },
  {
    id: 'search-azure-devops',
    label: 'Search Stored Work Items',
    region: 'Search',
    telemetry: 'phraseMatches',
    inputs: 'phrases (phrases), cache (work-items, optional)',
    outputs: 'Output (matches)',
    summary: 'Matches derived and custom search phrases against the local SQLite work item cache, streaming live phrase traces and allowing granular'
    configFormUsed: 'SearchstoredworkItemsPanel + SearchTracePanel',
    formControlsSummary: [
      'step 1: Confirm connected phrase count x cached work item count & cache freshness stats.',
      'step 2: Preview search now button (/search-preview), Stop button, Show last run instead button, and 2-stage streaming progress bar.',
      'Step 3: Embedded WorkItemMatchesGrid with Type/State/Updated-by/Assigned-to filters, 3-level grouping, and row selection checkboxes.', .
      'Live Search Trace Panel streaming per-phrase WIQL and match counts.',u
    ],
  },
  {
    id: 'search-figmas',
    label: 'Search Figmas',
    region: 'Search',
    telemetry: 'contentSync',
    inputs: 'phrases (phrases), cache (work-items, optional)',
    outputs: 'output (matches)',
summary: 'Searches cached work item descriptions and metadata for Figma links matching upstream search phrases and routes results to the Figmalinks tab.',
    configFormUsed: 'SearchstoredworkItemsPanel + SearchTracePanel',
    formControlsSummary: [
      'Same 3-step guided cache search & match selection panel as Search Stored Work Items, specialized for Figma design discovery.',
    ],
  },
  {
    id: 'upsert-work-items',
    label: 'Persist Stored Work Items',
    region: 'Persist',
    telemetry: 'contentSync',
    inputs: 'items (work-items)',
    outputs: 'output (work-items)',
summary: 'Fetches full Azure DevOps work item fields, HTML descriptions, comments, attachments, and links in configurable batches and upserts theminto SQLite.',
    configFormUsed: 'WorkItemCachePanel + Batch Size ConfigStep',
    formControlsSummary: [
      'Step 1: WorkItemCachePanel reviewing stored work item counts, extracted image counts, and type breakdown bars.',
      'Step 2: Content Fetch Batch Size (contentBatchsize) numeric input (default 200).',
    ],
  },
  {
    id: 'persist-json',
    label: 'Persist JSON',
    region: 'Persist',
    telemetry: 'worksheets',
    inputs:'data (json)',
    outputs: 'output (json)',
    summary: 'Persists the complete connected upstream JSON or workbook artifact into the local SQLite database (node_artifacts / json_documents).',
    configFormUsed: 'PersistJsonPanel',
    formControlsSummary: [
      'Upstream connection freshness indicator (stale vs. configuration preview vs. persisted).',
      'Worksheet row/column metadata chips or recursive DataTree schema explorer.',
    ],
  },
  {
    id: 'persist-work-item-matches',
    label: 'Persist Work Item Matches',
    region: 'Persist',
    telemetry: 'matchCount',
    inputs: 'matches (matches)',
    outputs: 'Output (matches)',
    summary: 'Persists curated work item matches into the workflow database and feeds the Work Item Matches tab in the Results panel.',
    configFormUsed: 'NodeConfigModal Base + Supplemental Schema Editor',
    formControlsSummary:[
      'Uses automatic upstream match persistence plus optional Supplemental Schema & Relationships JSON pointer definitions.',
    ],
  },
  {
    id: 'sync-work-item-content',
    label: 'Sync Work Item Content',
    region: 'Persist',
    telemetry: 'contentsync',
    inputs: 'matches (matches)',
    outputs: 'output (work-items)',
    summary: 'Synchronizes rich HTML content and downloads embedded work item media/images to disk while extracting Figma links.',
    configFormUsed: 'Schema-Driven Configsteps (sync-work-item-content)',
    formControlsSummary: [
      'Enable Content + Image Sync boolean checkbox (enabled).',
      'Media Output Path text input (mediaPath, active when enabled is true, default output/media).',
    ], >

  {
    id: 'export-excel',
    label: 'Export to Excel',
    region: 'Persist',
    telemetry: 'worksheets',
    inputs: 'data (json, multiple)',
    outputs: 'output (json)',
    summary: 'Exports connected upstream tables into a formatted multi-sheet .xlsx file with explicit column header renames and Excel type coercion.',
    configFormUsed: 'ExportExcelPanel',
    formControlsSummary: [
      'Workbook filename input (default workflow-export.xlsx).',
      'Use input tables / Reset from input tables button & Download workbook link.',
      'Per-sheet mapping fieldset: Source table selector, Sheet name input (max 31 chars), Remove sheet button.',
'Column mapping grid: Include checkbox, Source column, Header rename input, Excel type dropdown (text, integer, number, boolean, date, datetime,json, decimal-text), Nullable checkbox.',
    ],
  },
  {
    id: 'map-data-splitter',
    label: 'Map Data Splitter',
    region: 'Transform',
    telemetry: 'worksheets',
    inputs: 'data (json, multiple)',
    outputs: 'output (json)',
summary: 'Routes and slices multiple connected JSON or workbook inputs across multiple downstream output edges with per-edge column/row/JSON-pathmappings.',
    configFormUsed: 'MapDataSplitterPanel',
    formControlsSummary: [
      'Per-downstream output edge fieldset with Pass through all inputs checkbox and Add mapping button.',
'Mapping cards: Destination output select, Input node select, Sheet selector (with column checkboxes + Start/End row bounds) or JSON pointerpath dropdown, and Remove mapping button.',
    ],
  },
  {
    id: 'derive-search-phrases',
    label: 'Derive Search Phrases',
    region: 'Transform',
    telemetry: 'phraseCount',
    inputs: 'data (json)',
    outputs: 'output (phrases)',
summary: 'Extracts candidate search phrases from connected worksheet scenarios, lets users curate chips, highlight scenario text to add phrases,and append custom phrases.',
    configFormUsed: 'SearchPhrasesPanel + Max Phrases ConfigStep',
    formControlsSummary: [
      'Phrase summary banner (Total searched, Derived, Removed, Custom).',
      'step 1: Connected source freshness & worksheet filter chips.',
'step 2: Filter scenarios input, Select all / Clear all, Scenario groups with mouse text-selection capture (Add selected), auto-quoted phrasebuttons (Add quoted), and +/x chip toggles.',
      'Step 3: Custom search phrase input + Add button.',
      'Step 4: Max Search Phrases numeric limit (maxPhrases).',
    ],
  },
  {
    id: 'for-each-row',
    label: 'For Each Row',
    region: 'Transform',
    telemetry: 'worksheets',
    inputs: 'data (json)',
    outputs: 'output (json)',
    summary: 'Iterates over rows of a selected upstream table to drive row-by-row downstream processing.',
    configFormUsed: 'ForEachRowPanel',
    formControlsSummary: [
      'Input table selector dropdown (tableName) listing connected upstream tables and row counts.',
    ],
  },
  {
    id: 'transformer',
    label: 'Transformer',
    region: 'Transform',
    telemetry: 'worksheets',
    inputs: 'data (json, workbook)'
    outputs:'output (json)',d
summary: 'Applies declarative JSON field transformations (renames, type conversions, aggregations), row filter expressions, and outputrestructuring.',
    configFormUsed: 'Schema-Driven ConfigSteps (transformer)',
    formControlsSummary: [
      'Field Transformations (JSON) textarea (transformations).'
      'Filter Rows expression input (filterExpression, e.g. age > 18 && state === "CA").',
       'output structure input (preserve I flatten | nest-by-key).',
    ],
  },
  {
    id: 'mapper',
    label: 'Mapper',
    region: 'Transform',
    telemetry: 'worksheets',
    inputs: 'primary (json, workbook), lookup (json, optional, multiple)',
    outputs: 'output (json)',
    summary: 'Joins a primary dataset with one or more lookup datasets (inner, left, full, concat) and maps fields to a unified target schema.',
    configFormUsed: 'Schema-Driven Configsteps (mapper)',
    formControlsSummary: [
      'Field Mappings (JSON) textarea (mappings).',
      'Join Type input (inner | left I full I concat).',
      'Join Key Fields (JSON) textarea (joinOn).',
    ],
  },
  {
    id: 'expression',
    label: 'Expression',
    region: 'Transform',
    telemetry: 'worksheets',
    inputs: 'data (json, workbook)',
    outputs: 'output (json)',
summary: 'Evaluates formula, conditional, string, datetime, or JavaScript expressions per row ($item, $index, $sum, $avg, $count) into a computedoutput field.',
    configFormUsed: 'Schema-Driven ConfigSteps (expression)',
    formControlsSummary:[
       'Expression Type input (formula  conditional | string | datetime | javascript).',
       'Expression formula textarea (e.g. $item.price * 1.1).',
      'Output Field Name text input (outputField).',
    ],
  },
  {
    id: 'adapter',
    label: 'Adapter/Connector',
    region: 'Transform',
    telemetry: 'worksheets',
    inputs: 'config (adapter-config, optional)',
    outputs:output (json)',
summary: 'Connects to external filesystem, CsV/Excel, SQLite, REsT API, or directory-scanner sources using a URI and optional credentialsreference.',
    configFormUsed: 'Schema-Driven ConfigSteps (adapter)',
    formControlsSummary: [
      'Adapter Type input (filesystem  csv-excel | sqlite I rest-api | directory-scanner).',
      'Connection URI / Path input (connectionUri).',
      'Credentials reference input ((credentialsName).',
    ],
  },
  {
    id: 'schema-validator',
    label: 'Schema Validator',
    region: 'Transform',
    telemetry: 'worksheets',
    inputs: 'data (json, workbook), schema (schema, optional)',
    outputs: 'Valid (json), Invalid (json, optional)',
    summary: 'Validates incoming records against a JSON Schema definition and routes records to Valid or Invalid ports based on error policy.',
    configFormUsed: 'Schema-Driven Configsteps (schema-validator)',
    formControlsSummary: [
      'JSON Schema (JSON) textarea (schemaDefinition).',
      'Strict Mode boolean checkbox (strictMode).',
      'on Error policy input (skip | fail | split).',
    ],
  }, >
  { >
    id: 'cartesian-expansion',
    label: 'Cartesian Expansion',
    region: 'Transform',
    telemetry: 'worksheets',
    inputs: 'data (workbook, json)',
    outputs: 'output (json)',
summary: 'Disaggregates multi-value Test Scenarios (Product, Channel, State, Age, Scenario) into distinct, non-overlapping Azure DevOps wikiMarkdown user stories with Gherkin acceptance criteria.',
    configFormUsed: 'CartesianExpansionPanel',
    formControlsSummary: [
      'Source Worksheet Name selector/input (defaults to "Test Scenarios").',
"All" State disaggregation policy dropdown: Generalized Nationwide / Default Tag, All 51 U.S. Jurisdictions (50 States + DC), or ApplicableProduct-Line Jurisdictions.',
      'Column mappings for Product, Channel, State, Age, and Scenario (also matching Scenerio) + Story ID Prefix (us).',
      'Live Cartesian Expansion summary stats, preview table, and sample Azure DevOps wiki Markdown story block.',
    ],
  },
  {
    id: 'adhoc-query-view',
    label: 'Adhoc Query View',
    region: 'Display',
    telemetry: 'worksheets',
    inputs:'data (json, optional)',
    outputs: 'output (json)',
summary: 'Creates a custom interactive tab in the Results panel backed by either a Local sQlite query or connected DAG output, with customheaders, grouping, sorting, and filtering.',
    configFormUsed: 'AdhocQueryViewPanel + QuerySqlitePanel',
    formControlsSummary: [
      'Section (Results) & custom Tab Name input.',
      'Data source dropdown: Local SQLite (read-only) or Connected DAG output.',
      'Embedded QuerySqlitePanel (when SQLite source is selected) & Source Table selector.',
      'Table Headers fieldset (include checkboxes + custom column header names).',
      'Group By checkboxes, Sort builder (up to 10 rules), Filters builder (up to 30 rules), and Preview Results button.',
    ],
  },
  {
    id: 'tab-data-table-result',
    label: 'Tab Data Table Result',
    region: 'Display',
    telemetry: 'resultsDisplay',
    inputs: 'data (matches, json)',
    outputs: 'None (Terminal Display Sink)',
summary: 'Renders connected upstream table or match data into a dedicated Results tab using TabDataTableResultGrid with search, 3-level grouping,and pagination.',
    configFormUsed: 'NodeConfigModal Base + TabDataTableResultGrid',
    formControlsSummary: [
      'Inline search filter, 3-level Group By selectors, Rows-per-page selector (100/500/1000/5000), and page navigation.',
    ],
  },
  {
    id: 'figma-work-item-mapper',
    label: 'Map Figma UI Elements to Work Items',
    region: 'Transform',
    telemetry: 'worksheets',
    inputs: 'data (json, optional, multiple), workItems (work-items, matches, json, optional)',
    outputs: 'output (json)',
summary: 'Maps extracted Figma UI elements directly to Azure DevOps work items (auto-linking from figma_links and suggesting matches), tracksdesign hashes for drift detection, and syncs work items.',
    configFormUsed: 'FigmaworkItemMapperPanel',
    formControlsSummary: [
      'Figma auth status banner & Figma URL/file key override.',
      'Discover UI Elements & Suggest Work Items button (/api/figma/mappings/suggest).',
      'Manual UI Element -→ Work Item mapping form & active alignment status table (aligned, drifted, pending, missing_in_figma).',
      'Dry-Run Sync and Sync Mapped Work Items to ADo controls (/api/figma/mappings/sync).',
    ],
  },
  {
    id: 'figma-to-devops-wiki',
    label: 'Figma Visual Metadata to DevOps Wiki',
    region: 'Transform',
    telemetry: 'worksheets',
    inputs: 'data (json, optional, multiple)',
    outputs: 'output (json)',
summary: 'Extracts visual metadata (colors, typography, spacing, dimensions, corner radii, component variants) and linked work item mappings fromFigma designs to generate or automatically publish Azure DevOps wiki pages.',
    configFormUsed: 'FigmawikiPanel',
    formControlsSummary: [
      'Figma auth status banner, optional Figma URL/file key, and Wiki Page Title input.',
      'Section toggles: Mermaid diagram, Visual tokens, Component variants, and Diagnostics.',
      'Azure DevOps Wiki Publishing controls (Project, Wiki Identifier, Page Path, Post Figma Comment).',
      'Preview wiki Markdown and Publish to DevOps wiki action buttons (/api/figma/wiki/generate).',
    ],
  },
];

/**
* Complete Reference for Every Modal & Form Used Across All DAG Types
*/
export const ALL_MODAL_FORM_SPECS: ModalFormHelpSpec[] = [
  {
    id: 'node-config-modal-shell',
    title: 'Node Configuration Modal Shell & Supplemental Schema',
    componentPath: 'src/web/dag/NodeConfigModal.tsx',
    usedByNodes: ['All 23 DAG Node Types'],
description: 'Universal modal wrapper hosting custom node panels, numbered ConfigSteps, WIQL scope tester, Supplemental Schema JSON editor, andprogress-bar Save button.',
    fieldsAndControls: [
      { name: 'Close Modal (x)', tourId: 'NodeConfigModal:NodeConfigModal:button:control', purpose: 'Closes the configuration modal without saving.' },
{ name: 'Test WIQL Query Scope', tourId: 'NodeConfigModal:NodeConfigModal:button:testing', purpose: 'Executes POST /api/wiql/count against AzureDevops and shows matching work item count.' },
{ name: 'Supplemental Schema JSON', tourId: 'NodeConfigModal:NodeConfigModal:textarea:supplemental-schema-json', purpose: 'Defines JSON pointer/fields, /keys, and /relationships validated by validateSupplemental.' },
      { name: 'Cancel / Close', tourId: 'NodeConfigModal:NodeConfigModal:button:cancel', purpose: 'Discards unsaved edits or closes when clean.' ,
{ name: 'Save Configuration', tourId: 'NodeConfigModal:NodeConfigModal:button:save-configuration', purpose: 'Persists node config via PUT/api/node-configs/:id and updates undo history.' },
    ],
  },
  {
    id: 'work-item-cache-and-wiql-form',
    title: 'Work Item Cache & WIQL Scope Form',
    componentPath: 'src/web/dag/WorkItemCachePanel.tsx + nodeConfigFields.ts',
    usedByNodes: ['fetch-work-items', 'upsert-work-items'],
    description: 'Displays local SQLite work item cache health, incremental ChangedDate watermarks, WIQL chip builders, and batch paging settings.',
    fieldsAndControls:[
{ name: 'Reset Incremental Watermark', tourId: 'WorkItemCachePanel:WorkItemCachePanel:button:resetting', purpose: 'clears the stored ChangedDatewatermark so the next run fetches the full WIQL scope.' ,
{ name: 'Boolean Toggle (Refresh / Incremental)', tourId: 'NodeConfigModal:NodeConfigModal:input:checkbox', purpose: 'Toggles live Azure DevOpsrefresh and incremental ChangedDate filtering.' .
name: 'WIQL Filter Chips', tourId: 'NodeConfigModal:NodeConfigModal:button:button', purpose: 'Appends preset clauses (Project CxU, Changed18od, Relisoft Support, Chimera) into the WIQL WHERE clause.' ,
{ name: 'WIQL / JSON Textarea', tourId: 'NodeConfigModal:NodeConfigModal:textarea:e-setfieldfieldkey-etarg', purpose: 'Edits the WIQL wHEREclause or JSON transformation definitions.' },
{ name: 'Numeric / Text Field', tourId: 'NodeConfigModal:NodeConfigModal:input:number', purpose: 'Configures maxworkItems, pageoffset, pageSize,contentBatchsize, or project name.' },
    ],
  },
  {
    id: 'convert-workbook-form',
    title: 'Convert Workbook to JSON Form',
    componentPath: 'src/web/dag/ConvertworkbookPanel.tsx',
    usedByNodes: ['convert-workbook-to-json'],
description: 'streams Excel workbooks from /input, selects worksheets, slices columns and row ranges, previews transformed rows, and savesdirectly to SQLite.',
    fieldsAndControls:[
name: 'Select Workbook File', tourId: 'ConvertWorkbookPanel:ConvertworkbookPanel:select:select-a-file', purpose: 'Chooses an .xlsx/.xlsm/.xlsfile from the /input directory.' .
{ name: 'Worksheet Checkbox & Tab', tourId: 'ConvertWorkbookPanel:ConvertworkbookPanel:button:rows', purpose: 'Activates a worksheet and togglesits inclusion in the JSON output.' ,
{ name: 'Column Inclusion Checkbox', tourId: 'ConvertworkbookPanel:ConvertworkbookPanel:input:checkbox-2', purpose: 'Includes or excludesspecific spreadsheet columns for the active sheet.' },
{ name: 'Start Row & End Row', tourId: 'ConvertworkbookPanel:ConvertworkbookPanel:input:start-row', purpose: 'Bounds the row range extractedfrom the active worksheet.' }.
{ name: 'Refresh Preview', tourId: 'ConvertworkbookPanel:ConvertworkbookPanel:button:refresh-preview', purpose: 'Reloads the live transformedrows preview table.' },
{ name: 'Save to Local DB', tourId: 'ConvertworkbookPanel:ConvertworkbookPanel:button:saving', purpose: 'Immediately converts and persists theselected sheets to SQLite without waiting for a full run.' },
    ],
  },
  {
    id: 'map-data-splitter-form',
    title: 'Map Data Splitter & Persist JSON Form',
    componentPath: 'src/web/dag/MetadataPanels.tsx',
    usedByNodes: ['map-data-splitter','persist-json','convert-figma-to-json'],
description: 'Routes upstream worksheets or JSON pointer paths to specific downstream edges, or extracts Figma designs with custom nodeannotations.',
    fieldsAndControls: [
{ name: 'Pass Through All Inputs', tourId: 'MetadataPanels:MapDataSplitterPanel:input:pass-through-all-inputs-', purpose: 'Forwards all upstreaminputs to a downstream connection when no explicit mapping is set.' ,
      { name: 'Add Mapping', tourId: 'MetadataPanels:MapDataSplitterPanel:button:add-mapping', purpose: 'Creates a new per-edge routing card.' },
{ name: 'Destination & Input Selectors', tourId: 'MetadataPanels:MapDataSplitterPanel:select:select-output', purpose: 'Binds an upstream sourcenode to a downstream target edge.' },
      { name: 'Sheet or JSON Path Selector', tourId: 'MetadataPanels:MapDataSplitterPanel:select:json-path', purpose: 'slices either a specific
{ name: 'Figma URL & Annotations', tourId: 'MetadataPanels:ConvertFigmaToJsonPanel:textarea:figma-annotations-json', purpose: 'Overrides Figmacontrol semantics by canonical node ID and runs batch extraction.' ,
    ],
  },
  {
    id: 'search-phrases-form',
    title: 'Derive Search Phrases Chip Editor Form',
    componentPath: 'src/web/dag/SearchPhrasesPanel.tsx',
    usedByNodes: ['derive-search-phrases'],
description: 'Interactive chip editor for curating derived worksheet phrases, capturing highlighted scenario text, adding quoted phrases, andappending custom phrases.',
    fieldsAndControls: [
{ name: 'Worksheet Source Chip Filter', tourId: 'SearchPhrasesPanel:SearchPhrasesPanel:button:filter-to', purpose: 'Filters candidate phrases toa single source worksheet.' }.
{ name: 'Filter Scenarios or Phrases', tourId: 'SearchPhrasesPanel:SearchPhrasesPanel:input:filter-scenarios-or-phra', purpose: 'Searches acrossscenario text, cell addresses, and derived phrases.' },
{ name: 'Select All / Clear All', tourId: 'SearchPhrasesPanel:SearchPhrasesPanel:button:select-all', purpose: 'Bulk-includes or excludes allderived phrases.' },
name: 'Add Highlighted Scenario Text', tourId: 'SearchPhrasesPanel:SearchPhrasesPanel:button:add-selected', purpose: 'Captures texthighlighted with the mouse inside a scenario and adds it as a phrase.' },
name: 'Toggle Individual Phrase Chip', tourId: 'SearchPhrasesPanel:SearchPhrasesPanel:button:control', purpose: 'Removes (×) or restores (+) aspecific derived phrase.' },
{ name: 'Custom Search Phrase Input', tourId: 'SearchPhrasesPanel:SearchPhrasesPanel:input:custom-search-phrase', purpose: 'Adds user-definedsearch phrases alongside derived ones.' },
    ],
  },
  {
    id: 'search-stored-work-items-form',
    title: 'Search Stored Work Items & Live Trace Form'
    componentPath: 'src/web/dag/SearchstoredworkItemsPanel.tsx + SearchTracePanel.tsx',
    usedByNodes:['search-azure-devops','search-figmas'],
description: 'Runs instant preview searches over the local SQLite work item cache, displays real-time phrase match progress, and filtersdownstream matches.',
    fieldsAndControls: [
name: 'Preview Search Now', tourId: 'SearchstoredworkItemsPanel:SearchstoredworkItemsPanel:button:searching', purpose: 'Streams a live searchover cached work items without calling Azure DevOps.' ,
name: 'Stop Preview Search', tourId: 'SearchstoredworkItemsPanel:SearchstoredworkItemsPanel:button:stop', purpose: 'Aborts an in-flightpreview search.' },
{ name: 'show Last Run Instead', tourId: 'SearchstoredworkItemsPanel:SearchstoredworkItemsPanel:button:show-last-run-instead', purpose: 'Revertsfrom preview results to the last persisted run matches.' }.
{ name: 'Downstream Match Grid Filter', tourId: 'WorkItemMatchesGrid:WorkItemMatchesGrid:input:filter-matches', purpose: 'Filters and checkswhich specific matched work items flow to downstream nodes.' ,
    ],
  },
  {
    id: 'data-node-panels-form',
    title: 'SQLite Query, Adhoc View, ForEachRow & Excel Export Forms',
    componentPath: 'src/web/dag/DataNodePanels.tsx + DatabaseObjectPicker.tsx',
    usedByNodes: ['query-sqlite','adhoc-query-view', 'for-each-row','export-excel'],
description: 'Suite of relational data panels for building multi-query SQLite transforms, interactive Results tabs, table row iterators, and typedExcel exports.',
    fieldsAndControls: [
{ name: 'Database Object Picker', tourId: 'DatabaseObjectPicker:DatabaseObjectPicker:button:loading-tables-and-views', purpose: 'Searchabledropdown of all SQLite tables and views in the workflow database.' },
{ name: 'Add Selected Columns Query', tourId: 'DataNodePanels:QuerySqlitePanel:button:add-selected-columns', purpose: 'Generates a SELEcTstatement from checked table columns.' },
name: 'SQL Query & Bound Parameters', tourId: 'DataNodePanels:QuerySqlitePanel:textarea:sql', purpose: 'Edits named read-only SQL queries andJsoN parameter arrays.' },
name: 'Adhoc View Tab Name & Source', tourId: 'DataNodePanels:AdhocQueryViewPanel:input:tab-name', purpose: 'Configures the custom tab titlein the Results dock and switches between SQLite and DAG input.' },
{ name: 'Adhoc Sort & Filter Builders', tourId: 'DataNodePanels:AdhocQueryViewPanel:button:add-filter', purpose: 'Adds up to 10 sort rules and30 filter conditions to an Adhoc Query View.' }.
{ name: 'ForEachRow Input Table', tourId: 'DataNodePanels:ForEachRowPanel:select:select-table', purpose: 'Selects the upstream table whose rowswill be iterated.' },
{ name: 'Excel Export Sheet & Column Mapper', tourId: 'DataNodePanels:ExportExcelPanel:input:workbook-filename', purpose: 'Maps upstream tablesto Excel sheet names, headers, and explicit Excel cell types.' },
    ],
  },
  {
    id: 'cartesian-expansion-form',
    title: 'Cartesian Expansion Disaggregation & User Story Form',
    componentPath: 'src/web/dag/CartesianExpansionPanel.tsx',
    usedByNodes: ['cartesian-expansion'].
description: 'Configures Test Scenarios column mappings, multi-state disaggregation ("All" vs. 51 U.S. jurisdictions), story ID prefixes, andpreviews expanded Azure DevOps wiki user stories.',
    fieldsAndControls: [
{ name: 'Source Worksheet Name', tourId: 'CartesianExpansionPanel:CartesianExpansionPanel:select:sheet-name', purpose: 'Selects the worksheet .(e.g., Test Scenarios) from the connected Convert Workbook to JSON output.' ,d
{ name: -"All" State Disaggregation Policy', tourId: 'CartesianExpansionPanel:CartesianExpansionPanel:select:all-state-mode', purpose: 'Controlswhether "All" creates a generalized Nationwide/Default tag or expands into all applicable U.S. jurisdictions.' },
{ name: 'Story ID Prefix', tourId: 'CartesianExpansionPanel:CartesianExpansionPanel:input:story-id-prefix', purpose: 'Sets the user storyheading prefix (default Us for uS-001, US-002, ...).' },
name: 'Column Mapping Inputs', tourId: 'CartesianExpansionPanel:CartesianExpansionPanel:input:product-column', purpose: 'Maps Product,Channel, State, Age, and Scenario columns from tabular records.' },
    ],
  },
  {
    id: 'auxiliary-data-modals',
    title: 'SQLite Inspector, Edge Lineage Viewer, History Browser & Table Rename Dialog',
    componentPath: 'NodeDatabaseInspector.tsx, MetadataPanels.tsx, HistoryBrowser.tsx, TableRenameDialog.tsx',
    usedByNodes: ['All Canvas Nodes, Edges, and Tables'],
    description: 'standalone inspection and refactoring modals accessible directly from the DAG canvas and node cards.',
    fieldsAndControls: [
{ name: 'Node SQLite Inspector Query', tourId: 'NodeDatabaseInspector:NodeDatabaseInspector:button:querying', purpose: 'Inspects table DDL,foreign keys, and runs read-only SQL previews for any node.' },
      { name: 'Edge Connection Data Viewer', tourId: 'MetadataPanels:EdgeDataViewer:button:disconnect', purpose: 'Inspects live/persisted schema &
{ name: 'Edit History Restore', tourId: 'HistoryBrowser:HistoryBrowser:button:restore-to', purpose: 'Restores the entire DAG graph and nodeconfigurations to any historical checkpoint.' },
{ name: 'Cascading Table Rename', tourId: 'TableRenameDialog:TableRenameDialog:button:renaming', purpose: 'Renames a table and streams updatesacross all linked nodes, configs, and SQLite tables.' },
    ],
  },
];

/**
  * 4 Interactive "Continue"-Driven Guided Lessons that execute real UI tasks step-by-step
*/
export const INTERACTIVE_GUIDE_WORKFLOWS: Tourworkflow[] = [
  {
    id: 'interactive-lesson-7-figma-sync-work-items-wiki',
    name: 'Automated Guide: Sync Figma Designs → Map UI Elements to Work Items → DevOps Wiki',
description: 'Simple step-by-step workflow: queries selected Figmas from the earlier workflowl's "Figmas Extracted from Work Item Description"(figma_links) table, extracts visual metadata & component variants via your server PAT, maps uI elements directly to Work Items, displays results inTab Data Table Result, and generates a comprehensive Azure DevOps wiki page in wiki Designer.',
    duration: '~2 minutes',
    difficulty: 'beginner',
    createdAt: '2026-12-01T00:00:00.000Z',
    updatedAt: '2026-12-01T00:00:00.000Z',
    tags: ['figma','figma-links','visual-metadata','work-item-mapping','component-variants','azure-devops-wiki','automated'],
    steps: [
      {
        id: 'fs-step-1-prepare-workflow',
        targetId: 'WorkflowToolbar:WorkflowToolbar:button:new-workflow',
        title: 'step 1: Prepare "sync-figma-work-items" Workspace',
helpMarkdown: 'Creates or resets the isolated **sync-figma-work-items** workspace while keeping **Main workflow** and its extracted\'figma_links\' table intact.',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'registered-hook',
          hookKey: 'figma-sync:prepare-clean-workflow',
          payloadValue: 'sync-figma-work-items',
        },
      },
      {
        id: 'fs-step-2-add-query-sqlite',
        targetId: 'DagCanvas:NodeToolbox:button:add',
        dropTargetSelector: '.dag-canvas',
        title: 'Step 2: Add "Query SQLite" to Read Extracted Figma Links',
helpMarkdown: 'Drag **Query SQLite** from the **Fetch** toolbox onto the canvas to query the 'figma_links\' (**Figmas Extracted from WorkItem Description**) table created in your earlier workflow.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'node-on-canvas',
          expectedValue: 'Query SQLite',
        },
        autoExecute: {
          strategy: 'drag-and-drop',
          nodeTypeId: 'Query SQLite',
        }, >
      }, >
      {
        id: 'fs-step-3-configure-figma-links-query',
        targetId: 'DataNodePanels:QuerySqlitePanel:button:figma-links-results-tab',
        title: 'Step 3: Load & Save the "figma_links" Query',
helpMarkdown: 'Opens **Query SQLite**, selects the derived \'figma_links\' query (l'SELECT url, work_item_ids, work_item_titles,work_item_urls, occurrence_count FROM figma_links ORDER BY occurrence_count DESC, url ASC LIMIT 3\'), saves via I'PUT /api/node-configs/:id\', andcloses the modal cleanly.',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'registered-hook',
          hookKey: 'figma-sync:configure-query-figma-links',
          nodeTypeId: 'Query SQLite',
        },
      },
      {
        id: 'fs-step-4-add-convert-figma',
        targetId: 'DagCanvas:NodeToolbox:button:add',
        dropTargetSelector: '.dag-canvas',
        title: 'Step 4: Add "Convert Figma to JSON"',
helpMarkdown: 'Drag **Convert Figma to JSON** from the **Fetch** toolbox onto the canvas to fetch visual metadata (colors, typography,spacing, dimensions, corner radii) and component variants using your server-side I'FIGMA_PERSONAL_ACCESS_TOKEN\'.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'node-on-canvas',
          expectedValue: 'Convert Figma to JSON',
        },
        autoExecute: {
          strategy: 'drag-and-drop',
          nodeTypeId: 'Convert Figma to JSON',
        },
      },
      {
        id: 'fs-step-5-connect-query-to-figma',
        targetId: 'DagNode:DagNode:button:connect-input',
        title: 'Step 5: Connect "Query SQLite" → "Convert Figma to JSON"',
helpMarkdown: 'Connect **Query SQLite** to **Convert Figma to JSON** so the selected Figma URLs from \'figma_links\' flow directly into theextraction queue.',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'connect-nodes',
          sourceNodeTypeId: 'Query SQLite',
          nodeTypeId: 'Convert Figma to JSON',
        },
      },
      {
        id: 'fs-step-6-enable-batch-figma',
        targetId: 'MetadataPanels:ConvertFigmaToJsonPanel:input:process-all-discovered-u',
        title: 'Step 6: Enable Batch Extraction on "Convert Figma to JSON"',
helpMarkdown: 'Opens **Convert Figma to JSON**, checks **Process all discovered URLs** (l'batchAll: truel') using your server PAT, saves theconfiguration, and closes the modal cleanly.',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'registered-hook',
          hookKey: 'figma-sync:configure-convert-figma',
          nodeTypeId: 'Convert Figma to JSON',
        },
      },
      {
        id: 'fs-step-7-add-work-item-mapper',
        targetId: 'DagCanvas:NodeToolbox:button:add',
        dropTargetSelector: '.dag-canvas',
        title: 'Step 7: Add "Map Figma UI Elements to Work Items"',
helpMarkdown: 'Drag **Map Figma UI Elements to Work Items** from the **Transform** toolbox onto the canvas to map extracted Figma UI elementsdirectly to the Work Items linked in \'figma_linksl' and compute design hashes for drift detection.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'node-on-canvas',
          expectedValue: 'Map Figma UI Elements to Work Items',
        },
        autoExecute: {
          strategy: 'drag-and-drop',
          nodeTypeId: 'Map Figma UI Elements to Work Items',
        },
      },
      {
        id: 'fs-step-8-connect-mapper-inputs',
        targetId: 'DagNode:DagNode:button:connect-input',
        title: 'Step 8: Connect Figma Extractions & "figma_links" → Work Item Mapper',
helpMarkdown: 'Connects both **Convert Figma to JSON** and **Query SQLite** (\'figma_links\') into **Map Figma UI Elements to Work Items** soextracted uI elements automatically link to their corresponding Azure DevOps Work Item IDs.',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'registered-hook',
          hookKey: 'figma-sync:connect-mapper-inputs',
          nodeTypeId: 'Map Figma UI Elements to Work Items',
        },
      },
      {
        id: 'fs-step-9-add-figma-wiki-node',
        targetId: 'DagCanvas:NodeToolbox:button:add',
        dropTargetSelector: '.dag-canvas',
        title: 'Step 9: Add "Figma Visual Metadata to DevOps Wiki"',
helpMarkdown: 'Drag **Figma Visual Metadata to DevOps wiki** from the **Transform** toolbox onto the canvas to generate comprehensive AzureDevops wiki Markdown with visual design tokens, component variants, and Work Item alignment tables.',
        advanceTrigger: 'click',
        completioncheck:u
          type: 'node-on-canvas',
          expectedValue: 'Figma Visual Metadata to DevOps Wiki',
        },
        autoExecute: {
          strategy: 'drag-and-drop',
          nodeTypeId: 'Figma Visual Metadata to DevOps Wiki',
        },
      },
      {
        id: 'fs-step-10-connect-mapper-to-wiki',
        targetId: 'DagNode:DagNode:button:connect-input',
        title: 'Step 10: Connect Work Item Mapper → "Figma Visual Metadata to DevOps Wiki"',
        helpMarkdown: 'Connect **Map Figma UI Elements to Work Items** to **Figma Visual Metadata to DevOps Wiki**.',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'connect-nodes',
          sourceNodeTypeId: 'Map Figma UI Elements to Work Items',
          nodeTypeId: 'Figma Visual Metadata to DevOps Wiki',
        },
      },
      {
        id: 'fs-step-11-add-tab-result',
        targetId:'DagCanvas:NodeToolbox:button:add'.
        dropTargetselector:'.dag-canvas',d
        title: 'Step 11: Add "Tab Data Table Result" from Display Toolbox',
helpMarkdown: 'Drag **Tab Data Table Result** from the **Display** toolbox onto the canvas to inspect every synced Figma UI element, visualmetadata specification, design hash, and linked Work Item in the Results dock.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'node-on-canvas',
          expectedValue: 'Tab Data Table Result',
        },
        autoExecute: {
          strategy: 'drag-and-drop',
          nodeTypeId: 'Tab Data Table Result',
        },
      },
      {
        id: 'fs-step-12-connect-wiki-to-tab-result',
        targetId: 'DagNode:DagNode:button:connect-input',
        title: 'Step 12: Connect "Figma Visual Metadata to DevOps Wiki" → "Tab Data Table Result"',
        helpMarkdown: 'Connect **Figma Visual Metadata to DevOps Wiki** to **Tab Data Table Result**.',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'connect-nodes',
          sourceNodeTypeId: 'Figma Visual Metadata to DevOps Wiki',
          nodeTypeId: 'Tab Data Table Result',
        },
      },
      {
        id: 'fs-step-13-run-workflow',
        targetId: 'DagCanvas:DagCanvas:button:run-workflow',
        title: 'Step 13: Run Workflow (>) to Sync Figmas, Map Work Items & Build Wiki',
helpMarkdown: 'click **Run Workflow ()** to execute the complete pipeline using your backend PAT proxy (including automatic \'/meta\' +\'/comments\' fallback for viewer-restricted Figma files).',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'fs-step-14-open-results',
        targetId: 'DagCanvas:DagCanvas:button:open-results',
        title: 'Step 14: Open Synced UI Elements & Work Item Mappings in Results',
helpMarkdown: 'click the **REsuLTs / Tab Data Table Result** sink card to view the extracted Figma UI elements, visual metadata, designhashes, alignment statuses, and linked Work Items.',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'fs-step-15-select-all-rows',
        targetId: 'AdhocResultsTable:AdhocResultsTable:input:select-all',
        title: 'Step 15: Select Synced Rows for DevOps wiki Generation',
        helpMarkdown: 'Check **Select all** in the Results toolbar to send the synced Figma UI element  Work Item rows to **wiki Designer**.',
        advanceTrigger: 'change',
        completionCheck: {
          type: 'input-has-value',
          expectedValue: 'true',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'fs-step-16-generate-devops-wiki',
        targetId: 'App:WikiDesignerContent:button:design-wiki-page',
        title: 'Step 16: Generate Comprehensive DevOps wiki Markdown (.md)',
        helpMarkdown: 'click **Design wiki Page** in **wiki Designer** to view, copy, or download 'figma-design-work-item-wiki.md\' with
        advanceTrigger: 'click',
        completionCheck: {
          type: 'element-exists',
          selector: '.wiki-markdown-preview',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
    ],
  },
  {
    id: 'interactive-lesson-6-cartesian-expansion-user-stories',
    name: 'Automated Guide: Cartesian Expansion (Test Scenarios → User Stories → Tab Data Table Result → wWiki Markdown)',
description: 'Fully automated end-to-end workflow: creates a clean workspace, converts the "Test Scenarios" sheet (Product, Channel, State, Age,Scenario) to JSON, disaggregates multi-state rows via Cartesian Expansion into unique User Stories, routes to Tab Data Table Result, selects rows, andgenerates strict Azure DevOps wiki Markdown (.md).',
    duration: '~2 minutes',
    difficulty: 'beginner',
    createdAt: '2026-11-18T00:00:00.000Z',
    updatedAt: '2026-11-18T00:00:00.000Z',
    tags: ['cartesian-expansion', 'user-stories', 'test-scenarios'. 'tab-data-table-result' 'azure-devops-wiki','automated'l,
    steps: [
      {
        id: 'ce-step-1-prepare-workflow',
        targetId: 'WorkflowToolbar:WorkflowToolbar:button:new-workflow',
        title: 'Step 1: Prepare Isolated "Cartesian User Stories" Workspace',
helpMarkdown: 'click **New workflow (+)* (or click **Continue ** / **Auto-Run Full Demo **) to create or reset an isolated **CartesianUser Stories** DAG workspace so our pipeline runs cleanly.',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'registered-hook',
          hookKey: 'cartesian:prepare-clean-workflow',
          payloadValue: 'Cartesian User Stories',
        },
      },
      {
        id: 'ce-step-2-add-convert-workbook',
        targetId: 'DagCanvas:NodeToolbox:button:add',
        dropTargetSelector: '.dag-canvas',
        title: 'Step 2: Add "Convert Workbook to JSON" from Fetch Toolbox',
        helpMarkdown: 'Drag **Convert Workbook to JSON** from the **Fetch** section of the Node Toolbox onto the **Workflow DAG** canvas.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'node-on-canvas',
          expectedValue: 'Convert Workbook to JSON',
        },
        autoExecute: {
          strategy: 'drag-and-drop',
          nodeTypeId: 'Convert Workbook to JSON',
        },
      },
      {
        id: 'ce-step-3-open-convert-config',
        targetId: 'DagNode:DagNode:button:configure-node',
        title: 'Step 3: Open "Convert Workbook to JSON" Configuration',
helpMarkdown: 'click **Configure** on the **Convert Workbook to JSON** node card to pick the source Excel workbook and **Test Scenarios**sheet.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'modal-open',
          selector: '.modal-backdrop',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
          nodeTypeId: 'Convert Workbook to JSON',
        },
      },
      {
        id: 'ce-step-4-select-test-scenarios-sheet',
        targetId: 'ConvertworkbookPanel:ConvertworkbookPanel:select:select-a-file',
        title: 'Step 4: Select Workbook & Isolate the "Test Scenarios" Sheet',
        helpMarkdown: 'Choose **state Requirements for FIcus eApp.xlsx** and isolate the **Test Scenarios** worksheet containing the 5 columns:
: **Product** (e.g., \'TAWL 2.0\')
: **Channel** (e.g., \'Agent Voice Signaturel')
: **state** (single states, comma-separated lists like \'cT, NY\', or \'All\')
· **Age** (e.g., \'18-85\', \'18-70\')
: **Scenario** (core business rule / validation message).',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'registered-hook',
          hookKey: 'cartesian:select-test-scenarios-sheet',
          nodeTypeId: 'Convert Workbook to JSON',
        },
      },
      {
        id: 'ce-step-5-save-convert-config',
        targetId: 'NodeConfigModal:NodeConfigModal:button:save-configuration',
        title: 'Step 5: Save "Convert Workbook to JSON" Configuration',
        helpMarkdown: 'click **Save** to persist the **Test Scenarios** workbook selection.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'element-not-exists',
          selector: '.modal-backdrop',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id:'ce-step-6-add-cartesian-expansion',.
        targetId:DagCanvas:NodeToolbox:button:add',d
        dropTargetSelector: '.dag-canvas',
        title: 'Step 6: Add "Cartesian Expansion" from Transform Toolbox',
        helpMarkdown: 'Drag **Cartesian Expansion** from the **Transform** section of the Node Toolbox onto the **Workflow DAG** canvas.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'node-on-canvas',
          expectedValue: 'Cartesian Expansion',
        },
        autoExecute: {
          strategy: 'drag-and-drop',
          nodeTypeId: 'Cartesian Expansion',
        },
      },
      {
        id: 'ce-step-7-connect-workbook-to-cartesian',
        targetId: 'DagNode:DagNode:button:connect-input',
        title: 'Step 7: Connect "Convert Workbook to JSON" → "Cartesian Expansion"',
        helpMarkdown: 'Connect **output** on **Convert Workbook to JSON** to the **data** input port on **Cartesian Expansion**.',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'connect-nodes',
          sourceNodeTypeId: 'Convert Workbook to JSON',
          nodeTypeId: 'Cartesian Expansion'

      },
      {
        id: 'ce-step-8-open-cartesian-config',
        targetId: 'DagNode:DagNode:button:configure-node',
        title: 'step 8: Inspect "Cartesian Expansion" Disaggregation Preview',
helpMarkdown: 'click **Configure** on **Cartesian Expansion** to verify the **Test Scenarios** column mappings (\'Product\', \'Channel\',\'statel', \'Agel', \'Scenariol'), **"All" State** disaggregation policy, and live preview of unique \'us-oo1l'... user stories.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'modal-open',
          selector: '.modal-backdrop',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
          nodeTypeId: 'Cartesian Expansion',
        },
      },
      {
        id: 'ce-step-9-save-cartesian-config',
        targetId: 'NodeConfigModal:NodeConfigModal:button:save-configuration',
        title: 'Step 9: Confirm & Close "Cartesian Expansion" Settings',
        helpMarkdown: 'click **Save* (or **close** when already matching defaults) to confirm the Cartesian disaggregation settings.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'element-not-exists',
          selector: '.modal-backdrop',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'ce-step-10-add-tab-data-table-result',
        targetId: 'DagCanvas:NodeToolbox:button:add',
        dropTargetSelector: '.dag-canvas',
        title: 'Step 10: Add "Tab Data Table Result" from Display Toolbox',
helpMarkdown: 'Drag **Tab Data Table Result** from the **Display** section of the Node Toolbox onto the **Workflow DAG** canvas to render thedisaggregated user stories and allow row selections for wiki generation.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'node-on-canvas',
          expectedValue: 'Tab Data Table Result',
        },
        autoExecute: {
          strategy: 'drag-and-drop',
          nodeTypeId: 'Tab Data Table Result',
        },
      },
      {
        id: 'ce-step-11-connect-cartesian-to-tab-result',
        targetId: 'DagNode:DagNode:button:connect-input',
        title: 'Step 11: Connect "Cartesian Expansion" → "Tab Data Table Result"',
        helpMarkdown: 'Connect **output** on **Cartesian Expansion** to the **data** input port on **Tab Data Table Result**.',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'connect-nodes',
          sourceNodeTypeId: 'Cartesian Expansion',
          nodeTypeId: 'Tab Data Table Result',
        },
      },
      {
        id: 'ce-step-12-run-workflow',
        targetId: 'DagCanvas:DagCanvas:button:run-workflow',
        title: 'Step 12: Run Workflow () to Disaggregate & Persist User Stories',
        helpMarkdown: 'click **Run Workflow (→)** to execute:
I'Convert Workbook to JSON\' → \'Cartesian Expansion\' → \'Tab Data Table Result\'.

Every unique combination of **Product + Channel + State + Age Range + Scenario** is persisted to I'cartesian_user_storiesl' and streamed to theResults dock!',
        advanceTrigger:'click',
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'ce-step-13-open-results-sink',
        targetId: 'DagCanvas:DagCanvas:button:open-results',
        title: 'Step 13: Open "Tab Data Table Result" in the Results Panel'
helpMarkdown: 'click the **REsuLTs / Tab Data Table Result** sink card on the canvas to focus the disaggregated User Stories table in theResults dock.,
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'ce-step-14-select-all-user-stories',
        targetId: 'AdhocResultsTable:AdhocResultsTable:input:select-all',
        title: 'Step 14: Select Expanded User Story Rows for Wiki Generation',
        helpMarkdown: 'Check **Select all** in the **Tab Data Table Result** toolbar (or filter by \'statel', \'age_rangel', \'productl', or
        advanceTrigger: 'change',
        completionCheck: {
          type: 'input-has-value',
          expectedValue: 'true',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'ce-step-15-design-azure-devops-wiki',
        targetId: 'App:WikiDesignerContent:button:design-wiki-page',
        title: 'Step 15: Generate Strict Azure DevOps Wiki Markdown (.md)',
helpMarkdown: 'click **Design Wiki Page** in the **wiki Designer** panel to generate \'cartesian-user-stories-wiki.md\' in strict Azure DevopsWiki Markdown format with YAML metadata frontmatter,\'[[_ToC_]]\', and a complete, independent \'## US-[ID]: [Product] - [Channel]] - [State] ([AgeRange])l' + Gherkin Acceptance Criteria block for every single selected row!',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'element-exists',
          selector: '.wiki-markdown-preview',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
    ],
  },
  {
    id: 'interactive-lesson-1-build-adhoc-query',
    name: 'Lesson 1: Build an Adhoc Query View (Toolbox → Canvas → Configure → Results)',
description: 'End-to-end automated lesson: drags Adhoc Query View from the Display Toolbox onto the DAG Canvas, opens Configure Results, selectscolumns, builds the SQL query, previews, and saves.',
    duration: '~2 minutes',
    difficulty: 'beginner',
    createdAt: '2026-10-31T00:00:00.000Z',
    updatedAt: '2026-10-31T00:00:00.000Z',
    tags:['adhoc-query','drag-and-drop','configure-modal','results'],
    steps:[
      {
        id: 'adhoc-step-1-drag-from-toolbox',
        targetId: 'DagCanvas:NodeToolbox:button:add',
        dropTargetSelector: '.dag-canvas',
        title: 'Step 1: Drag "Adhoc Query View" from Toolbox to Canvas',
helpMarkdown: 'Drag **Adhoc Query View** from the **Display** section of the Node Toolbox onto the **workflow DAG** canvas (or simply click**Continue ** and watch the tutorial drag and place it for you).',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'node-on-canvas',
          expectedValue: 'Adhoc Query View',
        },
        autoExecute: {
          strategy: 'drag-and-drop',
          nodeTypeId:'Adhoc QueryView'.
        }, >
      },
      {
        id: 'adhoc-step-2-inspect-canvas-node',
        targetId: 'DagNode:DagNode:button:configure-node',
        title: 'step 2: Open "Configure Results" on the Adhoc Query View Card',
helpMarkdown: 'Notice that **Adhoc Query View** is now placed on the DAG canvas and automatically connected by a cyan dashed route to its**RESULTS / Adhoc Query View** sink!

Click **Configure Results** on the node card (or click **Continue ** to open the modal automatically).',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'modal-open',
          selector: '.modal-backdrop',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
          nodeTypeId: 'Adhoc Query View',
        },
      },
      {
        id: 'adhoc-step-3-check-column',
        targetId: 'DataNodePanels:QuerySqlitePanel:input:pk-not-null',
        title: 'Step 3: Check Columns in the SQLite Table Picker',
        helpMarkdown: 'Inside the **Adhoc Query View** modal, the **Database object** defaults to \'main_workflow.work_items ((table)\'.

Check one or more column checkboxes (such as 'idl', \'titlel', or \'statel'), or click **Continue ** to check the column automatically.',
        advanceTrigger: 'change',
        completionCheck: {
          type: 'input-has-value',
          expectedValue: 'true',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
          payloadValue: 'true',
        },
      },
      {
        id: 'adhoc-step-4-add-query',
        targetId: 'DataNodePanels:QuerySqlitePanel:button:add-selected-columns',
        title: 'Step 4: Click "+ Add selected columns" to Generate the SQL Query',
helpMarkdown: 'Now click **+ Add selected columns** (or **+ SQL query**) to generate a named read-only SQLite \'SELECT\' query for yourResults view.

Click **Continue ** to inject the query into the form automatically.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'element-exists',
          selector: 'fieldset.query-editor',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'adhoc-step-5-preview-query',
        targetId: 'DataNodePanels:QuerySqlitePanel:button:querying',
        title: 'Step 5: Click "Preview" to Load Table Columns & Rows',
helpMarkdown: 'Now that your SQLite query is added, click **Preview** next to Maximum rows per table (or click **Continue **) to execute thequery and populate the **Source table**, **Table headers**, **Group by**, **Sort**, and **Filters** controls below!',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'adhoc-step-6-save-modal',
        targetId: 'NodeConfigModal:NodeConfigModal:button:save-configuration',
        title: 'Step 6: Save Configuration & Publish Results Tab',
helpMarkdown: 'click **Save** in the bottom-right footer of the modal (or click **Continue **) to persist your Adhoc Query View configurationto SQLite and return to the canvas.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'element-not-exists',
          selector: '.modal-backdrop',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'adhoc-step-7-open-results-tab',
        targetId: 'DagCanvas:DagCanvas:button:open-results',
        title: 'step 7: Click the Results Sink to Inspect the 1,ooo Rows',
        helpMarkdown: 'Your **Adhoc Query View** is now live and shows **1,ooo** rows in the **Results** panel!

Click the **REsuLTs / Adhoc Query View** sink card on the canvas (or click **Continue **) to switch directly to your new **Adhoc Query View** resultstab and inspect the data.',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
    ],
  },
  { >
    id:'interactive-lesson-2-startup-layout'.
    name: 'Lesson 2: Core Screen Layout & Startup Workbench Controls',
description: 'Hands-on walkthrough of the startup screen: Header & AuthBar, Left Workflows & Table Options, Execution Controls, Center DAG Canvas& Results Dock, and Right Designer Drawers.',
    duration: '~3 minutes',
    difficulty: 'beginner',
    createdAt: '2026-10-31T00:00:00.000Z',
    updatedAt: '2026-10-31T00:00:00.000Z',
    tags: ['startup','layout','onboarding'],
    steps:[
      {
        id: 'layout-1-workflows-catalog',
        targetId: 'WorkflowToolbar:WorkflowToolbar:button:refresh-workflows',
        title: 'Step 1: Left Sidebar - Saved Workflows Toolbar',
        helpMarkdown: 'Welcome to **The Matrix**!
The **workflows** region in the left sidebar manages isolated workflow workspaces (' + -'Main workflow', 'figma flow' + '):
: **Refresh Workflows**: Reloads the catalog from \'/api/workflows\'.
: **New Workflow (+)**: Creates a fresh workflow with its own isolated SQLite database.
: **Import / Export**: Load or download portable \'.jsonl' workflow definitions.

Click **Refresh workflows** or click **Continue **.',
        advanceTrigger: 'click',
        autoExecute: { strategy: 'dom-synthetic' },
      },
      {
        id: 'layout-2-table-filters-toggle',
        targetId: 'App:App:button:table-filters',
        title: 'Step 2: Left Sidebar - Table Options Toggle',
helpMarkdown: 'click the **Table filters** icon in the Workflows header (or click **Continue **) to toggle the **Table Options** panel(\'#table-options-panell') where multi-level grouping and column filters appear for the active Results grid.',
        advanceTrigger: 'click',
        autoExecute: { strategy: 'dom-synthetic' },
      },
      {
        id: 'layout-3-dag-settings',
        targetId: 'DagCanvas:DagCanvas:button:dag-settings',
        title: 'Step 3: Execution Bar - Toggle DAG Flow Options',
helpMarkdown: 'In the **workflow Execution Controls** bar below Saved Workflows, click **DAG settings** (or click **Continue **) to revealthe **workbook path** override, canvas **Grid** checkbox, and **Connections** toggle.',
        advanceTrigger: 'click',
        autoExecute: { strategy: 'dom-synthetic' },
      },
      {
        id: 'layout-4-results-dock',
        targetId: 'App:App:button:figmas-extracted-from-wo',
        title: 'Step 4: Center Lower - Switch Results Dock Tabs',
helpMarkdown: 'Below the DAG canvas is the **Results** panel. Click **Figmas Extracted from Work Item Description** (or click **Continue **)to switch between **Work Item Matches**, **Figma Links**, and dynamic **Adhoc Query View** tabs.',
        advanceTrigger: 'click',
        autoExecute: { strategy: 'dom-synthetic' },
      },
      {
        id: 'layout-5-right-toolbox-search',
        targetId: 'DagCanvas:NodeToolbox:input:search-nodes',
        title: 'Step 5: Right Sidebar - Search the 23-Node Toolbox',
helpMarkdown: 'In the right **workflow Designer** sidebar, type a keyword into **Search nodes** (or click **Continue ** to filter the 5Toolbox regions automatically).',
        advanceTrigger: 'input',
        autoExecute: { strategy: 'dom-synthetic', payloadValue: 'Query' },
      },
      {
        id: 'layout-6-clear-toolbox-search',
        targetId: 'DagCanvas:NodeToolbox:input:search-nodes',
        title: 'Step 6: Reset Toolbox Search to View All 5 Regions',
helpMarkdown: 'click **Continue ** to clear the search filter and restore all 5 regions (**Fetch**, **Search**, **Persist**, **Transform**,**Display**).',
        advanceTrigger: 'input',
        autoExecute: { strategy: 'dom-synthetic', payloadValue: -- },
      },
    ],
  },
  {
    id: 'interactive-lesson-3-configure-modal-forms',
    name: 'Lesson 3: Configure Modal Forms & Supplemental Schema',
description: 'walkthrough of NodeConfigModal, custom node panels, Supplemental Schema JSON pointer definitions, and dirty-state tracking acrossall 23 DAG node types.',
    duration: '~3 minutes',
    difficulty: 'intermediate',
    createdAt: '2026-10-31T00:00:00.000Z',
    updatedAt: '2026-10-31T00:00:00.000Z',
    tags:['configure-modal','forms','all-dag-types'],
    steps: [
      {
        id: 'cfg-1-open-modal',
        targetId: 'DagNode:DagNode:button:configure-node',
        title: 'Step 1: Open the Node Configuration Modal',
helpMarkdown: 'click **Configure** (or **Configure Results**) on a DAG node card to launch \'NodeConfigModall', or click **Continue ** toopen it automatically.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'modal-open',
          selector: '.modal-backdrop',
        },
        autoExecute: { strategy: 'dom-synthetic' },
      },
      {
        id: 'cfg-2-tab-name',
        targetId: 'DataNodePanels:AdhocQueryViewPanel:input:tab-name',
        title: 'Step 2: Customize the Results Tab Name in the Form',
        helpMarkdown: 'Every node type mounts its dedicated form panel inside I'NodeConfigModall'.
Edit the **Tab name** field (or click **Continue ** to type \'Active Work Items View\' automatically).',
        advanceTrigger: 'input',
        autoExecute: { strategy: 'dom-synthetic', payloadValue: 'Active Work Items View' },
      },
      {
        id: 'cfg-3-supplemental-schema',
        targetId: 'NodeConfigModal:NodeConfigModal:textarea:supplemental-schema-json',
        title: 'Step 3: Expand & Edit Supplemental Schema and Relationships',
        helpMarkdown: 'At the bottom of **every** node's Configure modal is the **Supplemental schema and relationships** JSON editor:
: Use JSON pointer paths (such as \'/orders/*/customerId\') to declare explicit field types, business \'keys\', and foreign-key \'relationships\'.
: Click **Continue ** to automatically expand the section and validate the schema JSON.',
        advanceTrigger: 'input',
        autoExecute: { strategy: 'dom-synthetic', payloadValue: '{}' },
      },
      {
        id: 'cfg-4-close-modal',
        targetId: 'NodeConfigModal:NodeConfigModal:button:cancel',
        title: 'step 4: Close or Save the Configuration Modal',
        helpMarkdown: 'The footer tracks canonical JSON diffs against the saved baseline (\'No changes\' vs. I'Unsaved changesl').
Click **Close / Cancel** (or click **Continue **) to close the modal.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'element-not-exists',
          selector: '.modal-backdrop',
        },
        autoExecute: { strategy: 'dom-synthetic' },
      },
    ],
  },
  {
    id: 'interactive-lesson-4-data-modals-and-grids',
    name: 'Lesson 4: Per-Node SQLite Inspector & Edit History Time-Travel',
description: 'Walkthrough of the per-node SQLite Database Inspector modal, executing live read-only SQL previews, and restoring checkpoints in theEdit History Browser.',
    duration: '~3 minutes',
    difficulty: 'intermediate',
    createdAt: '2026-10-31T00:00:00.000Z',
    updatedAt: '2026-10-31T00:00:00.000Z',
    tags: ['sqlite','history','inspector'],
    steps: [
      {
        id: 'data-1-open-sqlite',
        targetId: 'DagNode:DagNode:button:open-sqlite-source-for',
        title: 'Step 1: Open the Per-Node SQLite Database Inspector',
        helpMarkdown: 'Every DAG node card has a **Database** icon in its top-right header.
Click the **Database** icon (or click **Continue **) to open \'NodeDatabaseInspector\' scoped to that node's underlying SQLite tables.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'element-exists',
          selector: '.database-inspector',
        },
        autoExecute: { strategy: 'dom-synthetic' },
      },
      {
        id: 'data-2-run-sqlite-query',
        targetId: 'NodeDatabaseInspector:NodeDatabaseInspector:button:querying',
        title: 'Step 2: Execute a Read-Only SQLite Preview Query',
        helpMarkdown: 'Inside the **SQLite Inspector**, you can inspect column types, primary keys, I'CREATE TABLE\' DDL, and foreign keys.
Click **Query SQLite** (or click **Continue **) to execute the read-only SQL query and preview rows right in the modal.',
        advanceTrigger: 'click',
        autoExecute: { strategy: 'dom-synthetic' },
      },
      {
        id: 'data-3-close-sqlite',
        targetId: 'NodeDatabaseInspector:NodeDatabaseInspector:button:close-database-inspector',
        title: 'Step 3: Close the SQLite Database Inspector',
        helpMarkdown: 'click **Close (×)** (or click **Continue **) to exit the SQLite Inspector.',
        advanceTrigger:'click'.
        completionCheck: {
          type: 'element-not-exists',
          selector: '.database-inspector',
        },
        autoExecute: { strategy: 'dom-synthetic' },
      },
      {
        id: 'data-4-open-history',
        targetId: 'DagCanvas:DagCanvas:button:view-edit-history',
        title: 'Step 4: Open the Workflow Edit History Browser',
helpMarkdown: 'click the **View edit history** clock icon in the execution bar (or click **Continue **) to inspect all timestamped graph andconfiguration checkpoints.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'element-exists',
          selector: '.history-browser-overlay',
        },
        autoExecute: { strategy: 'dom-synthetic' },
      },
      {
        id: 'data-5-close-history',
        targetId: 'HistoryBrowser:HistoryBrowser:button:close-history-browser',
        title: 'Step 5: Close Edit History Browser',
helpMarkdown: 'Inside **Edit History**, you can click **Restore** on any prior entry to roll back the entire DAG. Click **Close (×)** (orclick **Continue **) to finish the lesson!',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'element-not-exists',
          selector: '.history-browser-overlay',
        },
        autoExecute: { strategy: 'dom-synthetic' },
      },
    ],
  },
  {
    id: 'interactive-lesson-5-qualiframe-test-scenario-map',
    name: 'Lesson 5: Qualiframe CSv Hierarchy -→ Dynamic PK/FK SQLite Tables → 1:N Test Scenario Matrix',
description: 'End-to-end guided workflow for C:llDevCodellFicusEapp-UIAutomationllFicusEapp: extracts folder & Csv hierarchy into JSON, persistsdynamic typed csv tables with PK/FK relationships, correlates Excel "Test Scenarios" 1-to-many across Csv rows, displays results in Tab Data TableResult / Adhoc Query View, and generates a Markdown Traceability Matrix in wiki Designer.',
    duration: '~4 minutes',
    difficulty: 'intermediate',
    createdAt: '2026-11-02T00:00:00.000Z',
    updatedAt: '2026-11-02T00:00:00.000Z',
    tags:['qualiframe','persist-json','pk-fk','test-scenarios','wiki-matrix','tab-data-table-result'],
    steps: [
      {
        id: 'qf-step-1-add-qualiframe-node',
        targetId: 'DagCanvas:NodeToolbox:button:add',
        dropTargetSelector: '.dag-canvas',
        title: 'Step 1: Ensure "Qualiframe Data to JSON" Is on the Canvas',
helpMarkdown: 'Drag **Qualiframe Data to JSON** from the **Fetch** section of the Node Toolbox onto the **Workflow DAG** canvas (if it isalready on your **Test Scenario map** canvas, this step marks complete automatically).',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'node-on-canvas',
          expectedValue: 'Qualiframe Data to JSON',
        },
        autoExecute: {
          strategy: 'drag-and-drop',
          nodeTypeId: 'Qualiframe Data to JSON',
        },
      },
      {
        id: 'qf-step-2-open-qualiframe-config',
        targetId: 'DagNode:DagNode:button:configure-node',
        title: 'Step 2: Configure "Qualiframe Data to JSON" Root Directory',
helpMarkdown: 'click **Configure** on the **Qualiframe Data to JSON** node card (or click **Continue **) to configure the FicusEapp rootfolder path.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'modal-open',
          selector: '.modal-backdrop',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
          nodeTypeId: 'Qualiframe Data to JSON',
        },
      },
      {
        id: 'qf-step-3-set-ficuseapp-folder-path',
        targetId: 'NodeConfigModal:NodeConfigModal:input:number',
        title: 'Step 3: Set Root Folder Path to C:\\DevCodellFicusEapp-UIAutomationllFicusEapp',
        helpMarkdown: 'Set **Root Folder Path** to:
\'C:\\DevCode\\FicusEapp-UIAutomation\\FicusEapp\

The scanner recursively traverses \'TestDatal', \'TestPlanll<Segment>\', and \'TestLabl', uses the **first row of each csv as column names**, andautomatically infers SQLite data types (\'INTEGER\',\'REAL\',\'BOOLEAN\',\'DATETIME\',\'JSON\',\'TEXT\').',
        advanceTrigger: 'input',
        completionCheck: {
          type: 'input-has-value',
          expectedValue: 'FicusEapp',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
          nodeTypeId: 'Qualiframe Data to JSON',
          payloadValue: 'C:l\DevCodel\FicusEapp-UIAutomation\\FicusEapp',
        },
      },
      {
        id: 'qf-step-4-save-qualiframe-config',
        targetId: 'NodeConfigModal:NodeConfigModal:button:save-configuration',
        title: 'Step 4: Save "Qualiframe Data to JSON" Configuration',
        helpMarkdown: 'click **Save* (or **close** if already saved) to persist the root folder path.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'element-not-exists',
          selector: '.modal-backdrop',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'qf-step-5-add-persist-json',
        targetId: 'DagCanvas:NodeToolbox:button:add',
        dropTargetSelector: '.dag-canvas',
        title: 'Step 5: Add "Persist JSON" to the Canvas',
        helpMarkdown: 'Drag **Persist JSON** from the **Persist** section of the Node Toolbox onto the **Workflow DAG** canvas.

when **Persist JSON** runs on a Qualiframe hierarchy, it automatically creates:
ooo 1. \'qualiframe_folders\'(self-referencing \'parent_folder_id\’ -→ \'folder_id\’ PK/FK hierarchy)
oo1 2.\'qualiframe_csv_files\' (\'folder_id\' FK → \'qualiframe_folders\')
3. Dynamic per-Csv child tables (\'qf_testdata_startapp\', \'qf_testplan_launch_app_create_appl', etc.) with inferred column types and FKs to\'file_id\'&\'folder_id\'
4. 'excel_test_scenariosl' & 'scenario_csv_correlationsl' (1-to-Many mapping from Excel **"Test Scenarios"* to csv rows across tables).',
        advanceTrigger:'click',
        completionCheck: {
          type: 'node-on-canvas',
          expectedValue: 'Persist JSON',
        },
        autoExecute: {
          strategy: 'drag-and-drop',
          nodeTypeId: 'Persist JSON',
        },
      },
      {
        id: 'qf-step-6-connect-qualiframe-to-persist',
        targetId: 'DagNode:DagNode:button:connect-input',
        title: 'Step 6: Connect "Qualiframe Data to JSON" → "Persist JSON"',
helpMarkdown: 'click the **output** port on **Qualiframe Data to JSON**, then click the **data** input port on **Persist JSON** (or click**Continue ** to connect them automatically).',
        advanceTrigger:'click',
        autoExecute: {
          strategy: 'connect-nodes',
          sourceNodeTypeId: 'Qualiframe Data to JSON',
          nodeTypeId: 'Persist JSON',
        },
      },
      {
        id: 'qf-step-7-add-tab-data-table-result',
        targetId: 'DagCanvas:NodeToolbox:button:add',
        dropTargetSelector: '.dag-canvas',
        title: 'Step 7: Add "Tab Data Table Result" to the Canvas',
        helpMarkdown: 'Drag **Tab Data Table Result** from the **Display** section of the Node Toolbox onto the **Workflow DAG** canvas.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'node-on-canvas',
          expectedValue: 'Tab Data Table Result',
        },
        autoExecute: {
          strategy: 'drag-and-drop',
          nodeTypeId: 'Tab Data Table Result',
        },
      },
      {
        id: 'qf-step-8-connect-persist-to-tab-result',
        targetId: 'DagNode:DagNode:button:connect-input',
        title: 'Step 8: Connect "Persist JSON" -→ "Tab Data Table Result"',
helpMarkdown: 'click the **output** port on **Persist JSON**, then click the **data** input port on **Tab Data Table Result** (or click**Continue ** to connect them automatically).',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'connect-nodes',
          sourceNodeTypeId: 'Persist JSON',
          nodeTypeId: 'Tab Data Table Result',
        },
      },
      {
        id: 'qf-step-9-run-workflow',
        targetId: 'DagCanvas:DagCanvas:button:run-workflow',
        title: 'Step 9: Run the Workflow () to Extract, Persist & Correlate',
        helpMarkdown: 'click the **Run Workflow ()** button in the execution bar (or click **Continue **) to execute:
\'Qualiframe Data to JSON\' → \'Persist JSON\' → \'Tab Data Table Result\'.

The tutorial waits for all 3 nodes to turn **green** and populate the **Results** table!',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'qf-step-10-inspect-sqlite-pk-fk',
        targetId: 'DagNode:DagNode:button:open-sqlite-source-for',
        title: 'Step 10: Inspect the Dynamic PK/FK Tables in SQLite Inspector',
        helpMarkdown: 'click the **Database** icon on **Persist JSON** (or click **Continue **) to open \'NodeDatabaseInspector\'.

Here you can inspect the generated DDL, inferred column types, and I'FOREIGN KEY\' constraints for:
o74 ·\'qualiframe_folders\'&\'qualiframe_csv_files\'
: \'qualiframe_csv_rows\' & \'scenario_csv_correlations\'
: Every dynamic I'qf_*\' csv table nested under the folder structure!',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'element-exists',
          selector: '.database-inspector',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
          nodeTypeId: 'Persist JSON',
        },
      },
      {
        id: 'qf-step-11-close-sqlite-inspector',
        targetId: 'NodeDatabaseInspector:NodeDatabaseInspector:button:close-database-inspector',
        title: 'step 11: Close the SQLite Inspector',
        helpMarkdown: 'click **close (×)** (or click **Continue →**) to close the SQLite Inspector.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'element-not-exists',
          selector: '.database-inspector',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'qf-step-12-open-persist-json-mapper',
        targetId: 'DagNode:DagNode:button:configure-node',
        title: 'Step 12: Open "Persist JSON" to View/Edit 1-to-Many Scenario + Csv Mappings',
helpMarkdown: 'click **Configure** on **Persist JSON** (or click **Continue **) to open the **Persisted Dynamic Csv Tables** viewer and theinteractive **1-to-Many Excel "Test Scenarios" → Qualiframe csv Row Mapper**.

Inside this modal you can select any Excel Test Scenario and physically map additional csv rows across any csv table!',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'modal-open',
          selector: '.modal-backdrop',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
          nodeTypeId: 'Persist JSON',
        },
      },
      {
        id: 'qf-step-13-close-persist-json-modal',
        targetId: 'NodeConfigModal:NodeConfigModal:button:cancel',
        title: 'Step 13: Close the Persist JSON Modal',
        helpMarkdown: 'click **close** (or click **Continue **) to return to the canvas and inspect the **Results** panel.',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'element-not-exists',
          selector: '.modal-backdrop',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'qf-step-14-select-all-results-rows',
        targetId: 'AdhocResultsTable:AdhocResultsTable:input:select-all',
        title: 'Step 14: Select Correlated Rows in the Results Section',
        helpMarkdown: 'In the **Results* panel at the bottom of the screen:
: Use the **Table:** dropdown to switch between \'scenario_csv_correlations\' (1-to-Many Test Scenario → csv rows), \'qualiframe_csv_rowsl',\'qualiframe_folders\',\'qualiframe_csv_files\', or any individual \'qf_*\' csv table!
· Check **Select all** (or click **Continue **) to send the correlated rows to the **wiki Designer**.'
        advanceTrigger: 'change',
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'qf-step-15-design-wiki-matrix',
        targetId: 'App:WikiDesignerContent:button:design-wiki-page',
        title: 'Step 15: Generate the 1-to-Many Markdown Matrix Table in Wiki Designer',
        helpMarkdown: 'In the right-hand **Wiki Designer* panel, click **Design Wiki Page** (or click **Continue **).

This generates a complete **Markdown Traceability Matrix** showing each Excel Test Scenario mapped **one-to-many (1:N)** to all correlated csv rowsacross the persisted csv tables, ready to **Copy** or **Download**!',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
    ],
  },
];
