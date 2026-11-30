/**
 * Extended DAG Node Type Definitions
 *
 * Implements enterprise-grade workflow patterns inspired by n8n and Dell Boomi:
 * - Port-based schema mapping with JSON type system
 * - Metadata-driven configuration manifests
 * - Data lineage tracking and topological validation
 * - Input/output port contracts with schema validation
 */

import type { PortDefinition, DataKind } from './workflow-model.js';

// ============================================================================
// Extended Data Kinds for Mapping and Transformation
// ============================================================================

export type ExtendedDataKind =
  | 'json'
  | 'workbook'
  | 'text'
  | 'phrases'
  | 'work-items'
  | 'matches'
  | 'schema'                    // Schema validation rules
  | 'mapping-config'            // Port mapping definitions
  | 'expression'                // Expression/formula definitions
  | 'adapter-config'            // Adapter connection config
  | 'test-metadata';            // Test project metadata

// ============================================================================
// Port Definition Extensions
// ============================================================================

export interface ExtendedPortDefinition extends PortDefinition {
  /** Schema validation rules for this port; required data must conform */
  schema?: SchemaValidationRule;
  /** Whether this port transforms/filters the data */
  transforms?: boolean;
  /** Default value if no input provided */
  defaultValue?: unknown;
  /** Example output for documentation */
  example?: unknown;
}

export interface SchemaValidationRule {
  type: 'object' | 'array' | 'string' | 'number' | 'boolean' | 'mixed';
  required?: string[];
  properties?: Record<string, SchemaValidationRule>;
  items?: SchemaValidationRule;
  pattern?: string;
  minLength?: number;
  maxLength?: number;
  minimum?: number;
  maximum?: number;
  enum?: unknown[];
}

// ============================================================================
// Node Manifests (Input/Output Port Contracts)
// ============================================================================

export interface NodeManifest {
  nodeTypeId: string;
  label: string;
  description: string;
  category: 'connector' | 'transformer' | 'mapper' | 'expression' | 'schema-validator';
  inputs: ExtendedPortDefinition[];
  outputs: ExtendedPortDefinition[];
  config: NodeConfigManifest;
  telemetry: string;
}

export interface NodeConfigManifest {
  /** Configuration fields exposed to user */
  fields: ConfigFieldManifest[];
  /** Schema for validation */
  schema: SchemaValidationRule;
  /** Default configuration values */
  defaults: Record<string, unknown>;
}

export interface ConfigFieldManifest {
  key: string;
  label: string;
  type: 'text' | 'number' | 'boolean' | 'textarea' | 'select' | 'multiselect' | 'json';
  description?: string;
  required?: boolean;
  defaultValue?: unknown;
  options?: Array<{ label: string; value: unknown }>;
  validation?: SchemaValidationRule;
}

// ============================================================================
// TRANSFORMER NODE
// ============================================================================
/**
 * Transforms the shape, format, or structure of data.
 *
 * Use cases:
 * - Rename/reshape object properties
 * - Filter rows/fields
 * - Flatten/nest data structures
 * - Convert data types
 * - Aggregate/group data
 */

export const TRANSFORMER_NODE_MANIFEST: NodeManifest = {
  nodeTypeId: 'transformer',
  label: 'Transformer',
  description: 'Reshape data: rename fields, filter, convert types, flatten/nest structures',
  category: 'transformer',
  inputs: [
    {
      id: 'data',
      label: 'Data to Transform',
      accepts: ['json', 'workbook'],
      transforms: false,
      schema: { type: 'mixed' }
    }
  ],
  outputs: [
    {
      id: 'output',
      label: 'Transformed Data',
      accepts: ['json'],
      transforms: true,
      schema: { type: 'mixed' }
    }
  ],
  config: {
    fields: [
      {
        key: 'transformations',
        label: 'Field Transformations',
        type: 'json',
        description: 'Array of field renames, type conversions, or aggregations',
        defaultValue: []
      },
      {
        key: 'filterExpression',
        label: 'Filter Rows (optional)',
        type: 'text',
        description: 'Expression to filter rows: e.g., "age > 18 && state === "CA""'
      },
      {
        key: 'outputStructure',
        label: 'Output Structure',
        type: 'select',
        options: [
          { label: 'Preserve Input', value: 'preserve' },
          { label: 'Flatten', value: 'flatten' },
          { label: 'Nest by Key', value: 'nest-by-key' }
        ],
        defaultValue: 'preserve'
      }
    ],
    schema: {
      type: 'object',
      properties: {
        transformations: {
          type: 'array',
          items: {
            type: 'object',
            required: ['sourceField'],
            properties: {
              sourceField: { type: 'string' },
              targetField: { type: 'string' },
              operation: { type: 'string', enum: ['rename', 'convert', 'aggregate', 'extract'] },
              targetType: { type: 'string', enum: ['string', 'number', 'boolean', 'date', 'json'] }
            }
          }
        }
      }
    },
    defaults: {
      transformations: [],
      outputStructure: 'preserve'
    }
  },
  telemetry: 'worksheets'
};

// ============================================================================
// MAPPER NODE
// ============================================================================
/**
 * Maps specific inputs from previous nodes to structured outputs.
 *
 * Use cases:
 * - Port-based column/field selection
 * - Join multiple upstream outputs
 * - Create derived fields from multiple sources
 * - Combine/merge records from different tables
 */

export const MAPPER_NODE_MANIFEST: NodeManifest = {
  nodeTypeId: 'mapper',
  label: 'Mapper',
  description: 'Map and join data from multiple inputs; select columns, perform lookups',
  category: 'mapper',
  inputs: [
    {
      id: 'primary',
      label: 'Primary Data',
      accepts: ['json', 'workbook'],
      multiple: false,
      schema: { type: 'mixed' }
    },
    {
      id: 'lookup',
      label: 'Lookup/Join Data',
      accepts: ['json'],
      multiple: true,
      optional: true,
      schema: { type: 'mixed' }
    }
  ],
  outputs: [
    {
      id: 'output',
      label: 'Mapped Data',
      accepts: ['json'],
      schema: { type: 'object' }
    }
  ],
  config: {
    fields: [
      {
        key: 'mappings',
        label: 'Field Mappings',
        type: 'json',
        description: 'Mapping configuration: input source → output field',
        required: true
      },
      {
        key: 'joinType',
        label: 'Join Type (for multiple inputs)',
        type: 'select',
        options: [
          { label: 'Inner Join', value: 'inner' },
          { label: 'Left Join', value: 'left' },
          { label: 'Full Outer Join', value: 'full' },
          { label: 'Concatenate', value: 'concat' }
        ],
        defaultValue: 'left'
      },
      {
        key: 'joinOn',
        label: 'Join Key Fields',
        type: 'json',
        description: 'e.g., [{"left": "id", "right": "record_id"}]'
      }
    ],
    schema: {
      type: 'object',
      required: ['mappings'],
      properties: {
        mappings: {
          type: 'array',
          items: {
            type: 'object',
            required: ['target', 'source'],
            properties: {
              target: { type: 'string' },
              source: { type: 'string' },
              sourcePort: { type: 'string' },
              path: { type: 'string' }
            }
          }
        }
      }
    },
    defaults: {
      mappings: [],
      joinType: 'left'
    }
  },
  telemetry: 'worksheets'
};

// ============================================================================
// EXPRESSION NODE
// ============================================================================
/**
 * Applies mathematical formulas, logic, or script-based transformations.
 *
 * Use cases:
 * - Math operations (sum, avg, count)
 * - Conditional logic (if/then/else)
 * - String manipulation
 * - Date calculations
 * - Custom JS expressions
 */

export const EXPRESSION_NODE_MANIFEST: NodeManifest = {
  nodeTypeId: 'expression',
  label: 'Expression',
  description: 'Apply formulas, conditional logic, or script transformations to data',
  category: 'expression',
  inputs: [
    {
      id: 'data',
      label: 'Input Data',
      accepts: ['json', 'workbook'],
      schema: { type: 'mixed' }
    }
  ],
  outputs: [
    {
      id: 'output',
      label: 'Expression Result',
      accepts: ['json'],
      schema: { type: 'mixed' }
    }
  ],
  config: {
    fields: [
      {
        key: 'expressionType',
        label: 'Expression Type',
        type: 'select',
        options: [
          { label: 'Formula (Math)', value: 'formula' },
          { label: 'Conditional (If/Then)', value: 'conditional' },
          { label: 'String Operations', value: 'string' },
          { label: 'Date/Time', value: 'datetime' },
          { label: 'Custom JavaScript', value: 'javascript' }
        ],
        defaultValue: 'formula'
      },
      {
        key: 'expression',
        label: 'Expression',
        type: 'textarea',
        description: 'Enter formula or expression (context variables: $item, $index, $sum, $avg, $count)',
        required: true
      },
      {
        key: 'outputField',
        label: 'Output Field Name',
        type: 'text',
        description: 'Field name for the result'
      }
    ],
    schema: {
      type: 'object',
      required: ['expression'],
      properties: {
        expressionType: { type: 'string', enum: ['formula', 'conditional', 'string', 'datetime', 'javascript'] },
        expression: { type: 'string' }
      }
    },
    defaults: {
      expressionType: 'formula'
    }
  },
  telemetry: 'worksheets'
};

// ============================================================================
// ADAPTER/CONNECTOR NODE
// ============================================================================
/**
 * Bridge interface for connecting to external data sources.
 *
 * Use cases:
 * - Connect to filesystems (Selenium directories, CSV files)
 * - Connect to databases
 * - Connect to APIs
 * - Connect to cloud services
 */

export const ADAPTER_NODE_MANIFEST: NodeManifest = {
  nodeTypeId: 'adapter',
  label: 'Adapter/Connector',
  description: 'Connect to external data sources: filesystems, databases, APIs',
  category: 'connector',
  inputs: [
    {
      id: 'config',
      label: 'Connection Config',
      accepts: ['adapter-config'],
      optional: true,
      schema: { type: 'object' }
    }
  ],
  outputs: [
    {
      id: 'data',
      label: 'Connected Data',
      accepts: ['json'],
      schema: { type: 'mixed' }
    }
  ],
  config: {
    fields: [
      {
        key: 'adapterType',
        label: 'Adapter Type',
        type: 'select',
        options: [
          { label: 'File System', value: 'filesystem' },
          { label: 'CSV/Excel', value: 'csv-excel' },
          { label: 'Database (SQLite)', value: 'sqlite' },
          { label: 'REST API', value: 'rest-api' },
          { label: 'Directory Scanner', value: 'directory-scanner' }
        ],
        defaultValue: 'filesystem',
        required: true
      },
      {
        key: 'connectionUri',
        label: 'Connection URI / Path',
        type: 'text',
        description: 'File path, URL, or connection string',
        required: true
      },
      {
        key: 'credentialsName',
        label: 'Credentials (optional)',
        type: 'text',
        description: 'Reference to stored credentials'
      }
    ],
    schema: {
      type: 'object',
      required: ['adapterType', 'connectionUri'],
      properties: {
        adapterType: { type: 'string', enum: ['filesystem', 'csv-excel', 'sqlite', 'rest-api', 'directory-scanner'] },
        connectionUri: { type: 'string' }
      }
    },
    defaults: {
      adapterType: 'filesystem'
    }
  },
  telemetry: 'worksheets'
};

// ============================================================================
// SCHEMA VALIDATOR NODE
// ============================================================================
/**
 * Validates that data conforms to a schema before passing downstream.
 *
 * Use cases:
 * - Enforce data structure contracts
 * - Validate required fields
 * - Type checking
 * - Fail fast on malformed data
 * - Generate validation reports
 */

export const SCHEMA_VALIDATOR_NODE_MANIFEST: NodeManifest = {
  nodeTypeId: 'schema-validator',
  label: 'Schema Validator',
  description: 'Validate data conforms to schema; fail fast on malformed data',
  category: 'schema-validator',
  inputs: [
    {
      id: 'data',
      label: 'Data to Validate',
      accepts: ['json', 'workbook'],
      schema: { type: 'mixed' }
    },
    {
      id: 'schema',
      label: 'Schema Definition',
      accepts: ['schema'],
      optional: true,
      schema: { type: 'object' }
    }
  ],
  outputs: [
    {
      id: 'valid',
      label: 'Valid Records',
      accepts: ['json'],
      schema: { type: 'mixed' }
    },
    {
      id: 'invalid',
      label: 'Invalid Records',
      accepts: ['json'],
      optional: true,
      schema: {
        type: 'array',
        items: {
          type: 'object',
          properties: {
            record: { type: 'mixed' },
            errors: {
              type: 'array',
              items: { type: 'string' }
            }
          }
        }
      }
    }
  ],
  config: {
    fields: [
      {
        key: 'schemaDefinition',
        label: 'Schema (JSON)',
        type: 'json',
        description: 'JSON Schema for validation',
        required: true
      },
      {
        key: 'strictMode',
        label: 'Strict Mode',
        type: 'boolean',
        description: 'Reject records with extra fields not in schema',
        defaultValue: false
      },
      {
        key: 'onValidationError',
        label: 'On Error',
        type: 'select',
        options: [
          { label: 'Skip Invalid Records', value: 'skip' },
          { label: 'Fail Pipeline', value: 'fail' },
          { label: 'Output to Invalid Port', value: 'split' }
        ],
        defaultValue: 'skip'
      }
    ],
    schema: {
      type: 'object',
      required: ['schemaDefinition'],
      properties: {
        schemaDefinition: { type: 'object' }
      }
    },
    defaults: {
      strictMode: false,
      onValidationError: 'skip'
    }
  },
  telemetry: 'worksheets'
};

// ============================================================================
// TEST PROJECT METADATA EXTRACTOR NODE
// ============================================================================
/**
 * Specialized extractor for Selenium test projects and CSV test plans.
 * Implements metadata-driven change detection and dynamic schema generation.
 */

export const TEST_METADATA_EXTRACTOR_MANIFEST: NodeManifest = {
  nodeTypeId: 'extract-test-metadata',
  label: 'Extract Test Project Metadata',
  description: 'Scan Selenium/test project directory and CSV test plans; detect changes; generate dynamic schemas',
  category: 'connector',
  inputs: [
    {
      id: 'projectPath',
      label: 'Test Project Path',
      accepts: ['json'],
      optional: true,
      schema: { type: 'string' }
    }
  ],
  outputs: [
    {
      id: 'testMetadata',
      label: 'Test Metadata',
      accepts: ['test-metadata', 'json'],
      schema: {
        type: 'object',
        properties: {
          scenarios: { type: 'array' },
          testSteps: { type: 'array' },
          dataRows: { type: 'array' },
          fileHashes: { type: 'object' },
          changeDetection: { type: 'object' }
        }
      }
    }
  ],
  config: {
    fields: [
      {
        key: 'testProjectPath',
        label: 'Test Project Root Directory',
        type: 'text',
        description: 'Path to Selenium or test project (e.g., C:\\DevCode\\FicusEapp-UIAutomation)',
        required: true
      },
      {
        key: 'testPlanDirectory',
        label: 'Test Plan CSV Directory',
        type: 'text',
        description: 'Path containing test scenario CSV files'
      },
      {
        key: 'scanForChanges',
        label: 'Enable Change Detection',
        type: 'boolean',
        description: 'Track file hashes and detect modifications',
        defaultValue: true
      },
      {
        key: 'extractStepDetails',
        label: 'Extract Individual Test Steps',
        type: 'boolean',
        description: 'Parse test files to extract actions, selectors, assertions',
        defaultValue: true
      },
      {
        key: 'correlateSpreadsheetData',
        label: 'Correlate with Spreadsheet Data',
        type: 'boolean',
        description: 'Match test scenarios to CSV row data (age, state, product)',
        defaultValue: true
      },
      {
        key: 'fileTypes',
        label: 'File Types to Scan',
        type: 'multiselect',
        options: [
          { label: 'Feature Files (.feature)', value: 'feature' },
          { label: 'Step Definitions (.js)', value: 'step-definition' },
          { label: 'Page Objects (.js)', value: 'page-object' },
          { label: 'Test Data CSV', value: 'test-data-csv' },
          { label: 'Config YAML', value: 'config' }
        ],
        defaultValue: ['feature', 'step-definition', 'page-object', 'test-data-csv']
      }
    ],
    schema: {
      type: 'object',
      required: ['testProjectPath'],
      properties: {
        testProjectPath: { type: 'string' },
        scanForChanges: { type: 'boolean' },
        extractStepDetails: { type: 'boolean' },
        correlateSpreadsheetData: { type: 'boolean' }
      }
    },
    defaults: {
      scanForChanges: true,
      extractStepDetails: true,
      correlateSpreadsheetData: true,
      fileTypes: ['feature', 'step-definition', 'page-object', 'test-data-csv']
    }
  },
  telemetry: 'worksheets'
};

// ============================================================================
// CARTESIAN EXPANSION NODE
// ============================================================================
/**
 * Disaggregates multi-value Test Scenarios (Product, Channel, State, Age, Scenario)
 * into unique, non-overlapping Azure DevOps Wiki Markdown user stories.
 */

export const CARTESIAN_EXPANSION_NODE_MANIFEST: NodeManifest = {
  nodeTypeId: 'cartesian-expansion',
  label: 'Cartesian Expansion',
  description: 'Disaggregate multi-value Test Scenarios (Product, Channel, State, Age, Scenario) into distinct Azure DevOps Wiki Markdown user stories',
  category: 'transformer',
  inputs: [
    {
      id: 'data',
      label: 'Workbook / Scenarios JSON',
      accepts: ['workbook', 'json'],
      transforms: false,
      schema: { type: 'mixed' }
    }
  ],
  outputs: [
    {
      id: 'output',
      label: 'Expanded User Stories',
      accepts: ['json'],
      transforms: true,
      schema: { type: 'object' }
    }
  ],
  config: {
    fields: [
      { key: 'sheetName', label: 'Source Worksheet Name', type: 'text', defaultValue: 'Test Scenarios' },
      { key: 'productColumn', label: 'Product Column', type: 'text', defaultValue: 'Product' },
      { key: 'channelColumn', label: 'Channel Column', type: 'text', defaultValue: 'Channel' },
      { key: 'stateColumn', label: 'State Column', type: 'text', defaultValue: 'State' },
      { key: 'ageColumn', label: 'Age Column', type: 'text', defaultValue: 'Age' },
      { key: 'scenarioColumn', label: 'Scenario Column', type: 'text', defaultValue: 'Scenario' },
      {
        key: 'allStateMode',
        label: '"All" State Handling',
        type: 'select',
        options: [
          { label: 'Generalized Nationwide / Default Tag', value: 'nationwide' },
          { label: 'Expand to All 51 U.S. Jurisdictions (50 States + DC)', value: 'us-jurisdictions' },
          { label: 'Expand to Applicable Product-Line Jurisdictions', value: 'product-jurisdictions' }
        ],
        defaultValue: 'nationwide'
      },
      { key: 'storyIdPrefix', label: 'User Story ID Prefix', type: 'text', defaultValue: 'US' }
    ],
    schema: {
      type: 'object',
      properties: {
        sheetName: { type: 'string' },
        allStateMode: { type: 'string', enum: ['nationwide', 'us-jurisdictions', 'product-jurisdictions'] },
        storyIdPrefix: { type: 'string' }
      }
    },
    defaults: {
      sheetName: 'Test Scenarios',
      productColumn: 'Product',
      channelColumn: 'Channel',
      stateColumn: 'State',
      ageColumn: 'Age',
      scenarioColumn: 'Scenario',
      allStateMode: 'nationwide',
      storyIdPrefix: 'US'
    }
  },
  telemetry: 'worksheets'
};

// ============================================================================
// Collection of All Extended Node Manifests
// ============================================================================

export const EXTENDED_NODE_MANIFESTS: NodeManifest[] = [
  TRANSFORMER_NODE_MANIFEST,
  MAPPER_NODE_MANIFEST,
  EXPRESSION_NODE_MANIFEST,
  ADAPTER_NODE_MANIFEST,
  SCHEMA_VALIDATOR_NODE_MANIFEST,
  TEST_METADATA_EXTRACTOR_MANIFEST,
  CARTESIAN_EXPANSION_NODE_MANIFEST
];

// ============================================================================
// Topological Ordering & Data Lineage Types
// ============================================================================

export interface DataLineageNode {
  nodeId: string;
  nodeType: string;
  topologicalLevel: number;
  inputs: string[];  // upstream node IDs
  outputs: string[]; // downstream node IDs
  schema: SchemaValidationRule;
}

export interface DataLineageGraph {
  nodes: DataLineageNode[];
  edges: Array<{ from: string; to: string; dataKind: ExtendedDataKind }>;
  isAcyclic: boolean;
  executionOrder: string[];
}

export interface ChangeDetectionMetadata {
  fileHash: string;
  lastScanned: string;
  lastModified: string;
  requiresSchemaUpdate: boolean;
  schemaChanges?: {
    added: string[];
    removed: string[];
    modified: string[];
  };
}

export interface MetadataDrivenSchema {
  version: string;
  generatedAt: string;
  sourceFile: string;
  fileHash: string;
  schema: SchemaValidationRule;
  changeDetection: ChangeDetectionMetadata;
  fields: Array<{
    name: string;
    type: string;
    required: boolean;
    source: string;
    example: unknown;
  }>;
}
