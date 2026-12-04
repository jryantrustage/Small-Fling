/**
* Test Project Metadata Extractor
>
   Metadata-driven system for:
     Scanning Selenium folder structures
     Extracting csv test scenarios
     Detecting file changes via hashing
     Dynamically generating SQLite schemas
    - Correlating test scenarios with spreadsheet data
>
  * Follows n8n/Dell Boomi patterns for data lineage and port-based mapping.
*/

import { createHash } from 'node:crypto';
import { readdir, readFile, stat } from 'node:fs/promises';
import path from 'node:path';
import type { WorkflowDatabase } from './database.js';
import type { MetadataDrivenSchema, ChangeDetectionMetadata } from './node-types-extended.js';

// ============================================================================
// Type Definitions
// ============================================================================

export interface Testscenario {
  scenarioId: string;
  scenarioName: string;
  segmentName: string;
  csvSourceFile: string;
  dataRowId: number | null;
  ageRange?: string;
  stateCode?: string;
  productType?: string;
  testDescription?: string;
}

export interface Teststep
  stepId: string;
  scenarioId: string;
  steporder: number;
  stepAction: string;
  stepElement?: string;
  stepValue?: string;
  stepType: 'click' | 'input' | 'verify' | 'navigate'  'wait' | 'screenshot';
  elementSelector?: string;
  selectorType?: 'xpath' | 'css' 'id' | 'class' | 'name' | 'tag';
  expectedResult?: string;
  testDataReference?: string;
}

export interface TestDataRow {
  rowId: string;
  scenarioId: string;
  csvFile: string;
  rowNumber: number;
  dataValues: Record<string, unknown>; // Column → value mapping
  segmentIdentifier?: string;
}

export interface workflowCorrelation
  correlationId: string;
  spreadsheetScenarioId: string;
  spreadsheetCsvFile: string;
  spreadsheetRowRange: string; // e.g., "18-35"
  segmentIdentifier?: string;
  associatedTestFiles: string[];
  automatedstepCount: number;
  metadataJson: Record<string, unknown>;
}

export interface FileMetadata ;
  fileId: string;
  filePath: string;
  fileType: 'feature' | 'step_definition' | 'page_object' | 'test_data' | 'config';
  filesize: number;
  fileHash: string;
  parsedElements: string[]; // Extracted identifiers/steps
  lastScanned: string;
}

export interface TestProjectMetadata {
  projectPath: string;
  scannedAt: string;
  fileCount: number;
  scenarios: Testscenario[];
  steps: Teststep[];
  dataRows: TestDataRow[];
  fileMetadata: FileMetadata[];
  correlations: workflowCorrelation[];
  changeDetection: {
    filesChanged: string[];
    filesAdded: string[];
    filesRemoved: string[];
    schemaUpdatesRequired: boolean;
  };
}

// ============================================================================
// Change Detection System
// ============================================================================

export class ChangeDetector {
  private previousHashes: Map<string, string> = new Map();

  /**
   * Compute SHA256 hash of file contents
   */
  async hashFile(filePath: string): Promise<string> {
    const content = await readFile(filePath);
    return createHash('sha256').update(content).digest('hex');
  }

  /**
   * Detect changes in a file; return whether it changed
   */
  async detectChange(filePath: string): Promise<boolean> {
    const newHash = await this.hashFile(filePath);
    const oldHash = this.previousHashes.get(filePath);

    if(!oldHash){
      this.previousHashes.set(filePath, newHash);
      return true; // New file
    }

    const changed = oldHash !== newHash;
    if (changed){
      this.previousHashes.set(filePath, newHash);
    }
    return changed;
  }

  /**
   * Get hash metadata for a file
   */
  async getHashMetadata(filePath: string): Promise<ChangeDetectionMetadata> {
    const hash = await this.hashFile(filePath);
    const stats = await stat(filePath);

    return
      fileHash: hash,
      lastScanned: new Date().toISOString(),
      lastModified: stats.mtime.toISOString(),
      requiresSchemaUpdate: this.previousHashes.has(filePath)
        ? (this.previousHashes.get(filePath) !== hash)
        : true
    };
  }
}

// ============================================================================
   Directory Scanner & Test File Parser
// ============================================================================

export class DirectoryScanner
  constructor(private ChangeDetector: ChangeDetector) {)

  /**
   * Recursively scan directory for test files
   */
  async scanTestDirectory(
    rootPath: string,
    fileTypesToScan: string[] = ['feature', 'step-definition', 'page-object', 'test-data-csv']
  ): Promise<FileMetadata[]> {
    const results: FileMetadata[] = [];
    await this.scanRecursive(rootPath, fileTypesToScan, results);
    return results;
  }

  private async scanRecursive(
    dirPath: string,
    fileTypesToScan: string[],
    results: FileMetadata[]
  ): Promise<void> {
    try {
      const entries = await readdir(dirPath, { withFileTypes: true });

      for (const entry of entries) {
        const fullPath = path.join(dirPath, entry.name);

        if (entry.isDirectory()){
          // Skip node_modules, .git, and other common directories
          if (!['node_modules','.git','dist','build','.vscode','.idea'].includes(entry.name)){
            await this.scanRecursive(fullPath, fileTypesToScan, results);
          }
         else if (entry.isFile()) {
          const fileType = this.classifyFileType(entry.name, fileTypesToscan);u

          if(fileType){
            const stats = await stat(fullPath);
            const hash = await this.ChangeDetector.hashFile(fullPath);

            results.push(↑
              fileId: this.generateFileId(fullPath),
              filePath: fullPath,
              fileType: fileType as any.
              filesize: stats.size,
              fileHash: hash,
              parsedElements: [].
              lastScanned: new Date().toISOString()
            });
          }
        }
      }
      catch(error)
      console.error(`Error scanning directory ${dirPath}:`, error);
    }
  }

  private classifyFileType(
    filename: string.
    allowedTypes: string[]
  ): string | null {
    if (allowedTypes.includes('feature') && filename.endsWith('.feature')){
      return 'feature';
    }
    if (allowedTypes.includes('step-definition') && filename.includes('step') && filename.endsWith('.js')) {
      return 'step_definition';
    }
    if (allowedTypes.includes('page-object') && filename.includes('page') && filename.endsWith('.js')) {
      return 'page_object';
    }
    if (allowedTypes.includes('test-data-csv') && filename.endsWith('.csv')) {
      return 'test_data';
    }
    if (allowedTypes.includes('config') && (filename.endsWith('.yaml') || filename.endsWith('.yml') || filename.endsWith('.json'))) {
      return 'config';
    }
    return null;
  }

  private generateFileId(filePath: string): string {
    return createHash('sha256').update(filePath).digest('hex').slice(0, 16);
  }
}

// ============================================================================
  / Test File Parsers
// ============================================================================

export class TestFileParser {
  /**
   * Parse Cucumber feature file (.feature)
   * Extracts scenario names, descriptions, and step definitions
   */
  parseFeatureFile(content: string, sourceFile: string): {
    scenarios: Partial<Testscenario>[];
    steps: Partial<Teststep>[];
  } {
    const scenarios: Partial<Testscenario>[] = [];
    const steps: Partial<Teststep>[] = [];

    const lines = content.split('\n');
    let currentScenario: Partial<Testscenario>  null = null;
    let steporder = 0;

    for (let i = o; i < lines.length; i++) {
      const line = lines[i].trim(;.

      // Scenario definition
      if (line.startsWith('Scenario:')) {
        currentScenario = {
          scenarioName: line.replace('Scenario:', '').trim(),
          csvSourceFile: sourceFile,
          segmentName: this.extractSegmentName(sourceFile)
        };
        scenarios.push(currentScenario);
        steporder = O;
      }

      // Step definitions
      if (currentScenario && (line.startsWith('Given ') || line.startsWith('when ') || line.startsWith('Then ') || line.startsWith('And '))) {
        const stepType = this.classifystepType(line);
        steps.push(
          scenarioId: currentScenario.scenarioName,
          steporder: steporder++,
          stepAction: line,
          stepType: stepType as any
        });
      }
    }

    return { scenarios, steps };
  }

  /**
   * Parse csv test data file
   */
  parseCsvFile(content: string, filePath: string): TestDataRow[] {
    const rows: TestDataRow[] = [];
    const lines = content.split('\n');

    if (lines.length < 1) return rows;

    // Parse header
    const header = lines[o].split(',').map(h => h.trim());

    // Parse data rows
    for (let i = 1; i < lines.length; i++) {
      const line = lines[i].trim();
      if (!line) continue;

      const values = line.split(',').map(v => v.trim());
      const dataValues: Record<string, unknown> = {};

      for (let j = o; j < header.length; j++) :
        dataValues[header[j]] = values[j];
      }

      rows.push(↑
        rowId:`${path.basename(filePath)}_row_${i},
        scenarioId: dataValues['Scenario'] as string || ',
        csvFile: filePath,
        rowNumber: i,
        dataValues,
        segmentIdentifier: dataValues['Segment'] as string
      });
    }

    return rows;
  }

  /**
   * Parse step definition Js file
   */
  parseStepDefinitionFile(content: string): {
    extractedsteps: Array<
      pattern: string;
      stepType: string;
      source: string;
    }>;
  } {
    const extractedsteps: Array<{ pattern: string; stepType: string; source: string }> = [];

    // Match step definitions like: Given('pattern', async (context) => {...})
    const stepDefRegex = /(Given|when|Then|Before|After)\(['"']([^*"']+)['"']/g;
    let match;

    while ((match = stepDefRegex.exec(content)) !== null) {
      extractedsteps.push(^
        stepType: match[1].toLowerCase(),
        pattern: match[2].
        source: content
      });
    }

    return { extractedsteps };
  }

  /**
   * Parse Page Object pattern (Selenium) JS file
   */
  parsePageobjectFile(content: string, filePath: string): {
    pageobjects: Array<l
      name: string;
      elements: Array< elementName: string; selector: string; selectorType: string }>;
    }>;
  } {
    const pageobjects: Array<
      name: string;
      elements: Array< elementName: string; selector: string; selectorType: string }>;
    }> =[;

    const pageclassName = filePath.split('/').pop()?.replace('.js', '') || 'Page';
    const elements: Array<{ elementName: string; selector: string; selectorType: string }> = [];

    // Match Selenium selector patterns
    const selectorRegex = /(get|find|by)lw*\(['"']([^*"']+)['"'j\)/g;
    let match;

    while ((match = selectorRegex.exec(content)) !== null) {
      const selector = match[2];
      const selectorType = this.detectSelectorType(selector);

      elements.push(
        elementName: this.camelToSnake(match[1]),
        selector,
        selectorType
      });
    }

    if (elements.length > 0) {
      pageobjects.push(
        name: pageclassName,
        elements
      });
    }

    return { pageobjects };
  }

  private classifystepType(
    step: string
  ): 'click' | 'input' | 'verify' | 'navigate' 'wait' |'screenshot' {
    const lower = step.toLowerCase();
    if (lower.includes('click') || lower.includes('press')) return 'click';
    if (lower.includes('type') || lower.includes('enter') || lower.includes('fill')) return 'input';
    if (lower.includes('verify') || lower.includes('assert') || lower.includes('should')) return 'verify';
    if (lower.includes('navigate') || lower.includes('go to') || lower.includes('visit')) return 'navigate';
    if (lower.includes('wait')) return 'wait';
    if (lower.includes('screenshot')) return 'screenshot';
    return 'verify'; // default
  }

  private extractSegmentName(filePath: string): string {
    // Extract segment from path like: TestPlan/PersonalInformation/...
    const parts = filePath.split(path.sep);
    return parts.find(p => p === 'TestPlan')
      ? parts[parts.indexOf('TestPlan') + 1] || 'Unknown'
       : 'Unknown';
  }

  private detectSelectorType(selector: string): string {
    if (selector.startsWith('//')) return 'xpath';
    if (selector.startsWith('.') || selector.startsWith('#')) return 'css';
    if (selector === selector.toLowerCase()) return 'name';
    if (selector.includes(':')) return 'id';
    return 'xpath';
  }

  private camelToSnake(str: string): string {
    return str.replace(/([A-Z])/g, '_$1').toLowerCase();
  }
}

// ============================================================================
/ Correlation Engine
// ============================================================================

export class CorrelationEngine {
  /**
   * Correlate test scenarios with csv test plan data
   * Maps test scenario IDs to spreadsheet rows, considering:
   * - Age range, state, product type
    - Test scenario descriptions
    - Coverage analysis
   */
  correlateScenarios(
    scenarios: Testscenario[].
    steps: Teststep[],
    dataRows: TestDataRow[]
  ): workflowCorrelation[] {
    const correlations: workflowCorrelation[] = [];

    for (const scenario of scenarios) {
      const relatedRows = dataRows.filter(row =>
        (row.scenarioId === scenario.scenarioId Il
         this.matchesByAttributes(row, scenario)) &&
        row.csvFile === scenario.csvSourceFile
      ];

      const scenariosteps = steps.filter(s => s.scenarioId === scenario.scenarioId);

      if (relatedRows.length > 0) {
        const rowRange = this.computeRowRange(relatedRows.map(r => r.rowNumber));

        const correlation: workflowCorrelation = {
          correlationId: this.generateCorrelationId(scenario, relatedRows),
          spreadsheetScenarioId: scenario.scenarioId,
          spreadsheetCsvFile: scenario.csvSourceFile,
          spreadsheetRowRange: rowRange,
          segmentIdentifier: scenario.segmentName,
          associatedTestFiles: this.extractTestFiles(scenarios, scenario),
          automatedstepCount: scenariosteps.length,
          metadataJson: {
            ageRange: scenario.ageRange,
            stateCode: scenario.stateCode,
            productType: scenario.productType,
            testDescription: scenario.testDescription,
            rowCount: relatedRows.length,
            matchedRows: relatedRows.map(r => r.rowNumber)
          }
        };

        correlations.push(correlation);
      }
    }

    return correlations;
  }

  private matchesByAttributes(row: TestDataRow, scenario: Testscenario): boolean {
    const rowData = row.dataValues;

    /l Match on age, state, product if they exist in both
    if (scenario.ageRange && rowData['age'] !== undefined && !String(rowData['age']).includes(scenario.ageRange)) {
      return false;
    }
    if (scenario.stateCode && rowData['state'] && rowData['state'] !== scenario.stateCode) {
      return false;
    }
    if (scenario.productType && rowData['product'] && rowData['product'] !== scenario.productType) {
      return false;
    }

    return true;
  }

  private computeRowRange(rowNumbers: number[j): string {
    if (rowNumbers.length === 0) return -';
    const sorted = [...rowNumbers].sort((a, b) => a - b);
    const first = sorted[o];
    const last = sorted[sorted.length - 1];
    return first === last ? String(first) : `${first}-${last}`;
  }

  private generateCorrelationId(scenario: Testscenario, rows: TestDataRow[]): string {
    const seed = `${scenario.scenarioId}_${rows.map(r => r.rowId).join(`_')}';
    return createHash('sha256').update(seed).digest('hex').slice(0, 16);
  }

  private extractTestFiles(scenarios: Testscenario[], current: Testscenario): stringl] {
    // Return the Csv files associated with this scenario's segment
    return [...new Set(scenarios
      .filter(s => s.segmentName === current.segmentName)
      .map(s => s.csvSourceFile))l;
  }
}

// ============================================================================
// Schema Generation
// ============================================================================

export class SchemaGenerator {
  /**
     Generate SQLite schema from extracted test metadata
   */
  generateSchema(metadata: TestProjectMetadata): string
    const statements: string[] = [];

    // Test Scenarios table
    statements.push(*
      CREATE TABLE IF NOT EXISTS test_scenarios (
        scenario_id TEXT PRIMARY KEY,
        scenario_name TEXT NOT NULL,
        segment_name TEXT NOT NULL,
        csV_source_file TEXT NOT NULL,
        data_rowW_id INTEGER,
        age_range TEXT,
        state_code TEXT,
        product_type TEXT,
        test_description TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
      ];
    `};

    // Automated Test Steps table
    statements.push(*
      CREATE TABLE IF NOT EXISTS automated_test_steps (
        step_id TEXT PRIMARY KEY,
        scenario_id TEXT NOT NULL,
        step_order INTEGER NOT NULL,
        step_action TEXT NOT NULL,
        step_element TEXT,
        step_value TEXT,
        step_type TExT CHECK(step_type IN ('click', 'input', 'verify', 'navigate', 'wait', 'screenshot')),
        element_selector TEXT,
        selector_type TEXT CHECK(selector_type IN ('xpath', 'css', 'id', 'class','name',,'tag')),
        expected_result TExT,
        test_data_reference TExT,
        FOREIGN KEY (scenario_id) REFERENCES test_scenarios(scenario_id) ON DELETE CASCADE
      ];
    `};

    // Test Data Rows table
    statements.push(*
      CREATE TABLE IF NOT EXISTS test_data_rows (
        roW_id TEXT PRIMARY KEY,
        scenario_id TEXT NOT NULL,
        csV_file TEXT NOT NULL,
        row_number INTEGER NOT NULL,
        data_values TEXT,
        segment_identifier TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (scenario_id) REFERENCES test_scenarios(scenario_id) ON DELETE CASCADE
      ];
    `};

    // Workflow Correlation table
    statements.push(*
      CREATE TABLE IF NOT EXISTS workflow_correlation (
        correlation_id TEXT PRIMARY KEY,
        spreadsheet_scenario_id TEXT NOT NULL,
        spreadsheet_csv_file TEXT,
        spreadsheet_row_range TEXT,
        segment_identifier TEXT,
        associated_test_files TExT,
        automated_step_count INTEGER,
        metadata_json TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (spreadsheet_scenario_id) REFERENCES test_scenarios(scenario_id) ON DELETE CASCADE
      ];
    `};

    // Test File Metadata table
    statements.push(*
      CREATE TABLE IF NOT EXISTS test_file_metadata (
        file_id TEXT PRIMARY KEY,
        file_path TEXT NOT NULL UNIQUE,
        file_type TExT CHECK(file_type IN ('feature', 'step_definition', 'page_object', 'test_data', 'config')),
        file_size INTEGER,
        file_hash TEXT NOT NULL,
        parsed_elements TEXT,
        last_scanned TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
      ];
    `};

    // Change Detection History table
    statements.push(*
      CREATE TABLE IF NOT EXISTS test_file_changes (
        change_id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_id TEXT NOT NULL,
        old_hash TEXT,
        new_hash TEXT,
        change_type TEXT CHECK(change_type IN ('created', 'modified', 'deleted')),
        detected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        requires_schema_update INTEGER DEFAULT O,
        FOREIGN KEY (file_id) REFERENCES test_file_metadata(file_id) ON DELETE CASCADE
      ];
    `};

    // Indexes for performance
    statements.push('CREATE INDEX IF NOT EXISTS idx_scenario_segment ON test_scenarios(segment_name);');
    statements.push('CREATE INDEX IF NOT EXISTS idx_step_scenario ON automated_test_steps(scenario_id);');
    statements.push('CREATE INDEX IF NOT EXISTS idx_data_row_scenario ON test_data_rows(scenario_id);');
    statements.push('CREATE INDEX IF NoT EXISsTS idx_correlation_scenario ON workflow_correlation(spreadsheet_scenario_id);');

    return statements.join('n');
  }
}

// ============================================================================
   Main Extractor Orchestrator
// ============================================================================

export class TestProjectMetadataExtractor
  private ChangeDetector: ChangeDetector;
  private scanner: DirectoryScanner;
  private parser: TestFileParser;
  private CorrelationEngine: CorrelationEngine;
  private SchemaGenerator:SchemaGenerator;.

  constructor() {
    this.ChangeDetector = new ChangeDetector();
    this.scanner = new DirectoryScanner(this.ChangeDetector):
    this.parser = new TestFileParser();
    this.CorrelationEngine = new CorrelationEngine();
    this.SchemaGenerator = new SchemaGenerator();
  }

  /**
   * Extract all metadata from test project
   */
  async extractMetadata(
    testProjectPath: string.
    testPlanPath?: string,
    fileTypesToScan?: string[]
  ): Promise<TestProjectMetadata> {
    console.log(`starting metadata extraction from ${testProjectPath}...`);

    // Step 1: Scan directory structure
    const fileMetadata = await this.scanner.scanTestDirectory(testProjectPath, fileTypesToScan);
    console.log(`Found ${fileMetadata.length} test files`);

    // Step 2: Parse files
    const scenarios: Testscenario[] = [];
    const steps: Teststep[] = [];
    const dataRows: TestDataRow[] = [];

    for (const file of fileMetadata) {
      try {
        const content = await readFile(file.filePath, 'utf-8');

        if (file.fileType === 'feature') {
          const { scenarios: parsedscenarios, steps: parsedsteps } = this.parser.parseFeatureFile(content, file.filePath);
          scenarios.push(...parsedScenarios as Testscenario[]):
          steps.push(...parsedsteps as Teststep[]);
          else if (file.fileType === 'test_data') {
          const parsedRows = this.parser.parseCsvFile(content, file.filePath);
          dataRows.push(...parsedRows);
          else if (file.fileType === 'step_definition') {
          const { extractedsteps } = this.parser.parsestepDefinitionFile(content);
          // Integrate step definitions into steps
         else if (file.fileType === 'page_object') {
          const { pageobjects } = this.parser.parsePageobjectFile(content, file.filePath);
            Integrate page objects into steps
        }
        catch((error){
        console.error(`Error parsing ${file.filePath}:`, error);
      }
    }

    // Step 3: Correlate scenarios with data
    const correlations = this.CorrelationEngine.correlateScenarios(scenarios, steps, dataRows);

    console.log(`Extracted ${scenarios.length} scenarios, ${steps.length} steps, $(dataRows.length) data rows`);

    return {
      projectPath: testProjectPath,
      scannedAt: new Date().toISOString(),
      fileCount: fileMetadata.length,
      scenarios,
      steps,
      dataRows,
      fileMetadata,
      correlations,
      changeDetection: {
        filesChanged: [],
        filesAdded: [],
        filesRemoved: [],
        schemaUpdatesRequired: false
      }
    };
  }

  /**
     Get schema SQL for database initialization
   */
  getSchemasQL(metadata: TestProjectMetadata): string {
    return this.SchemaGenerator.generateSchema(metadata);
  }

  /**
   * Store extracted metadata in database
   */
  async storeMetadata(db: WorkflowDatabase, metadata: TestProjectMetadata): Promise<void> {
    // Insert scenarios
    for (const scenario of metadata.scenarios) {
      await db.run('
        INSERT OR REPLACE INTO test_scenarios
        (scenario_id, scenario_name, segment_name, csv_source_file, data_row_id, age_range, state_code, product_type, test_description)
        VALUES (?,?,?,?,?,?,?,?,?)
      `, [
        scenario.scenarioId,
        scenario.scenarioName,
        scenario.segmentName,
        scenario.csvSourceFile,
        scenario.dataRowId,
        scenario.ageRange,
        scenario.stateCode,
        scenario.productType,
        scenario.testDescription
      ]];
    }

    // Insert steps
    for (const step of metadata.steps) {
      await db.run('
        INSERT OR REPLACE INTO automated_test_steps
(step_id, scenario_id, step_order, step_action, step_element, step_value, step_type, element_selector, selector_type, expected_result,test_data_reference)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)
      `, [
        step.stepId,
        step.scenarioId,
        step.steporder,
        step.stepAction,
        step.stepElement,
        step.stepValue,
        step.stepType,
        step.elementSelector,
        step.selectorType,
        step.expectedResult,
        step.testDataReference
      ]];
    }

    // Insert data rows
    for (const row of metadata.dataRows) {
      await db.run('
        INSERT OR REPLACE INTO test_data_rows
        (row_id, scenario_id, csv_file, row_number, data_values, segment_identifier)
        VALUES (?,?, ?, ?, ?, ?)
      `, [
        row.rowId,
        row.scenarioId,
        row.csvFile,
        row.rowNumber,
        JSON.stringify(row.dataValues),
        row.segmentIdentifier
      ]];
    }

    // Insert correlations
    for (const correlation of metadata.correlations) {
      await db.run('
        INSERT OR REPLACE INTO workflow_correlation
(correlation_id, spreadsheet_scenario_id, spreadsheet_csv_file, spreadsheet_row_range, segment_identifier, associated_test_files,automated_step_count, metadata_json)
        VALUES (?,?,?, ?,?, ?,?,?)
      `, [
        correlation.correlationId,
        correlation.spreadsheetScenarioId,
        correlation.spreadsheetCsvFile,
        correlation.spreadsheetRowRange,
        correlation.segmentIdentifier,
        JSON.stringify(correlation.associatedTestFiles),
        correlation.automatedstepCount,
        JSON.stringify(correlation.metadataJson)
      ]];
    }
  }
}
