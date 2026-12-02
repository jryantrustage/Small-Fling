/**
 * Test Project Metadata Extractor
 *
 * Metadata-driven system for:
 * - Scanning Selenium folder structures
 * - Extracting CSV test scenarios
 * - Detecting file changes via hashing
 * - Dynamically generating SQLite schemas
 * - Correlating test scenarios with spreadsheet data
 *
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

export interface TestScenario {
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

export interface TestStep {
  stepId: string;
  scenarioId: string;
  stepOrder: number;
  stepAction: string;
  stepElement?: string;
  stepValue?: string;
  stepType: 'click' | 'input' | 'verify' | 'navigate' | 'wait' | 'screenshot';
  elementSelector?: string;
  selectorType?: 'xpath' | 'css' | 'id' | 'class' | 'name' | 'tag';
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

export interface WorkflowCorrelation {
  correlationId: string;
  spreadsheetScenarioId: string;
  spreadsheetCsvFile: string;
  spreadsheetRowRange: string; // e.g., "18-35"
  segmentIdentifier?: string;
  associatedTestFiles: string[];
  automatedStepCount: number;
  metadataJson: Record<string, unknown>;
}

export interface FileMetadata {
  fileId: string;
  filePath: string;
  fileType: 'feature' | 'step_definition' | 'page_object' | 'test_data' | 'config';
  fileSize: number;
  fileHash: string;
  parsedElements: string[]; // Extracted identifiers/steps
  lastScanned: string;
}

export interface TestProjectMetadata {
  projectPath: string;
  scannedAt: string;
  fileCount: number;
  scenarios: TestScenario[];
  steps: TestStep[];
  dataRows: TestDataRow[];
  fileMetadata: FileMetadata[];
  correlations: WorkflowCorrelation[];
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

    if (!oldHash) {
      this.previousHashes.set(filePath, newHash);
      return true; // New file
    }

    const changed = oldHash !== newHash;
    if (changed) {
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

    return {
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
// Directory Scanner & Test File Parser
// ============================================================================

export class DirectoryScanner {
  constructor(private changeDetector: ChangeDetector) {}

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

        if (entry.isDirectory()) {
          // Skip node_modules, .git, and other common directories
          if (!['node_modules', '.git', 'dist', 'build', '.vscode', '.idea'].includes(entry.name)) {
            await this.scanRecursive(fullPath, fileTypesToScan, results);
          }
        } else if (entry.isFile()) {
          const fileType = this.classifyFileType(entry.name, fileTypesToScan);

          if (fileType) {
            const stats = await stat(fullPath);
            const hash = await this.changeDetector.hashFile(fullPath);

            results.push({
              fileId: this.generateFileId(fullPath),
              filePath: fullPath,
              fileType: fileType as any,
              fileSize: stats.size,
              fileHash: hash,
              parsedElements: [],
              lastScanned: new Date().toISOString()
            });
          }
        }
      }
    } catch (error) {
      console.error(`Error scanning directory ${dirPath}:`, error);
    }
  }

  private classifyFileType(
    filename: string,
    allowedTypes: string[]
  ): string | null {
    if (allowedTypes.includes('feature') && filename.endsWith('.feature')) {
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
// Test File Parsers
// ============================================================================

export class TestFileParser {
  /**
   * Parse Cucumber feature file (.feature)
   * Extracts scenario names, descriptions, and step definitions
   */
  parseFeatureFile(content: string, sourceFile: string): {
    scenarios: Partial<TestScenario>[];
    steps: Partial<TestStep>[];
  } {
    const scenarios: Partial<TestScenario>[] = [];
    const steps: Partial<TestStep>[] = [];

    const lines = content.split('\n');
    let currentScenario: Partial<TestScenario> | null = null;
    let stepOrder = 0;

    for (let i = 0; i < lines.length; i++) {
      const line = lines[i].trim();

      // Scenario definition
      if (line.startsWith('Scenario:')) {
        currentScenario = {
          scenarioName: line.replace('Scenario:', '').trim(),
          csvSourceFile: sourceFile,
          segmentName: this.extractSegmentName(sourceFile)
        };
        scenarios.push(currentScenario);
        stepOrder = 0;
      }

      // Step definitions
      if (currentScenario && (line.startsWith('Given ') || line.startsWith('When ') || line.startsWith('Then ') || line.startsWith('And '))) {
        const stepType = this.classifyStepType(line);
        steps.push({
          scenarioId: currentScenario.scenarioName,
          stepOrder: stepOrder++,
          stepAction: line,
          stepType: stepType as any
        });
      }
    }

    return { scenarios, steps };
  }

  /**
   * Parse CSV test data file
   */
  parseCsvFile(content: string, filePath: string): TestDataRow[] {
    const rows: TestDataRow[] = [];
    const lines = content.split('\n');

    if (lines.length < 1) return rows;

    // Parse header
    const header = lines[0].split(',').map(h => h.trim());

    // Parse data rows
    for (let i = 1; i < lines.length; i++) {
      const line = lines[i].trim();
      if (!line) continue;

      const values = line.split(',').map(v => v.trim());
      const dataValues: Record<string, unknown> = {};

      for (let j = 0; j < header.length; j++) {
        dataValues[header[j]] = values[j];
      }

      rows.push({
        rowId: `${path.basename(filePath)}_row_${i}`,
        scenarioId: dataValues['Scenario'] as string || '',
        csvFile: filePath,
        rowNumber: i,
        dataValues,
        segmentIdentifier: dataValues['Segment'] as string
      });
    }

    return rows;
  }

  /**
   * Parse step definition JS file
   */
  parseStepDefinitionFile(content: string): {
    extractedSteps: Array<{
      pattern: string;
      stepType: string;
      source: string;
    }>;
  } {
    const extractedSteps: Array<{ pattern: string; stepType: string; source: string }> = [];

    // Match step definitions like: Given('pattern', async (context) => {...})
    const stepDefRegex = /(Given|When|Then|Before|After)\(['"`]([^'"`]+)['"`]/g;
    let match;

    while ((match = stepDefRegex.exec(content)) !== null) {
      extractedSteps.push({
        stepType: match[1].toLowerCase(),
        pattern: match[2],
        source: content
      });
    }

    return { extractedSteps };
  }

  /**
   * Parse Page Object pattern (Selenium) JS file
   */
  parsePageObjectFile(content: string, filePath: string): {
    pageObjects: Array<{
      name: string;
      elements: Array<{ elementName: string; selector: string; selectorType: string }>;
    }>;
  } {
    const pageObjects: Array<{
      name: string;
      elements: Array<{ elementName: string; selector: string; selectorType: string }>;
    }> = [];

    const pageClassName = filePath.split('/').pop()?.replace('.js', '') || 'Page';
    const elements: Array<{ elementName: string; selector: string; selectorType: string }> = [];

    // Match Selenium selector patterns
    const selectorRegex = /(get|find|by)\w*\(['"`]([^'"`]+)['"`]\)/g;
    let match;

    while ((match = selectorRegex.exec(content)) !== null) {
      const selector = match[2];
      const selectorType = this.detectSelectorType(selector);

      elements.push({
        elementName: this.camelToSnake(match[1]),
        selector,
        selectorType
      });
    }

    if (elements.length > 0) {
      pageObjects.push({
        name: pageClassName,
        elements
      });
    }

    return { pageObjects };
  }

  private classifyStepType(
    step: string
  ): 'click' | 'input' | 'verify' | 'navigate' | 'wait' | 'screenshot' {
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
// Correlation Engine
// ============================================================================

export class CorrelationEngine {
  /**
   * Correlate test scenarios with CSV test plan data
   * Maps test scenario IDs to spreadsheet rows, considering:
   * - Age range, state, product type
   * - Test scenario descriptions
   * - Coverage analysis
   */
  correlateScenarios(
    scenarios: TestScenario[],
    steps: TestStep[],
    dataRows: TestDataRow[]
  ): WorkflowCorrelation[] {
    const correlations: WorkflowCorrelation[] = [];

    for (const scenario of scenarios) {
      const relatedRows = dataRows.filter(row =>
        (row.scenarioId === scenario.scenarioId ||
         this.matchesByAttributes(row, scenario)) &&
        row.csvFile === scenario.csvSourceFile
      );

      const scenarioSteps = steps.filter(s => s.scenarioId === scenario.scenarioId);

      if (relatedRows.length > 0) {
        const rowRange = this.computeRowRange(relatedRows.map(r => r.rowNumber));

        const correlation: WorkflowCorrelation = {
          correlationId: this.generateCorrelationId(scenario, relatedRows),
          spreadsheetScenarioId: scenario.scenarioId,
          spreadsheetCsvFile: scenario.csvSourceFile,
          spreadsheetRowRange: rowRange,
          segmentIdentifier: scenario.segmentName,
          associatedTestFiles: this.extractTestFiles(scenarios, scenario),
          automatedStepCount: scenarioSteps.length,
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

  private matchesByAttributes(row: TestDataRow, scenario: TestScenario): boolean {
    const rowData = row.dataValues;

    // Match on age, state, product if they exist in both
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

  private computeRowRange(rowNumbers: number[]): string {
    if (rowNumbers.length === 0) return '';
    const sorted = [...rowNumbers].sort((a, b) => a - b);
    const first = sorted[0];
    const last = sorted[sorted.length - 1];
    return first === last ? String(first) : `${first}-${last}`;
  }

  private generateCorrelationId(scenario: TestScenario, rows: TestDataRow[]): string {
    const seed = `${scenario.scenarioId}_${rows.map(r => r.rowId).join('_')}`;
    return createHash('sha256').update(seed).digest('hex').slice(0, 16);
  }

  private extractTestFiles(scenarios: TestScenario[], current: TestScenario): string[] {
    // Return the CSV files associated with this scenario's segment
    return [...new Set(scenarios
      .filter(s => s.segmentName === current.segmentName)
      .map(s => s.csvSourceFile))];
  }
}

// ============================================================================
// Schema Generation
// ============================================================================

export class SchemaGenerator {
  /**
   * Generate SQLite schema from extracted test metadata
   */
  generateSchema(metadata: TestProjectMetadata): string {
    const statements: string[] = [];

    // Test Scenarios table
    statements.push(`
      CREATE TABLE IF NOT EXISTS test_scenarios (
        scenario_id TEXT PRIMARY KEY,
        scenario_name TEXT NOT NULL,
        segment_name TEXT NOT NULL,
        csv_source_file TEXT NOT NULL,
        data_row_id INTEGER,
        age_range TEXT,
        state_code TEXT,
        product_type TEXT,
        test_description TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
      );
    `);

    // Automated Test Steps table
    statements.push(`
      CREATE TABLE IF NOT EXISTS automated_test_steps (
        step_id TEXT PRIMARY KEY,
        scenario_id TEXT NOT NULL,
        step_order INTEGER NOT NULL,
        step_action TEXT NOT NULL,
        step_element TEXT,
        step_value TEXT,
        step_type TEXT CHECK(step_type IN ('click', 'input', 'verify', 'navigate', 'wait', 'screenshot')),
        element_selector TEXT,
        selector_type TEXT CHECK(selector_type IN ('xpath', 'css', 'id', 'class', 'name', 'tag')),
        expected_result TEXT,
        test_data_reference TEXT,
        FOREIGN KEY (scenario_id) REFERENCES test_scenarios(scenario_id) ON DELETE CASCADE
      );
    `);

    // Test Data Rows table
    statements.push(`
      CREATE TABLE IF NOT EXISTS test_data_rows (
        row_id TEXT PRIMARY KEY,
        scenario_id TEXT NOT NULL,
        csv_file TEXT NOT NULL,
        row_number INTEGER NOT NULL,
        data_values TEXT,
        segment_identifier TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (scenario_id) REFERENCES test_scenarios(scenario_id) ON DELETE CASCADE
      );
    `);

    // Workflow Correlation table
    statements.push(`
      CREATE TABLE IF NOT EXISTS workflow_correlation (
        correlation_id TEXT PRIMARY KEY,
        spreadsheet_scenario_id TEXT NOT NULL,
        spreadsheet_csv_file TEXT,
        spreadsheet_row_range TEXT,
        segment_identifier TEXT,
        associated_test_files TEXT,
        automated_step_count INTEGER,
        metadata_json TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (spreadsheet_scenario_id) REFERENCES test_scenarios(scenario_id) ON DELETE CASCADE
      );
    `);

    // Test File Metadata table
    statements.push(`
      CREATE TABLE IF NOT EXISTS test_file_metadata (
        file_id TEXT PRIMARY KEY,
        file_path TEXT NOT NULL UNIQUE,
        file_type TEXT CHECK(file_type IN ('feature', 'step_definition', 'page_object', 'test_data', 'config')),
        file_size INTEGER,
        file_hash TEXT NOT NULL,
        parsed_elements TEXT,
        last_scanned TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
      );
    `);

    // Change Detection History table
    statements.push(`
      CREATE TABLE IF NOT EXISTS test_file_changes (
        change_id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_id TEXT NOT NULL,
        old_hash TEXT,
        new_hash TEXT,
        change_type TEXT CHECK(change_type IN ('created', 'modified', 'deleted')),
        detected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        requires_schema_update INTEGER DEFAULT 0,
        FOREIGN KEY (file_id) REFERENCES test_file_metadata(file_id) ON DELETE CASCADE
      );
    `);

    // Indexes for performance
    statements.push('CREATE INDEX IF NOT EXISTS idx_scenario_segment ON test_scenarios(segment_name);');
    statements.push('CREATE INDEX IF NOT EXISTS idx_step_scenario ON automated_test_steps(scenario_id);');
    statements.push('CREATE INDEX IF NOT EXISTS idx_data_row_scenario ON test_data_rows(scenario_id);');
    statements.push('CREATE INDEX IF NOT EXISTS idx_correlation_scenario ON workflow_correlation(spreadsheet_scenario_id);');

    return statements.join('\n');
  }
}

// ============================================================================
// Main Extractor Orchestrator
// ============================================================================

export class TestProjectMetadataExtractor {
  private changeDetector: ChangeDetector;
  private scanner: DirectoryScanner;
  private parser: TestFileParser;
  private correlationEngine: CorrelationEngine;
  private schemaGenerator: SchemaGenerator;

  constructor() {
    this.changeDetector = new ChangeDetector();
    this.scanner = new DirectoryScanner(this.changeDetector);
    this.parser = new TestFileParser();
    this.correlationEngine = new CorrelationEngine();
    this.schemaGenerator = new SchemaGenerator();
  }

  /**
   * Extract all metadata from test project
   */
  async extractMetadata(
    testProjectPath: string,
    testPlanPath?: string,
    fileTypesToScan?: string[]
  ): Promise<TestProjectMetadata> {
    console.log(`Starting metadata extraction from ${testProjectPath}...`);

    // Step 1: Scan directory structure
    const fileMetadata = await this.scanner.scanTestDirectory(testProjectPath, fileTypesToScan);
    console.log(`Found ${fileMetadata.length} test files`);

    // Step 2: Parse files
    const scenarios: TestScenario[] = [];
    const steps: TestStep[] = [];
    const dataRows: TestDataRow[] = [];

    for (const file of fileMetadata) {
      try {
        const content = await readFile(file.filePath, 'utf-8');

        if (file.fileType === 'feature') {
          const { scenarios: parsedScenarios, steps: parsedSteps } = this.parser.parseFeatureFile(content, file.filePath);
          scenarios.push(...parsedScenarios as TestScenario[]);
          steps.push(...parsedSteps as TestStep[]);
        } else if (file.fileType === 'test_data') {
          const parsedRows = this.parser.parseCsvFile(content, file.filePath);
          dataRows.push(...parsedRows);
        } else if (file.fileType === 'step_definition') {
          const { extractedSteps } = this.parser.parseStepDefinitionFile(content);
          // Integrate step definitions into steps
        } else if (file.fileType === 'page_object') {
          const { pageObjects } = this.parser.parsePageObjectFile(content, file.filePath);
          // Integrate page objects into steps
        }
      } catch (error) {
        console.error(`Error parsing ${file.filePath}:`, error);
      }
    }

    // Step 3: Correlate scenarios with data
    const correlations = this.correlationEngine.correlateScenarios(scenarios, steps, dataRows);

    console.log(`Extracted ${scenarios.length} scenarios, ${steps.length} steps, ${dataRows.length} data rows`);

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
   * Get schema SQL for database initialization
   */
  getSchemaSQL(metadata: TestProjectMetadata): string {
    return this.schemaGenerator.generateSchema(metadata);
  }

  /**
   * Store extracted metadata in database
   */
  async storeMetadata(db: WorkflowDatabase, metadata: TestProjectMetadata): Promise<void> {
    // Insert scenarios
    for (const scenario of metadata.scenarios) {
      await db.run(`
        INSERT OR REPLACE INTO test_scenarios
        (scenario_id, scenario_name, segment_name, csv_source_file, data_row_id, age_range, state_code, product_type, test_description)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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
      ]);
    }

    // Insert steps
    for (const step of metadata.steps) {
      await db.run(`
        INSERT OR REPLACE INTO automated_test_steps
        (step_id, scenario_id, step_order, step_action, step_element, step_value, step_type, element_selector, selector_type, expected_result, test_data_reference)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
      `, [
        step.stepId,
        step.scenarioId,
        step.stepOrder,
        step.stepAction,
        step.stepElement,
        step.stepValue,
        step.stepType,
        step.elementSelector,
        step.selectorType,
        step.expectedResult,
        step.testDataReference
      ]);
    }

    // Insert data rows
    for (const row of metadata.dataRows) {
      await db.run(`
        INSERT OR REPLACE INTO test_data_rows
        (row_id, scenario_id, csv_file, row_number, data_values, segment_identifier)
        VALUES (?, ?, ?, ?, ?, ?)
      `, [
        row.rowId,
        row.scenarioId,
        row.csvFile,
        row.rowNumber,
        JSON.stringify(row.dataValues),
        row.segmentIdentifier
      ]);
    }

    // Insert correlations
    for (const correlation of metadata.correlations) {
      await db.run(`
        INSERT OR REPLACE INTO workflow_correlation
        (correlation_id, spreadsheet_scenario_id, spreadsheet_csv_file, spreadsheet_row_range, segment_identifier, associated_test_files, automated_step_count, metadata_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
      `, [
        correlation.correlationId,
        correlation.spreadsheetScenarioId,
        correlation.spreadsheetCsvFile,
        correlation.spreadsheetRowRange,
        correlation.segmentIdentifier,
        JSON.stringify(correlation.associatedTestFiles),
        correlation.automatedStepCount,
        JSON.stringify(correlation.metadataJson)
      ]);
    }
  }
}
