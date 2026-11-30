import { TourWorkflow } from '../features/copilot-guide/types.js';

export interface DagNodeHelpSpec {
  id: string;
  label: string;
  region: 'Fetch' | 'Search' | 'Persist' | 'Transform' | 'Display';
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
    outputs: 'Output (work-items)',
    summary: 'Queries Azure DevOps via WIQL (or skips when in Cached-Only mode) and outputs matching work item IDs with incremental ChangedDate watermarks.',
    configFormUsed: 'WorkItemCachePanel + Guided WIQL ConfigSteps',
    formControlsSummary: [
      'Step 1: Local Work Item Cache status banner, 4 stat cards (Cached, Images, Newest change, In-scope count), type distribution bars, and Reset Watermark button.',
      'Step 2: Refresh work item cache boolean toggle (enabled) & Incremental Updates toggle (incrementalUpdates).',
      'Step 3: WIQL WHERE Clause chip builder (Project CxU, Changed 180d, Relisoft Support, Chimera) + WIQL textarea + ADO Project for Comments input.',
      'Step 4: Max Work Items to Query (maxWorkItems), ID Offset (pageOffset), IDs to Upsert This Run (pageSize).',
      'Step 5: Verify Query Scope live Test Query button (/api/wiql/count).',
    ],
  },
  {
    id: 'convert-workbook-to-json',
    label: 'Convert Workbook to JSON',
    region: 'Fetch',
    telemetry: 'workbook',
    inputs: 'None (Source Node)',
    outputs: 'Output (workbook)',
    summary: 'Streams Excel workbooks (.xlsx/.xlsm/.xls) from /input, parses sheets, columns, and row bounds with 5-stage progress, and outputs structured workbook JSON.',
    configFormUsed: 'ConvertWorkbookPanel',
    formControlsSummary: [
      'Workbook file selector dropdown populated from /api/input-files.',
      '5-Stage Streaming Load Progress bar (Find files -> Read -> Parse -> Convert -> Build controls).',
      'Worksheet multi-select checkboxes with row counts and parse duration.',
      'Per-sheet Column inclusion checkboxes and Start Row / End Row numeric range inputs.',
      'Live Transformed Rows preview table with Refresh Preview (↻) and immediate Save to Local DB button.',
    ],
  },
  {
    id: 'convert-figma-to-json',
    label: 'Convert Figma to JSON',
    region: 'Fetch',
    telemetry: 'worksheets',
    inputs: 'data (json, optional, multiple)',
    outputs: 'Output (json)',
    summary: 'Discovers Figma design URLs from connected upstream inputs or manual file keys, extracts Figma node hierarchies, applies supplemental node annotations, and persists design JSON.',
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
    outputs: 'Output (json)',
    summary: 'Executes up to 10 named read-only SQLite SELECT queries with bound JSON scalar parameters against the workflow SQLite database and attached databases.',
    configFormUsed: 'QuerySqlitePanel + DatabaseObjectPicker',
    formControlsSummary: [
      'DatabaseObjectPicker searchable dropdown of tables & views + Refresh button.',
      'Database column picker checkboxes with SQL type, PK, and NOT NULL badges + Foreign Keys viewer.',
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
    outputs: 'Output (test-metadata)',
    summary: 'Scans UI automation test projects (feature files, step definitions, page objects, test-data CSVs) and correlates test steps with spreadsheet data.',
    configFormUsed: 'Schema-Driven ConfigSteps (extract-test-metadata)',
    formControlsSummary: [
      'Step 1 (Project Location): Test Project Root Directory (testProjectPath) & Test Plan CSV Directory (testPlanDirectory).',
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
    outputs: 'Output (directory-structure)',
    summary: 'Scans a root folder hierarchy for CSV files and converts directory + CSV contents into hierarchical, flat, nested-by-folder, or csv-array JSON.',
    configFormUsed: 'Schema-Driven ConfigSteps (qualiframe-scanner)',
    formControlsSummary: [
      'Step 1 (Directory Configuration): Root Folder Path (folderPath) & Enable Browser Folder Selection toggle.',
      'Step 2 (Output Options): Include Folder Hierarchy toggle, Flatten Output Structure toggle, and Output Format (hierarchical | flat | nested-by-folder | csv-array).',
      'Step 3 (Performance Tuning): Max CSV File Size MB (maxFileSize) & Max Rows Per CSV (maxRowsPerFile).',
    ],
  },
  {
    id: 'search-azure-devops',
    label: 'Search Stored Work Items',
    region: 'Search',
    telemetry: 'phraseMatches',
    inputs: 'phrases (phrases), cache (work-items, optional)',
    outputs: 'Output (matches)',
    summary: 'Matches derived and custom search phrases against the local SQLite work item cache, streaming live phrase traces and allowing granular match selection.',
    configFormUsed: 'SearchStoredWorkItemsPanel + SearchTracePanel',
    formControlsSummary: [
      'Step 1: Confirm connected phrase count x cached work item count & cache freshness stats.',
      'Step 2: Preview search now button (/search-preview), Stop button, Show last run instead button, and 2-stage streaming progress bar.',
      'Step 3: Embedded WorkItemMatchesGrid with Type/State/Updated-by/Assigned-to filters, 3-level grouping, and row selection checkboxes.',
      'Live Search Trace Panel streaming per-phrase WIQL and match counts.',
    ],
  },
  {
    id: 'search-figmas',
    label: 'Search Figmas',
    region: 'Search',
    telemetry: 'contentSync',
    inputs: 'phrases (phrases), cache (work-items, optional)',
    outputs: 'Output (matches)',
    summary: 'Searches cached work item descriptions and metadata for Figma links matching upstream search phrases and routes results to the Figma links tab.',
    configFormUsed: 'SearchStoredWorkItemsPanel + SearchTracePanel',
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
    outputs: 'Output (work-items)',
    summary: 'Fetches full Azure DevOps work item fields, HTML descriptions, comments, attachments, and links in configurable batches and upserts them into SQLite.',
    configFormUsed: 'WorkItemCachePanel + Batch Size ConfigStep',
    formControlsSummary: [
      'Step 1: WorkItemCachePanel reviewing stored work item counts, extracted image counts, and type breakdown bars.',
      'Step 2: Content Fetch Batch Size (contentBatchSize) numeric input (default 200).',
    ],
  },
  {
    id: 'persist-json',
    label: 'Persist JSON',
    region: 'Persist',
    telemetry: 'worksheets',
    inputs: 'data (json)',
    outputs: 'Output (json)',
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
    formControlsSummary: [
      'Uses automatic upstream match persistence plus optional Supplemental Schema & Relationships JSON pointer definitions.',
    ],
  },
  {
    id: 'sync-work-item-content',
    label: 'Sync Work Item Content',
    region: 'Persist',
    telemetry: 'contentSync',
    inputs: 'matches (matches)',
    outputs: 'Output (work-items)',
    summary: 'Synchronizes rich HTML content and downloads embedded work item media/images to disk while extracting Figma links.',
    configFormUsed: 'Schema-Driven ConfigSteps (sync-work-item-content)',
    formControlsSummary: [
      'Enable Content + Image Sync boolean checkbox (enabled).',
      'Media Output Path text input (mediaPath, active when enabled is true, default output/media).',
    ],
  },
  {
    id: 'export-excel',
    label: 'Export to Excel',
    region: 'Persist',
    telemetry: 'worksheets',
    inputs: 'data (json, multiple)',
    outputs: 'Output (json)',
    summary: 'Exports connected upstream tables into a formatted multi-sheet .xlsx file with explicit column header renames and Excel type coercion.',
    configFormUsed: 'ExportExcelPanel',
    formControlsSummary: [
      'Workbook filename input (default workflow-export.xlsx).',
      'Use input tables / Reset from input tables button & Download workbook link.',
      'Per-sheet mapping fieldset: Source table selector, Sheet name input (max 31 chars), Remove sheet button.',
      'Column mapping grid: Include checkbox, Source column, Header rename input, Excel type dropdown (text, integer, number, boolean, date, datetime, json, decimal-text), Nullable checkbox.',
    ],
  },
  {
    id: 'map-data-splitter',
    label: 'Map Data Splitter',
    region: 'Transform',
    telemetry: 'worksheets',
    inputs: 'data (json, multiple)',
    outputs: 'Output (json)',
    summary: 'Routes and slices multiple connected JSON or workbook inputs across multiple downstream output edges with per-edge column/row/JSON-path mappings.',
    configFormUsed: 'MapDataSplitterPanel',
    formControlsSummary: [
      'Per-downstream output edge fieldset with Pass through all inputs checkbox and Add mapping button.',
      'Mapping cards: Destination output select, Input node select, Sheet selector (with column checkboxes + Start/End row bounds) or JSON pointer path dropdown, and Remove mapping button.',
    ],
  },
  {
    id: 'derive-search-phrases',
    label: 'Derive Search Phrases',
    region: 'Transform',
    telemetry: 'phraseCount',
    inputs: 'data (json)',
    outputs: 'Output (phrases)',
    summary: 'Extracts candidate search phrases from connected worksheet scenarios, lets users curate chips, highlight scenario text to add phrases, and append custom phrases.',
    configFormUsed: 'SearchPhrasesPanel + Max Phrases ConfigStep',
    formControlsSummary: [
      'Phrase summary banner (Total searched, Derived, Removed, Custom).',
      'Step 1: Connected source freshness & worksheet filter chips.',
      'Step 2: Filter scenarios input, Select all / Clear all, Scenario groups with mouse text-selection capture (Add selected), auto-quoted phrase buttons (Add quoted), and +/x chip toggles.',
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
    outputs: 'Output (json)',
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
    inputs: 'data (json, workbook)',
    outputs: 'Output (json)',
    summary: 'Applies declarative JSON field transformations (renames, type conversions, aggregations), row filter expressions, and output restructuring.',
    configFormUsed: 'Schema-Driven ConfigSteps (transformer)',
    formControlsSummary: [
      'Field Transformations (JSON) textarea (transformations).',
      'Filter Rows expression input (filterExpression, e.g. age > 18 && state === "CA").',
      'Output Structure input (preserve | flatten | nest-by-key).',
    ],
  },
  {
    id: 'mapper',
    label: 'Mapper',
    region: 'Transform',
    telemetry: 'worksheets',
    inputs: 'primary (json, workbook), lookup (json, optional, multiple)',
    outputs: 'Output (json)',
    summary: 'Joins a primary dataset with one or more lookup datasets (inner, left, full, concat) and maps fields to a unified target schema.',
    configFormUsed: 'Schema-Driven ConfigSteps (mapper)',
    formControlsSummary: [
      'Field Mappings (JSON) textarea (mappings).',
      'Join Type input (inner | left | full | concat).',
      'Join Key Fields (JSON) textarea (joinOn).',
    ],
  },
  {
    id: 'expression',
    label: 'Expression',
    region: 'Transform',
    telemetry: 'worksheets',
    inputs: 'data (json, workbook)',
    outputs: 'Output (json)',
    summary: 'Evaluates formula, conditional, string, datetime, or JavaScript expressions per row ($item, $index, $sum, $avg, $count) into a computed output field.',
    configFormUsed: 'Schema-Driven ConfigSteps (expression)',
    formControlsSummary: [
      'Expression Type input (formula | conditional | string | datetime | javascript).',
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
    outputs: 'Output (json)',
    summary: 'Connects to external filesystem, CSV/Excel, SQLite, REST API, or directory-scanner sources using a URI and optional credentials reference.',
    configFormUsed: 'Schema-Driven ConfigSteps (adapter)',
    formControlsSummary: [
      'Adapter Type input (filesystem | csv-excel | sqlite | rest-api | directory-scanner).',
      'Connection URI / Path input (connectionUri).',
      'Credentials reference input (credentialsName).',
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
    configFormUsed: 'Schema-Driven ConfigSteps (schema-validator)',
    formControlsSummary: [
      'JSON Schema (JSON) textarea (schemaDefinition).',
      'Strict Mode boolean checkbox (strictMode).',
      'On Error policy input (skip | fail | split).',
    ],
  },
  {
    id: 'cartesian-expansion',
    label: 'Cartesian Expansion',
    region: 'Transform',
    telemetry: 'worksheets',
    inputs: 'data (workbook, json)',
    outputs: 'Output (json)',
    summary: 'Disaggregates multi-value Test Scenarios (Product, Channel, State, Age, Scenario) into distinct, non-overlapping Azure DevOps Wiki Markdown user stories with Gherkin acceptance criteria.',
    configFormUsed: 'CartesianExpansionPanel',
    formControlsSummary: [
      'Source Worksheet Name selector/input (defaults to "Test Scenarios").',
      '"All" State disaggregation policy dropdown: Generalized Nationwide / Default Tag, All 51 U.S. Jurisdictions (50 States + DC), or Applicable Product-Line Jurisdictions.',
      'Column mappings for Product, Channel, State, Age, and Scenario (also matching Scenerio) + Story ID Prefix (US).',
      'Live Cartesian Expansion summary stats, preview table, and sample Azure DevOps Wiki Markdown story block.',
    ],
  },
  {
    id: 'adhoc-query-view',
    label: 'Adhoc Query View',
    region: 'Display',
    telemetry: 'worksheets',
    inputs: 'data (json, optional)',
    outputs: 'Output (json)',
    summary: 'Creates a custom interactive tab in the Results panel backed by either a Local SQLite query or connected DAG output, with custom headers, grouping, sorting, and filtering.',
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
    summary: 'Renders connected upstream table or match data into a dedicated Results tab using TabDataTableResultGrid with search, 3-level grouping, and pagination.',
    configFormUsed: 'NodeConfigModal Base + TabDataTableResultGrid',
    formControlsSummary: [
      'Inline search filter, 3-level Group By selectors, Rows-per-page selector (100/500/1000/5000), and page navigation.',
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
    description: 'Universal modal wrapper hosting custom node panels, numbered ConfigSteps, WIQL scope tester, Supplemental Schema JSON editor, and progress-bar Save button.',
    fieldsAndControls: [
      { name: 'Close Modal (x)', tourId: 'NodeConfigModal:NodeConfigModal:button:control', purpose: 'Closes the configuration modal without saving.' },
      { name: 'Test WIQL Query Scope', tourId: 'NodeConfigModal:NodeConfigModal:button:testing', purpose: 'Executes POST /api/wiql/count against Azure DevOps and shows matching work item count.' },
      { name: 'Supplemental Schema JSON', tourId: 'NodeConfigModal:NodeConfigModal:textarea:supplemental-schema-json', purpose: 'Defines JSON pointer /fields, /keys, and /relationships validated by validateSupplemental.' },
      { name: 'Cancel / Close', tourId: 'NodeConfigModal:NodeConfigModal:button:cancel', purpose: 'Discards unsaved edits or closes when clean.' },
      { name: 'Save Configuration', tourId: 'NodeConfigModal:NodeConfigModal:button:save-configuration', purpose: 'Persists node config via PUT /api/node-configs/:id and updates undo history.' },
    ],
  },
  {
    id: 'work-item-cache-and-wiql-form',
    title: 'Work Item Cache & WIQL Scope Form',
    componentPath: 'src/web/dag/WorkItemCachePanel.tsx + nodeConfigFields.ts',
    usedByNodes: ['fetch-work-items', 'upsert-work-items'],
    description: 'Displays local SQLite work item cache health, incremental ChangedDate watermarks, WIQL chip builders, and batch paging settings.',
    fieldsAndControls: [
      { name: 'Reset Incremental Watermark', tourId: 'WorkItemCachePanel:WorkItemCachePanel:button:resetting', purpose: 'Clears the stored ChangedDate watermark so the next run fetches the full WIQL scope.' },
      { name: 'Boolean Toggle (Refresh / Incremental)', tourId: 'NodeConfigModal:NodeConfigModal:input:checkbox', purpose: 'Toggles live Azure DevOps refresh and incremental ChangedDate filtering.' },
      { name: 'WIQL Filter Chips', tourId: 'NodeConfigModal:NodeConfigModal:button:button', purpose: 'Appends preset clauses (Project CxU, Changed 180d, Relisoft Support, Chimera) into the WIQL WHERE clause.' },
      { name: 'WIQL / JSON Textarea', tourId: 'NodeConfigModal:NodeConfigModal:textarea:e-setfieldfieldkey-etarg', purpose: 'Edits the WIQL WHERE clause or JSON transformation definitions.' },
      { name: 'Numeric / Text Field', tourId: 'NodeConfigModal:NodeConfigModal:input:number', purpose: 'Configures maxWorkItems, pageOffset, pageSize, contentBatchSize, or project name.' },
    ],
  },
  {
    id: 'convert-workbook-form',
    title: 'Convert Workbook to JSON Form',
    componentPath: 'src/web/dag/ConvertWorkbookPanel.tsx',
    usedByNodes: ['convert-workbook-to-json'],
    description: 'Streams Excel workbooks from /input, selects worksheets, slices columns and row ranges, previews transformed rows, and saves directly to SQLite.',
    fieldsAndControls: [
      { name: 'Select Workbook File', tourId: 'ConvertWorkbookPanel:ConvertWorkbookPanel:select:select-a-file', purpose: 'Chooses an .xlsx/.xlsm/.xls file from the /input directory.' },
      { name: 'Worksheet Checkbox & Tab', tourId: 'ConvertWorkbookPanel:ConvertWorkbookPanel:button:rows', purpose: 'Activates a worksheet and toggles its inclusion in the JSON output.' },
      { name: 'Column Inclusion Checkbox', tourId: 'ConvertWorkbookPanel:ConvertWorkbookPanel:input:checkbox-2', purpose: 'Includes or excludes specific spreadsheet columns for the active sheet.' },
      { name: 'Start Row & End Row', tourId: 'ConvertWorkbookPanel:ConvertWorkbookPanel:input:start-row', purpose: 'Bounds the row range extracted from the active worksheet.' },
      { name: 'Refresh Preview', tourId: 'ConvertWorkbookPanel:ConvertWorkbookPanel:button:refresh-preview', purpose: 'Reloads the live transformed rows preview table.' },
      { name: 'Save to Local DB', tourId: 'ConvertWorkbookPanel:ConvertWorkbookPanel:button:saving', purpose: 'Immediately converts and persists the selected sheets to SQLite without waiting for a full run.' },
    ],
  },
  {
    id: 'map-data-splitter-form',
    title: 'Map Data Splitter & Persist JSON Form',
    componentPath: 'src/web/dag/MetadataPanels.tsx',
    usedByNodes: ['map-data-splitter', 'persist-json', 'convert-figma-to-json'],
    description: 'Routes upstream worksheets or JSON pointer paths to specific downstream edges, or extracts Figma designs with custom node annotations.',
    fieldsAndControls: [
      { name: 'Pass Through All Inputs', tourId: 'MetadataPanels:MapDataSplitterPanel:input:pass-through-all-inputs-', purpose: 'Forwards all upstream inputs to a downstream connection when no explicit mapping is set.' },
      { name: 'Add Mapping', tourId: 'MetadataPanels:MapDataSplitterPanel:button:add-mapping', purpose: 'Creates a new per-edge routing card.' },
      { name: 'Destination & Input Selectors', tourId: 'MetadataPanels:MapDataSplitterPanel:select:select-output', purpose: 'Binds an upstream source node to a downstream target edge.' },
      { name: 'Sheet or JSON Path Selector', tourId: 'MetadataPanels:MapDataSplitterPanel:select:json-path', purpose: 'Slices either a specific worksheet/column/row range or a JSON pointer path.' },
      { name: 'Figma URL & Annotations', tourId: 'MetadataPanels:ConvertFigmaToJsonPanel:textarea:figma-annotations-json', purpose: 'Overrides Figma control semantics by canonical node ID and runs batch extraction.' },
    ],
  },
  {
    id: 'search-phrases-form',
    title: 'Derive Search Phrases Chip Editor Form',
    componentPath: 'src/web/dag/SearchPhrasesPanel.tsx',
    usedByNodes: ['derive-search-phrases'],
    description: 'Interactive chip editor for curating derived worksheet phrases, capturing highlighted scenario text, adding quoted phrases, and appending custom phrases.',
    fieldsAndControls: [
      { name: 'Worksheet Source Chip Filter', tourId: 'SearchPhrasesPanel:SearchPhrasesPanel:button:filter-to', purpose: 'Filters candidate phrases to a single source worksheet.' },
      { name: 'Filter Scenarios or Phrases', tourId: 'SearchPhrasesPanel:SearchPhrasesPanel:input:filter-scenarios-or-phra', purpose: 'Searches across scenario text, cell addresses, and derived phrases.' },
      { name: 'Select All / Clear All', tourId: 'SearchPhrasesPanel:SearchPhrasesPanel:button:select-all', purpose: 'Bulk-includes or excludes all derived phrases.' },
      { name: 'Add Highlighted Scenario Text', tourId: 'SearchPhrasesPanel:SearchPhrasesPanel:button:add-selected', purpose: 'Captures text highlighted with the mouse inside a scenario and adds it as a phrase.' },
      { name: 'Toggle Individual Phrase Chip', tourId: 'SearchPhrasesPanel:SearchPhrasesPanel:button:control', purpose: 'Removes (×) or restores (+) a specific derived phrase.' },
      { name: 'Custom Search Phrase Input', tourId: 'SearchPhrasesPanel:SearchPhrasesPanel:input:custom-search-phrase', purpose: 'Adds user-defined search phrases alongside derived ones.' },
    ],
  },
  {
    id: 'search-stored-work-items-form',
    title: 'Search Stored Work Items & Live Trace Form',
    componentPath: 'src/web/dag/SearchStoredWorkItemsPanel.tsx + SearchTracePanel.tsx',
    usedByNodes: ['search-azure-devops', 'search-figmas'],
    description: 'Runs instant preview searches over the local SQLite work item cache, displays real-time phrase match progress, and filters downstream matches.',
    fieldsAndControls: [
      { name: 'Preview Search Now', tourId: 'SearchStoredWorkItemsPanel:SearchStoredWorkItemsPanel:button:searching', purpose: 'Streams a live search over cached work items without calling Azure DevOps.' },
      { name: 'Stop Preview Search', tourId: 'SearchStoredWorkItemsPanel:SearchStoredWorkItemsPanel:button:stop', purpose: 'Aborts an in-flight preview search.' },
      { name: 'Show Last Run Instead', tourId: 'SearchStoredWorkItemsPanel:SearchStoredWorkItemsPanel:button:show-last-run-instead', purpose: 'Reverts from preview results to the last persisted run matches.' },
      { name: 'Downstream Match Grid Filter', tourId: 'WorkItemMatchesGrid:WorkItemMatchesGrid:input:filter-matches', purpose: 'Filters and checks which specific matched work items flow to downstream nodes.' },
    ],
  },
  {
    id: 'data-node-panels-form',
    title: 'SQLite Query, Adhoc View, ForEachRow & Excel Export Forms',
    componentPath: 'src/web/dag/DataNodePanels.tsx + DatabaseObjectPicker.tsx',
    usedByNodes: ['query-sqlite', 'adhoc-query-view', 'for-each-row', 'export-excel'],
    description: 'Suite of relational data panels for building multi-query SQLite transforms, interactive Results tabs, table row iterators, and typed Excel exports.',
    fieldsAndControls: [
      { name: 'Database Object Picker', tourId: 'DatabaseObjectPicker:DatabaseObjectPicker:button:loading-tables-and-views', purpose: 'Searchable dropdown of all SQLite tables and views in the workflow database.' },
      { name: 'Add Selected Columns Query', tourId: 'DataNodePanels:QuerySqlitePanel:button:add-selected-columns', purpose: 'Generates a SELECT statement from checked table columns.' },
      { name: 'SQL Query & Bound Parameters', tourId: 'DataNodePanels:QuerySqlitePanel:textarea:sql', purpose: 'Edits named read-only SQL queries and JSON parameter arrays.' },
      { name: 'Adhoc View Tab Name & Source', tourId: 'DataNodePanels:AdhocQueryViewPanel:input:tab-name', purpose: 'Configures the custom tab title in the Results dock and switches between SQLite and DAG input.' },
      { name: 'Adhoc Sort & Filter Builders', tourId: 'DataNodePanels:AdhocQueryViewPanel:button:add-filter', purpose: 'Adds up to 10 sort rules and 30 filter conditions to an Adhoc Query View.' },
      { name: 'ForEachRow Input Table', tourId: 'DataNodePanels:ForEachRowPanel:select:select-table', purpose: 'Selects the upstream table whose rows will be iterated.' },
      { name: 'Excel Export Sheet & Column Mapper', tourId: 'DataNodePanels:ExportExcelPanel:input:workbook-filename', purpose: 'Maps upstream tables to Excel sheet names, headers, and explicit Excel cell types.' },
    ],
  },
  {
    id: 'cartesian-expansion-form',
    title: 'Cartesian Expansion Disaggregation & User Story Form',
    componentPath: 'src/web/dag/CartesianExpansionPanel.tsx',
    usedByNodes: ['cartesian-expansion'],
    description: 'Configures Test Scenarios column mappings, multi-state disaggregation ("All" State policy), story ID prefix, and live Azure DevOps Wiki Markdown preview.',
    fieldsAndControls: [
      { name: 'Source Worksheet Name', tourId: 'CartesianExpansionPanel:CartesianExpansionPanel:select:sheet-name', purpose: 'Selects the worksheet (e.g., Test Scenarios) from the connected Convert Workbook to JSON output.' },
      { name: '"All" State Disaggregation Policy', tourId: 'CartesianExpansionPanel:CartesianExpansionPanel:select:all-state-mode', purpose: 'Controls whether "All" creates a generalized Nationwide/Default tag or expands into all applicable U.S. jurisdictions.' },
      { name: 'Story ID Prefix', tourId: 'CartesianExpansionPanel:CartesianExpansionPanel:input:story-id-prefix', purpose: 'Sets the user story heading prefix (default US for US-001, US-002, ...).' },
      { name: 'Column Mapping Inputs', tourId: 'CartesianExpansionPanel:CartesianExpansionPanel:input:product-column', purpose: 'Maps Product, Channel, State, Age, and Scenario columns from tabular records.' },
    ],
  },
  {
    id: 'auxiliary-data-modals',
    title: 'SQLite Inspector, Edge Lineage Viewer, History Browser & Table Rename Dialog',
    componentPath: 'NodeDatabaseInspector.tsx, MetadataPanels.tsx, HistoryBrowser.tsx, TableRenameDialog.tsx',
    usedByNodes: ['All Canvas Nodes, Edges, and Tables'],
    description: 'Standalone inspection and refactoring modals accessible directly from the DAG canvas and node cards.',
    fieldsAndControls: [
      { name: 'Node SQLite Inspector Query', tourId: 'NodeDatabaseInspector:NodeDatabaseInspector:button:querying', purpose: 'Inspects table DDL, foreign keys, and runs read-only SQL previews for any node.' },
      { name: 'Edge Connection Data Viewer', tourId: 'MetadataPanels:EdgeDataViewer:button:disconnect', purpose: 'Inspects live/persisted schema & data flowing across a connector edge or disconnects it.' },
      { name: 'Edit History Restore', tourId: 'HistoryBrowser:HistoryBrowser:button:restore-to', purpose: 'Restores the entire DAG graph and node configurations to any historical checkpoint.' },
      { name: 'Cascading Table Rename', tourId: 'TableRenameDialog:TableRenameDialog:button:renaming', purpose: 'Renames a table and streams updates across all linked nodes, configs, and SQLite tables.' },
    ],
  },
];

/**
 * 4 Interactive "Continue"-Driven Guided Lessons that execute real UI tasks step-by-step
 */
export const INTERACTIVE_GUIDE_WORKFLOWS: TourWorkflow[] = [
  {
    id: 'interactive-lesson-6-cartesian-expansion-user-stories',
    name: 'Automated Guide: Cartesian Expansion (Test Scenarios → User Stories → Tab Data Table Result → Wiki Markdown)',
    description: 'Fully automated end-to-end workflow: creates a clean workspace, converts the "Test Scenarios" sheet (Product, Channel, State, Age, Scenario) to JSON, disaggregates multi-state rows via Cartesian Expansion into unique User Stories, routes to Tab Data Table Result, selects rows, and generates strict Azure DevOps Wiki Markdown (.md).',
    duration: '~2 minutes',
    difficulty: 'beginner',
    createdAt: '2026-11-18T00:00:00.000Z',
    updatedAt: '2026-11-18T00:00:00.000Z',
    tags: ['cartesian-expansion', 'user-stories', 'test-scenarios', 'tab-data-table-result', 'azure-devops-wiki', 'automated'],
    steps: [
      {
        id: 'ce-step-1-prepare-workflow',
        targetId: 'WorkflowToolbar:WorkflowToolbar:button:new-workflow',
        title: 'Step 1: Prepare Isolated "Cartesian User Stories" Workspace',
        helpMarkdown: 'Click **New Workflow (+)** (or click **Continue ▶** / **Auto-Run Full Demo ▶**) to create or reset an isolated **Cartesian User Stories** DAG workspace so our pipeline runs cleanly.',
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
        helpMarkdown: 'Click **Configure** on the **Convert Workbook to JSON** node card to pick the source Excel workbook and **Test Scenarios** sheet.',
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
        targetId: 'ConvertWorkbookPanel:ConvertWorkbookPanel:select:select-a-file',
        title: 'Step 4: Select Workbook & Isolate the "Test Scenarios" Sheet',
        helpMarkdown: `Choose **State Requirements for Ficus eApp.xlsx** and isolate the **Test Scenarios** worksheet containing the 5 columns:
• **Product** (e.g., \`TAWL 2.0\`)
• **Channel** (e.g., \`Agent Voice Signature\`)
• **State** (single states, comma-separated lists like \`CT, NY\`, or \`All\`)
• **Age** (e.g., \`18-85\`, \`18-70\`)
• **Scenario** (core business rule / validation message).`,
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
        helpMarkdown: `Click **Save** to persist the **Test Scenarios** workbook selection.`,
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
        id: 'ce-step-6-add-cartesian-expansion',
        targetId: 'DagCanvas:NodeToolbox:button:add',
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
        helpMarkdown: 'Connect **Output** on **Convert Workbook to JSON** to the **data** input port on **Cartesian Expansion**.',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'connect-nodes',
          sourceNodeTypeId: 'Convert Workbook to JSON',
          nodeTypeId: 'Cartesian Expansion',
        },
      },
      {
        id: 'ce-step-8-open-cartesian-config',
        targetId: 'DagNode:DagNode:button:configure-node',
        title: 'Step 8: Inspect "Cartesian Expansion" Disaggregation Preview',
        helpMarkdown: `Click **Configure** on **Cartesian Expansion** to verify the **Test Scenarios** column mappings (\`Product\`, \`Channel\`, \`State\`, \`Age\`, \`Scenario\`), **"All" State** disaggregation policy, and live preview of unique \`US-001\`... user stories.`,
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
        helpMarkdown: 'Click **Save** (or **Close** when already matching defaults) to confirm the Cartesian disaggregation settings.',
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
        helpMarkdown: 'Drag **Tab Data Table Result** from the **Display** section of the Node Toolbox onto the **Workflow DAG** canvas to render the disaggregated user stories and allow row selections for Wiki generation.',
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
        helpMarkdown: 'Connect **Output** on **Cartesian Expansion** to the **data** input port on **Tab Data Table Result**.',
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
        title: 'Step 12: Run Workflow (▶) to Disaggregate & Persist User Stories',
        helpMarkdown: `Click **Run Workflow (▶)** to execute:
\`Convert Workbook to JSON\` → \`Cartesian Expansion\` → \`Tab Data Table Result\`.

Every unique combination of **Product + Channel + State + Age Range + Scenario** is persisted to \`cartesian_user_stories\` and streamed to the Results dock!`,
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'ce-step-13-open-results-sink',
        targetId: 'DagCanvas:DagCanvas:button:open-results',
        title: 'Step 13: Open "Tab Data Table Result" in the Results Panel',
        helpMarkdown: 'Click the **RESULTS / Tab Data Table Result** sink card on the canvas to focus the disaggregated User Stories table in the Results dock.',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'ce-step-14-select-all-user-stories',
        targetId: 'AdhocResultsTable:AdhocResultsTable:input:select-all',
        title: 'Step 14: Select Expanded User Story Rows for Wiki Generation',
        helpMarkdown: `Check **Select all** in the **Tab Data Table Result** toolbar (or filter by \`state\`, \`age_range\`, \`product\`, or \`channel\` chips first) to send all selected unique combinations to the **Wiki Designer** drawer.`,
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
        helpMarkdown: `Click **Design Wiki Page** in the **Wiki Designer** panel to generate \`cartesian-user-stories-wiki.md\` in strict Azure DevOps Wiki Markdown format with YAML metadata frontmatter, \`[[_TOC_]]\`, and a complete, independent \`## US-[ID]: [Product] - [Channel] - [State] ([Age Range])\` + Gherkin Acceptance Criteria block for every single selected row!`,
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
    description: 'End-to-end automated lesson: drags Adhoc Query View from the Display Toolbox onto the DAG Canvas, opens Configure Results, selects columns, builds the SQL query, previews, and saves.',
    duration: '~2 minutes',
    difficulty: 'beginner',
    createdAt: '2026-10-31T00:00:00.000Z',
    updatedAt: '2026-10-31T00:00:00.000Z',
    tags: ['adhoc-query', 'drag-and-drop', 'configure-modal', 'results'],
    steps: [
      {
        id: 'adhoc-step-1-drag-from-toolbox',
        targetId: 'DagCanvas:NodeToolbox:button:add',
        dropTargetSelector: '.dag-canvas',
        title: 'Step 1: Drag "Adhoc Query View" from Toolbox to Canvas',
        helpMarkdown: 'Drag **Adhoc Query View** from the **Display** section of the Node Toolbox onto the **Workflow DAG** canvas (or simply click **Continue ▶** and watch the tutorial drag and place it for you).',
        advanceTrigger: 'click',
        completionCheck: {
          type: 'node-on-canvas',
          expectedValue: 'Adhoc Query View',
        },
        autoExecute: {
          strategy: 'drag-and-drop',
          nodeTypeId: 'Adhoc Query View',
        },
      },
      {
        id: 'adhoc-step-2-inspect-canvas-node',
        targetId: 'DagNode:DagNode:button:configure-node',
        title: 'Step 2: Open "Configure Results" on the Adhoc Query View Card',
        helpMarkdown: `Notice that **Adhoc Query View** is now placed on the DAG canvas and automatically connected by a cyan dashed route to its **RESULTS / Adhoc Query View** sink!

Click **Configure Results** on the node card (or click **Continue ▶** to open the modal automatically).`,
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
        helpMarkdown: `Inside the **Adhoc Query View** modal, the **Database object** defaults to \`main_workflow.work_items (table)\`.

Check one or more column checkboxes (such as \`id\`, \`title\`, or \`state\`), or click **Continue ▶** to check the column automatically.`,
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
        helpMarkdown: `Now click **+ Add selected columns** (or **+ SQL query**) to generate a named read-only SQLite \`SELECT\` query for your Results view.

Click **Continue ▶** to inject the query into the form automatically.`,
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
        helpMarkdown: 'Now that your SQLite query is added, click **Preview** next to Maximum rows per table (or click **Continue ▶**) to execute the query and populate the **Source table**, **Table headers**, **Group by**, **Sort**, and **Filters** controls below!',
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'adhoc-step-6-save-modal',
        targetId: 'NodeConfigModal:NodeConfigModal:button:save-configuration',
        title: 'Step 6: Save Configuration & Publish Results Tab',
        helpMarkdown: 'Click **Save** in the bottom-right footer of the modal (or click **Continue ▶**) to persist your Adhoc Query View configuration to SQLite and return to the canvas.',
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
        title: 'Step 7: Click the Results Sink to Inspect the 1,000 Rows',
        helpMarkdown: `Your **Adhoc Query View** is now live and shows **1,000** rows in the **Results** panel!

Click the **RESULTS / Adhoc Query View** sink card on the canvas (or click **Continue ▶**) to switch directly to your new **Adhoc Query View** results tab and inspect the data.`,
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
    ],
  },
  {
    id: 'interactive-lesson-2-startup-layout',
    name: 'Lesson 2: Core Screen Layout & Startup Workbench Controls',
    description: 'Hands-on walkthrough of the startup screen: Header & AuthBar, Left Workflows & Table Options, Execution Controls, Center DAG Canvas & Results Dock, and Right Designer Drawers.',
    duration: '~3 minutes',
    difficulty: 'beginner',
    createdAt: '2026-10-31T00:00:00.000Z',
    updatedAt: '2026-10-31T00:00:00.000Z',
    tags: ['startup', 'layout', 'onboarding'],
    steps: [
      {
        id: 'layout-1-workflows-catalog',
        targetId: 'WorkflowToolbar:WorkflowToolbar:button:refresh-workflows',
        title: 'Step 1: Left Sidebar — Saved Workflows Toolbar',
        helpMarkdown: `Welcome to **The Matrix**!
The **Workflows** region in the left sidebar manages isolated workflow workspaces (` + '`Main workflow`, `figma flow`' + `):
• **Refresh Workflows**: Reloads the catalog from \`/api/workflows\`.
• **New Workflow (+)**: Creates a fresh workflow with its own isolated SQLite database.
• **Import / Export**: Load or download portable \`.json\` workflow definitions.

Click **Refresh workflows** or click **Continue ▶**.`,
        advanceTrigger: 'click',
        autoExecute: { strategy: 'dom-synthetic' },
      },
      {
        id: 'layout-2-table-filters-toggle',
        targetId: 'App:App:button:table-filters',
        title: 'Step 2: Left Sidebar — Table Options Toggle',
        helpMarkdown: `Click the **Table filters** icon in the Workflows header (or click **Continue ▶**) to toggle the **Table Options** panel (\`#table-options-panel\`) where multi-level grouping and column filters appear for the active Results grid.`,
        advanceTrigger: 'click',
        autoExecute: { strategy: 'dom-synthetic' },
      },
      {
        id: 'layout-3-dag-settings',
        targetId: 'DagCanvas:DagCanvas:button:dag-settings',
        title: 'Step 3: Execution Bar — Toggle DAG Flow Options',
        helpMarkdown: 'In the **Workflow Execution Controls** bar below Saved Workflows, click **DAG settings** (or click **Continue ▶**) to reveal the **Workbook path** override, canvas **Grid** checkbox, and **Connections** toggle.',
        advanceTrigger: 'click',
        autoExecute: { strategy: 'dom-synthetic' },
      },
      {
        id: 'layout-4-results-dock',
        targetId: 'App:App:button:figmas-extracted-from-wo',
        title: 'Step 4: Center Lower — Switch Results Dock Tabs',
        helpMarkdown: 'Below the DAG canvas is the **Results** panel. Click **Figmas Extracted from Work Item Description** (or click **Continue ▶**) to switch between **Work Item Matches**, **Figma Links**, and dynamic **Adhoc Query View** tabs.',
        advanceTrigger: 'click',
        autoExecute: { strategy: 'dom-synthetic' },
      },
      {
        id: 'layout-5-right-toolbox-search',
        targetId: 'DagCanvas:NodeToolbox:input:search-nodes',
        title: 'Step 5: Right Sidebar — Search the 23-Node Toolbox',
        helpMarkdown: 'In the right **Workflow Designer** sidebar, type a keyword into **Search nodes** (or click **Continue ▶** to filter the 5 Toolbox regions automatically).',
        advanceTrigger: 'input',
        autoExecute: { strategy: 'dom-synthetic', payloadValue: 'Query' },
      },
      {
        id: 'layout-6-clear-toolbox-search',
        targetId: 'DagCanvas:NodeToolbox:input:search-nodes',
        title: 'Step 6: Reset Toolbox Search to View All 5 Regions',
        helpMarkdown: 'Click **Continue ▶** to clear the search filter and restore all 5 regions (**Fetch**, **Search**, **Persist**, **Transform**, **Display**).',
        advanceTrigger: 'input',
        autoExecute: { strategy: 'dom-synthetic', payloadValue: '' },
      },
    ],
  },
  {
    id: 'interactive-lesson-3-configure-modal-forms',
    name: 'Lesson 3: Configure Modal Forms & Supplemental Schema',
    description: 'Walkthrough of NodeConfigModal, custom node panels, Supplemental Schema JSON pointer definitions, and dirty-state tracking across all 23 DAG node types.',
    duration: '~3 minutes',
    difficulty: 'intermediate',
    createdAt: '2026-10-31T00:00:00.000Z',
    updatedAt: '2026-10-31T00:00:00.000Z',
    tags: ['configure-modal', 'forms', 'all-dag-types'],
    steps: [
      {
        id: 'cfg-1-open-modal',
        targetId: 'DagNode:DagNode:button:configure-node',
        title: 'Step 1: Open the Node Configuration Modal',
        helpMarkdown: `Click **Configure** (or **Configure Results**) on a DAG node card to launch \`NodeConfigModal\`, or click **Continue ▶** to open it automatically.`,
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
        helpMarkdown: `Every node type mounts its dedicated form panel inside \`NodeConfigModal\`.
Edit the **Tab name** field (or click **Continue ▶** to type \`Active Work Items View\` automatically).`,
        advanceTrigger: 'input',
        autoExecute: { strategy: 'dom-synthetic', payloadValue: 'Active Work Items View' },
      },
      {
        id: 'cfg-3-supplemental-schema',
        targetId: 'NodeConfigModal:NodeConfigModal:textarea:supplemental-schema-json',
        title: 'Step 3: Expand & Edit Supplemental Schema and Relationships',
        helpMarkdown: `At the bottom of **every** node's Configure modal is the **Supplemental schema and relationships** JSON editor:
• Use JSON pointer paths (such as \`/orders/*/customerId\`) to declare explicit field types, business \`keys\`, and foreign-key \`relationships\`.
• Click **Continue ▶** to automatically expand the section and validate the schema JSON.`,
        advanceTrigger: 'input',
        autoExecute: { strategy: 'dom-synthetic', payloadValue: '{}' },
      },
      {
        id: 'cfg-4-close-modal',
        targetId: 'NodeConfigModal:NodeConfigModal:button:cancel',
        title: 'Step 4: Close or Save the Configuration Modal',
        helpMarkdown: `The footer tracks canonical JSON diffs against the saved baseline (\`No changes\` vs. \`Unsaved changes\`).
Click **Close / Cancel** (or click **Continue ▶**) to close the modal.`,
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
    description: 'Walkthrough of the per-node SQLite Database Inspector modal, executing live read-only SQL previews, and restoring checkpoints in the Edit History Browser.',
    duration: '~3 minutes',
    difficulty: 'intermediate',
    createdAt: '2026-10-31T00:00:00.000Z',
    updatedAt: '2026-10-31T00:00:00.000Z',
    tags: ['sqlite', 'history', 'inspector'],
    steps: [
      {
        id: 'data-1-open-sqlite',
        targetId: 'DagNode:DagNode:button:open-sqlite-source-for',
        title: 'Step 1: Open the Per-Node SQLite Database Inspector',
        helpMarkdown: `Every DAG node card has a **Database** icon in its top-right header.
Click the **Database** icon (or click **Continue ▶**) to open \`NodeDatabaseInspector\` scoped to that node's underlying SQLite tables.`,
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
        helpMarkdown: `Inside the **SQLite Inspector**, you can inspect column types, primary keys, \`CREATE TABLE\` DDL, and foreign keys.
Click **Query SQLite** (or click **Continue ▶**) to execute the read-only SQL query and preview rows right in the modal.`,
        advanceTrigger: 'click',
        autoExecute: { strategy: 'dom-synthetic' },
      },
      {
        id: 'data-3-close-sqlite',
        targetId: 'NodeDatabaseInspector:NodeDatabaseInspector:button:close-database-inspector',
        title: 'Step 3: Close the SQLite Database Inspector',
        helpMarkdown: 'Click **Close (×)** (or click **Continue ▶**) to exit the SQLite Inspector.',
        advanceTrigger: 'click',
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
        helpMarkdown: 'Click the **View edit history** clock icon in the execution bar (or click **Continue ▶**) to inspect all timestamped graph and configuration checkpoints.',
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
        helpMarkdown: 'Inside **Edit History**, you can click **Restore** on any prior entry to roll back the entire DAG. Click **Close (×)** (or click **Continue ▶**) to finish the lesson!',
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
    name: 'Lesson 5: Qualiframe CSV Hierarchy → Dynamic PK/FK SQLite Tables → 1:N Test Scenario Matrix',
    description: 'End-to-end guided workflow for C:\\DevCode\\FicusEapp-UIAutomation\\FicusEapp: extracts folder & CSV hierarchy into JSON, persists dynamic typed CSV tables with PK/FK relationships, correlates Excel "Test Scenarios" 1-to-many across CSV rows, displays results in Tab Data Table Result / Adhoc Query View, and generates a Markdown Traceability Matrix in Wiki Designer.',
    duration: '~4 minutes',
    difficulty: 'intermediate',
    createdAt: '2026-11-02T00:00:00.000Z',
    updatedAt: '2026-11-02T00:00:00.000Z',
    tags: ['qualiframe', 'persist-json', 'pk-fk', 'test-scenarios', 'wiki-matrix', 'tab-data-table-result'],
    steps: [
      {
        id: 'qf-step-1-add-qualiframe-node',
        targetId: 'DagCanvas:NodeToolbox:button:add',
        dropTargetSelector: '.dag-canvas',
        title: 'Step 1: Ensure "Qualiframe Data to JSON" Is on the Canvas',
        helpMarkdown: 'Drag **Qualiframe Data to JSON** from the **Fetch** section of the Node Toolbox onto the **Workflow DAG** canvas (if it is already on your **Test Scenario map** canvas, this step marks complete automatically).',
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
        helpMarkdown: 'Click **Configure** on the **Qualiframe Data to JSON** node card (or click **Continue ▶**) to configure the FicusEapp root folder path.',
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
        title: 'Step 3: Set Root Folder Path to C:\\DevCode\\FicusEapp-UIAutomation\\FicusEapp',
        helpMarkdown: `Set **Root Folder Path** to:
\`C:\\DevCode\\FicusEapp-UIAutomation\\FicusEapp\`

The scanner recursively traverses \`TestData\`, \`TestPlan\\<Segment>\`, and \`TestLab\`, uses the **first row of each CSV as column names**, and automatically infers SQLite data types (\`INTEGER\`, \`REAL\`, \`BOOLEAN\`, \`DATETIME\`, \`JSON\`, \`TEXT\`).`,
        advanceTrigger: 'input',
        completionCheck: {
          type: 'input-has-value',
          expectedValue: 'FicusEapp',
        },
        autoExecute: {
          strategy: 'dom-synthetic',
          nodeTypeId: 'Qualiframe Data to JSON',
          payloadValue: 'C:\\DevCode\\FicusEapp-UIAutomation\\FicusEapp',
        },
      },
      {
        id: 'qf-step-4-save-qualiframe-config',
        targetId: 'NodeConfigModal:NodeConfigModal:button:save-configuration',
        title: 'Step 4: Save "Qualiframe Data to JSON" Configuration',
        helpMarkdown: 'Click **Save** (or **Close** if already saved) to persist the root folder path.',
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
        helpMarkdown: `Drag **Persist JSON** from the **Persist** section of the Node Toolbox onto the **Workflow DAG** canvas.

When **Persist JSON** runs on a Qualiframe hierarchy, it automatically creates:
1. \`qualiframe_folders\` (self-referencing \`parent_folder_id\` → \`folder_id\` PK/FK hierarchy)
2. \`qualiframe_csv_files\` (\`folder_id\` FK → \`qualiframe_folders\`)
3. Dynamic per-CSV child tables (\`qf_testdata_startapp\`, \`qf_testplan_launch_app_create_app\`, etc.) with inferred column types and FKs to \`file_id\` & \`folder_id\`
4. \`excel_test_scenarios\` & \`scenario_csv_correlations\` (1-to-Many mapping from Excel **"Test Scenarios"** to CSV rows across tables).`,
        advanceTrigger: 'click',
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
        helpMarkdown: 'Click the **Output** port on **Qualiframe Data to JSON**, then click the **data** input port on **Persist JSON** (or click **Continue ▶** to connect them automatically).',
        advanceTrigger: 'click',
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
        title: 'Step 8: Connect "Persist JSON" → "Tab Data Table Result"',
        helpMarkdown: 'Click the **Output** port on **Persist JSON**, then click the **data** input port on **Tab Data Table Result** (or click **Continue ▶** to connect them automatically).',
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
        title: 'Step 9: Run the Workflow (▶) to Extract, Persist & Correlate',
        helpMarkdown: `Click the **Run Workflow (▶)** button in the execution bar (or click **Continue ▶**) to execute:
\`Qualiframe Data to JSON\` → \`Persist JSON\` → \`Tab Data Table Result\`.

The tutorial waits for all 3 nodes to turn **green** and populate the **Results** table!`,
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'qf-step-10-inspect-sqlite-pk-fk',
        targetId: 'DagNode:DagNode:button:open-sqlite-source-for',
        title: 'Step 10: Inspect the Dynamic PK/FK Tables in SQLite Inspector',
        helpMarkdown: `Click the **Database** icon on **Persist JSON** (or click **Continue ▶**) to open \`NodeDatabaseInspector\`.

Here you can inspect the generated DDL, inferred column types, and \`FOREIGN KEY\` constraints for:
• \`qualiframe_folders\` & \`qualiframe_csv_files\`
• \`qualiframe_csv_rows\` & \`scenario_csv_correlations\`
• Every dynamic \`qf_*\` CSV table nested under the folder structure!`,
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
        title: 'Step 11: Close the SQLite Inspector',
        helpMarkdown: 'Click **Close (×)** (or click **Continue ▶**) to close the SQLite Inspector.',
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
        title: 'Step 12: Open "Persist JSON" to View/Edit 1-to-Many Scenario ↔ CSV Mappings',
        helpMarkdown: `Click **Configure** on **Persist JSON** (or click **Continue ▶**) to open the **Persisted Dynamic CSV Tables** viewer and the interactive **1-to-Many Excel "Test Scenarios" ↔ Qualiframe CSV Row Mapper**.

Inside this modal you can select any Excel Test Scenario and physically map additional CSV rows across any CSV table!`,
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
        helpMarkdown: 'Click **Close** (or click **Continue ▶**) to return to the canvas and inspect the **Results** panel.',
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
        helpMarkdown: `In the **Results** panel at the bottom of the screen:
• Use the **Table:** dropdown to switch between \`scenario_csv_correlations\` (1-to-Many Test Scenario → CSV rows), \`qualiframe_csv_rows\`, \`qualiframe_folders\`, \`qualiframe_csv_files\`, or any individual \`qf_*\` CSV table!
• Check **Select all** (or click **Continue ▶**) to send the correlated rows to the **Wiki Designer**.`,
        advanceTrigger: 'change',
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
      {
        id: 'qf-step-15-design-wiki-matrix',
        targetId: 'App:WikiDesignerContent:button:design-wiki-page',
        title: 'Step 15: Generate the 1-to-Many Markdown Matrix Table in Wiki Designer',
        helpMarkdown: `In the right-hand **Wiki Designer** panel, click **Design Wiki Page** (or click **Continue ▶**).

This generates a complete **Markdown Traceability Matrix** showing each Excel Test Scenario mapped **one-to-many (1:N)** to all correlated CSV rows across the persisted CSV tables, ready to **Copy** or **Download**!`,
        advanceTrigger: 'click',
        autoExecute: {
          strategy: 'dom-synthetic',
        },
      },
    ],
  },
];
