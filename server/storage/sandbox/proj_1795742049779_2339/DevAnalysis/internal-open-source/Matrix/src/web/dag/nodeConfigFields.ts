export type ConfigFieldType = 'text' | 'number' | 'boolean' | 'textarea' | 'wiql-chips' | 'sheet-multiselect';

export interface ConfigField {
  key: string;
  label: string;
  type: ConfigFieldType;
  placeholder?: string;
  defaultValue?: string | number | boolean;
  help?: string;
  chips?: Array<{ label: string; value: string }>;
  /** Guided configuration step this field belongs to; fields render grouped and numbered in declaration order. */
  step?: string;
  /** Field only applies when another field has this value; otherwise it is dimmed with an explanation. */
  activeWhen?: { key: string; equals: unknown; reason: string };
}

const WHEN_FETCHING = { key: 'enabled', equals: true, reason: 'Not used while the Azure DevOps refresh is off - downstream nodes use the cached work items.' };

// UI-only per-node config form schemas. The DAG shape itself (id/label/dependencies) is
// fetched from /api/workflow/definition so the canvas always mirrors the CLI's real workflow.ts graph.
// Keep this default in sync with DEFAULT_WIQL_TEMPLATE in src/azure-devops-service.ts.
export const DEFAULT_WIQL_TEMPLATE =
  "SELECT [System.Id] FROM WorkItems WHERE @@PROJECT_FILTER@@@@TITLE_FILTER@@[System.ChangedDate] > @today - 300 AND ([System.AreaPath] = 'CXU\\Product\\Product - Relisoft Eapp Support' OR [System.AreaPath] = 'CXU\\Product\\Product - Chimera') ORDER BY [System.ChangedDate] DESC";
export const DEFAULT_FETCH_WORK_ITEMS_WHERE_CLAUSE = `[System.TeamProject] = 'CXU'
    AND (
        [System.ChangedDate] > @today - 180
        AND [System.AreaPath] = 'CXU\\Product\\Product - Relisoft Eapp Support'
        OR [System.AreaPath] = 'CXU\\Product\\Product - Chimera'
    )`;

export const CONFIG_FIELDS: Record<string, ConfigField[]> = {
  'fetch-work-items': [
    { key: 'enabled', step: 'Choose the data source', label: 'Refresh the work item cache from Azure DevOps', type: 'boolean', defaultValue: false, help: 'Off: skip the Azure DevOps call and let Persist Stored Work Items and the searches use the cached work items. On: fetch the scoped work item ids on the next run.' },
    { key: 'incrementalUpdates', step: 'Choose the data source', activeWhen: WHEN_FETCHING, label: 'Only fetch items changed since the last successful upsert', type: 'boolean', defaultValue: true, help: 'Stores a ChangedDate watermark for this exact WIQL scope and fetches only newer work items on later runs.' },
    {
      key: 'wiqlWhereClause',
      step: 'Define the query scope',
      activeWhen: WHEN_FETCHING,
      label: 'WIQL Where Clause',
      type: 'wiql-chips',
      defaultValue: DEFAULT_FETCH_WORK_ITEMS_WHERE_CLAUSE,
      help: 'Edit the cache-refresh scope. The workflow wraps this in SELECT [System.Id] FROM WorkItems WHERE ... ORDER BY [System.ChangedDate] DESC.',
      chips: [
        { label: 'Project CXU', value: "[System.TeamProject] = 'CXU'" },
        { label: 'Changed 180d', value: '[System.ChangedDate] > @today - 180' },
        { label: 'Relisoft Support', value: "[System.AreaPath] = 'CXU\\Product\\Product - Relisoft Eapp Support'" },
        { label: 'Chimera', value: "[System.AreaPath] = 'CXU\\Product\\Product - Chimera'" },
      ],
    },
    { key: 'project', step: 'Define the query scope', activeWhen: WHEN_FETCHING, label: 'ADO Project for Comments', type: 'text', placeholder: 'CXU', help: 'Used when fetching work item comments. The WIQL TeamProject clause still controls the query scope.' },
    { key: 'maxWorkItems', step: 'Limit and page the run', activeWhen: WHEN_FETCHING, label: 'Max Work Items to Query', type: 'number', placeholder: '0 = all matching ids', help: 'Caps the WIQL id result set before paging. Use 0 or blank to allow the full scope.' },
    { key: 'pageOffset', step: 'Limit and page the run', activeWhen: WHEN_FETCHING, label: 'ID Offset', type: 'number', placeholder: '0', help: 'Skip this many matching ids before handing them to Persist Stored Work Items.' },
    { key: 'pageSize', step: 'Limit and page the run', activeWhen: WHEN_FETCHING, label: 'IDs to Upsert This Run', type: 'number', placeholder: '0 = all remaining', help: 'Use this to process a large scope in slices. Use 0 or blank to upsert every id after the offset.' },
  ],
  'upsert-work-items': [
    { key: 'contentBatchSize', step: 'Tune content download', label: 'Content Fetch Batch Size', type: 'number', placeholder: '200', help: 'Number of work item ids requested per ADO content call. Upsert stores all returned fields as metadata and builds searchable text from fields, comments, attachments, and links.' },
  ],
  'persist-json': [],
  'derive-search-phrases': [
    { key: 'maxPhrases', step: 'Limit the output', label: 'Max Search Phrases', type: 'number', placeholder: '0 = all derived phrases', defaultValue: 0, help: 'Use 0 to retain every phrase derived from the connected data.' },
  ],
  'search-azure-devops': [],
  'search-figmas': [],
  'sync-work-item-content': [
    { key: 'enabled', step: 'Enable sync', label: 'Enable Content + Image Sync', type: 'boolean' },
    { key: 'mediaPath', step: 'Enable sync', activeWhen: { key: 'enabled', equals: true, reason: 'Enable content sync to download images.' }, label: 'Media Output Path', type: 'text', placeholder: 'output/media' },
  ],
  // Extended node types: Transformer, Mapper, Expression, Adapter, Schema Validator, Test Metadata Extractor
  'transformer': [
    { key: 'transformations', step: 'Define Transformations', label: 'Field Transformations (JSON)', type: 'textarea', placeholder: '[{"sourceField": "age", "targetField": "age_group", "operation": "aggregate"}]', help: 'Array of field renames, type conversions, or aggregations' },
    { key: 'filterExpression', step: 'Define Transformations', label: 'Filter Rows (optional)', type: 'text', placeholder: 'age > 18 && state === "CA"', help: 'Expression to filter rows' },
    { key: 'outputStructure', step: 'Define Transformations', label: 'Output Structure', type: 'text', defaultValue: 'preserve', help: 'preserve | flatten | nest-by-key' },
  ],
  'mapper': [
    { key: 'mappings', step: 'Configure Mappings', label: 'Field Mappings (JSON)', type: 'textarea', placeholder: '[{"target": "fullName", "source": "primary", "path": "/firstName"}]', help: 'Mapping configuration: input source → output field' },
    { key: 'joinType', step: 'Configure Mappings', label: 'Join Type (for multiple inputs)', type: 'text', defaultValue: 'left', help: 'inner | left | full | concat' },
    { key: 'joinOn', step: 'Configure Mappings', label: 'Join Key Fields (JSON)', type: 'textarea', placeholder: '[{"left": "id", "right": "record_id"}]', help: 'Keys to join on' },
  ],
  'expression': [
    { key: 'expressionType', step: 'Define Expression', label: 'Expression Type', type: 'text', defaultValue: 'formula', help: 'formula | conditional | string | datetime | javascript' },
    { key: 'expression', step: 'Define Expression', label: 'Expression', type: 'textarea', placeholder: '$item.price * 1.1', help: 'Formula or expression (context: $item, $index, $sum, $avg, $count)' },
    { key: 'outputField', step: 'Define Expression', label: 'Output Field Name', type: 'text', placeholder: 'result', help: 'Field name for the result' },
  ],
  'adapter': [
    { key: 'adapterType', step: 'Configure Connection', label: 'Adapter Type', type: 'text', defaultValue: 'filesystem', help: 'filesystem | csv-excel | sqlite | rest-api | directory-scanner' },
    { key: 'connectionUri', step: 'Configure Connection', label: 'Connection URI / Path', type: 'text', placeholder: 'C:\\path\\to\\data', help: 'File path, URL, or connection string' },
    { key: 'credentialsName', step: 'Configure Connection', label: 'Credentials (optional)', type: 'text', help: 'Reference to stored credentials' },
  ],
  'schema-validator': [
    { key: 'schemaDefinition', step: 'Define Schema', label: 'JSON Schema (JSON)', type: 'textarea', placeholder: '{"type":"object","properties":{"name":{"type":"string"}}}', help: 'JSON Schema for validation' },
    { key: 'strictMode', step: 'Define Schema', label: 'Strict Mode', type: 'boolean', defaultValue: false, help: 'Reject records with extra fields not in schema' },
    { key: 'onValidationError', step: 'Define Schema', label: 'On Error', type: 'text', defaultValue: 'skip', help: 'skip | fail | split' },
  ],
  'extract-test-metadata': [
    { key: 'testProjectPath', step: 'Project Location', label: 'Test Project Root Directory', type: 'text', placeholder: 'C:\\DevCode\\FicusEapp-UIAutomation', help: 'Full path to the FicusEapp-UIAutomation or test project' },
    { key: 'testPlanDirectory', step: 'Project Location', label: 'Test Plan CSV Directory', type: 'text', placeholder: 'C:\\DevCode\\FicusEapp-UIAutomation\\TestPlan', help: 'Path containing test scenario CSV files' },
    { key: 'scanForChanges', step: 'Change Detection', label: 'Enable Change Detection', type: 'boolean', defaultValue: true, help: 'Track file hashes and detect modifications' },
    { key: 'extractStepDetails', step: 'Extraction Options', label: 'Extract Individual Test Steps', type: 'boolean', defaultValue: true, help: 'Parse test files to extract actions, selectors, assertions' },
    { key: 'correlateSpreadsheetData', step: 'Extraction Options', label: 'Correlate with Spreadsheet Data', type: 'boolean', defaultValue: true, help: 'Match test scenarios to CSV row data (age, state, product)' },
    { key: 'fileTypes', step: 'File Discovery', label: 'File Types to Scan', type: 'text', defaultValue: 'feature,step-definition,page-object,test-data-csv', help: 'Comma-separated: feature,step-definition,page-object,test-data-csv,config' },
  ],
  'qualiframe-scanner': [
    { key: 'folderPath', step: 'Directory Configuration', label: 'Root Folder Path', type: 'text', placeholder: 'C:\\DevCode\\FicusEapp-UIAutomation\\FicusEapp', defaultValue: 'C:\\DevCode\\FicusEapp-UIAutomation\\FicusEapp', help: 'Full path to the root folder to scan for CSV files' },
    { key: 'enableBrowserSelection', step: 'Directory Configuration', label: 'Enable Browser Folder Selection', type: 'boolean', defaultValue: false, help: 'Allow browser folder picker UI (future feature)' },
    { key: 'includeFolderStructure', step: 'Output Options', label: 'Include Folder Hierarchy', type: 'boolean', defaultValue: true, help: 'Preserve folder structure in output JSON' },
    { key: 'flattenStructure', step: 'Output Options', label: 'Flatten Output Structure', type: 'boolean', defaultValue: false, help: 'Convert hierarchical structure to flat array of objects' },
    { key: 'maxFileSize', step: 'Performance Tuning', label: 'Max CSV File Size (MB)', type: 'number', placeholder: '100', defaultValue: 100, help: 'Skip CSV files larger than this size' },
    { key: 'maxRowsPerFile', step: 'Performance Tuning', label: 'Max Rows Per CSV', type: 'number', placeholder: '10000', defaultValue: 10000, help: '0 = unlimited' },
    { key: 'outputFormat', step: 'Output Options', label: 'Output Format', type: 'text', defaultValue: 'hierarchical', help: 'hierarchical | flat | nested-by-folder | csv-array' },
  ],
  'workbook-to-directory-mapper': [],
  'cartesian-expansion': [],
};
