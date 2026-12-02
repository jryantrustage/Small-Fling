import { readdir, readFile, stat } from 'node:fs/promises';
import path from 'node:path';
import type { ProcessTraceEvent } from './types.js';
import type { WorkflowDatabase } from './database.js';
import type { QueryTable } from './sqlite-query.js';
import { quoteIdentifier } from './sqlite-identifiers.js';
import { loadWorkbookSync } from './workbook-cache.js';
import {
  coerceCsvValue,
  extractFolderRecords,
  extractQualiframePayload,
  extractRowAttributes,
  inferColumnSchemas,
  isQualiframeData,
  qualiframeToQueryTables,
  toQualiframeTableName,
  type InferredSqlType,
  type NormalizedQualiframeCSV,
  type QualiframeColumnSchema,
  type QualiframeFolderRecord,
} from './workflow-values.js';

export {
  coerceCsvValue,
  extractFolderRecords,
  extractQualiframePayload,
  inferColumnSchemas,
  isQualiframeData,
  qualiframeToQueryTables,
  toQualiframeTableName,
  type InferredSqlType,
  type NormalizedQualiframeCSV,
  type QualiframeColumnSchema,
  type QualiframeFolderRecord,
};

/**
 * Simple CSV parser that converts CSV string to array of objects
 * Handles quoted fields and escaped quotes
 */
function parseCSV(csvContent: string): { columns: string[]; rows: Record<string, unknown>[] } {
  const lines = csvContent.split(/\r?\n/).filter(line => line.trim());
  if (lines.length === 0) return { columns: [], rows: [] };

  // Parse header (first row creates the column names)
  const rawColumns = parseCSVLine(lines[0]);
  const seenHeaders = new Map<string, number>();
  const columns = rawColumns.map((col, idx) => {
    const base = col.trim() || `Column_${idx + 1}`;
    const count = (seenHeaders.get(base) ?? 0) + 1;
    seenHeaders.set(base, count);
    return count === 1 ? base : `${base}_${count}`;
  });

  // Parse data rows
  const rows: Record<string, unknown>[] = [];
  for (let i = 1; i < lines.length; i += 1) {
    const values = parseCSVLine(lines[i]);
    const row: Record<string, unknown> = {};
    for (let j = 0; j < columns.length; j += 1) {
      row[columns[j]] = values[j] ?? '';
    }
    rows.push(row);
  }

  return { columns, rows };
}

/**
 * Parse a single CSV line, handling quoted fields
 */
function parseCSVLine(line: string): string[] {
  const fields: string[] = [];
  let currentField = '';
  let inQuotes = false;

  for (let i = 0; i < line.length; i += 1) {
    const char = line[i];
    const nextChar = line[i + 1];

    if (char === '"') {
      if (inQuotes && nextChar === '"') {
        currentField += '"';
        i += 1; // Skip next quote
      } else {
        inQuotes = !inQuotes;
      }
    } else if (char === ',' && !inQuotes) {
      fields.push(currentField.trim());
      currentField = '';
    } else {
      currentField += char;
    }
  }

  fields.push(currentField.trim());
  return fields;
}

export interface QualiframeCSVFile {
  relativePath: string;
  folderPath: string;
  fileName: string;
  tableName: string;
  absolutePath: string;
  rows: Record<string, unknown>[];
  columnCount: number;
  rowCount: number;
  columns: string[];
  columnSchemas: QualiframeColumnSchema[];
}

export interface QualiframeDirectoryStructure {
  rootPath: string;
  csvFiles: QualiframeCSVFile[];
  folderHierarchy: Record<string, unknown>;
  totalFiles: number;
  totalRows: number;
  scanTimestamp: string;
}

export interface QualiframeJSONSchema {
  version: '1.0';
  metadata: {
    source: string;
    scanTimestamp: string;
    totalFiles: number;
    totalRows: number;
    folders?: QualiframeFolderRecord[];
    tables?: Array<{
      tableName: string;
      fileName: string;
      relativePath: string;
      folderPath: string;
      rowCount: number;
      columnCount: number;
      columnSchemas: QualiframeColumnSchema[];
    }>;
  };
  structure: Record<string, unknown>;
}

/**
 * Recursively scans a directory for all CSV files
 * @param rootPath Root directory to scan
 * @param onTrace Optional callback for trace events
 * @returns Array of CSV file metadata and contents
 */
export async function scanDirectoryForCSV(
  rootPath: string,
  onTrace?: (event: ProcessTraceEvent) => void
): Promise<QualiframeCSVFile[]> {
  const csvFiles: QualiframeCSVFile[] = [];
  const usedTableNames = new Set<string>();

  async function traverse(currentPath: string, baseRelativePath: string = ''): Promise<void> {
    try {
      const entries = await readdir(currentPath, { withFileTypes: true });

      for (const entry of entries) {
        const fullPath = path.join(currentPath, entry.name);
        const relativePath = path.join(baseRelativePath, entry.name);

        if (entry.isDirectory()) {
          onTrace?.({
            timestamp: new Date().toISOString(),
            nodeName: 'qualiframe-scanner',
            level: 'low',
            message: `Scanning directory: ${relativePath}`,
            details: { path: relativePath },
          });
          await traverse(fullPath, relativePath);
        } else if (entry.isFile() && entry.name.toLowerCase().endsWith('.csv')) {
          onTrace?.({
            timestamp: new Date().toISOString(),
            nodeName: 'qualiframe-scanner',
            level: 'low',
            message: `Found CSV file: ${entry.name}`,
            details: { path: relativePath },
          });

          try {
            const csvContent = await readFile(fullPath, 'utf-8');
            const parsed = parseCSV(csvContent);
            const columns = parsed.columns;
            const columnSchemas = inferColumnSchemas(columns, parsed.rows);
            const typedRows = parsed.rows.map(row => {
              const coerced: Record<string, unknown> = {};
              for (const schema of columnSchemas) {
                coerced[schema.name] = coerceCsvValue(row[schema.name], schema.sqlType);
              }
              return coerced;
            });

            const normalizedRel = relativePath.replace(/\\/g, '/');
            const lastSlash = normalizedRel.lastIndexOf('/');
            const folderPath = lastSlash >= 0 ? normalizedRel.slice(0, lastSlash) : '.';
            const tableName = toQualiframeTableName(normalizedRel, usedTableNames);

            csvFiles.push({
              relativePath,
              folderPath,
              fileName: entry.name,
              tableName,
              absolutePath: fullPath,
              rows: typedRows,
              columnCount: columns.length,
              rowCount: typedRows.length,
              columns,
              columnSchemas,
            });

            onTrace?.({
              timestamp: new Date().toISOString(),
              nodeName: 'qualiframe-scanner',
              level: 'low',
              message: `Parsed CSV: ${entry.name} (${typedRows.length} rows, ${columns.length} columns) -> table ${tableName}`,
              details: { columns, columnSchemas, tableName, rowCount: typedRows.length, columnCount: columns.length },
            });
          } catch (error) {
            onTrace?.({
              timestamp: new Date().toISOString(),
              nodeName: 'qualiframe-scanner',
              level: 'high',
              message: `Failed to parse CSV: ${entry.name}`,
              details: { error: error instanceof Error ? error.message : String(error) },
            });
          }
        }
      }
    } catch (error) {
      onTrace?.({
        timestamp: new Date().toISOString(),
        nodeName: 'qualiframe-scanner',
        level: 'high',
        message: `Failed to read directory: ${currentPath}`,
        details: { error: error instanceof Error ? error.message : String(error) },
      });
    }
  }

  await traverse(rootPath);
  return csvFiles;
}

/**
 * Builds hierarchical folder structure from CSV files
 * @param csvFiles Array of CSV file metadata
 * @returns Hierarchical structure object
 */
export function buildFolderHierarchy(csvFiles: QualiframeCSVFile[]): Record<string, unknown> {
  const hierarchy: Record<string, unknown> = {};

  for (const csvFile of csvFiles) {
    const pathParts = csvFile.relativePath.split(/[\\/]/);
    let current = hierarchy;

    // Navigate/create folder structure
    for (let i = 0; i < pathParts.length - 1; i += 1) {
      const part = pathParts[i];
      if (!(part in current)) {
        current[part] = {};
      }
      current = current[part] as Record<string, unknown>;
    }

    // Add CSV file reference
    const fileName = pathParts[pathParts.length - 1];
    const cleanFileName = fileName.replace(/\.csv$/i, '');

    current[cleanFileName] = {
      _meta: {
        type: 'csv',
        fileName: csvFile.fileName,
        relativePath: csvFile.relativePath.replace(/\\/g, '/'),
        folderPath: csvFile.folderPath,
        tableName: csvFile.tableName,
        columns: csvFile.columns,
        columnSchemas: csvFile.columnSchemas,
        rowCount: csvFile.rowCount,
        columnCount: csvFile.columnCount,
      },
      _data: csvFile.rows,
    };
  }

  return hierarchy;
}

/**
 * Generates a dynamic JSON schema from directory structure and CSV contents
 * @param csvFiles Array of CSV file metadata
 * @param rootPath Root directory path
 * @returns Complete JSON schema with hierarchical structure and data
 */
export function generateJSONSchema(csvFiles: QualiframeCSVFile[], rootPath: string): QualiframeJSONSchema {
  const folderHierarchy = buildFolderHierarchy(csvFiles);
  const folders = extractFolderRecords(csvFiles, rootPath);
  const totalRows = csvFiles.reduce((sum, file) => sum + file.rowCount, 0);

  const schema: QualiframeJSONSchema = {
    version: '1.0',
    metadata: {
      source: rootPath,
      scanTimestamp: new Date().toISOString(),
      totalFiles: csvFiles.length,
      totalRows,
      folders,
      tables: csvFiles.map(file => ({
        tableName: file.tableName,
        fileName: file.fileName,
        relativePath: file.relativePath.replace(/\\/g, '/'),
        folderPath: file.folderPath,
        rowCount: file.rowCount,
        columnCount: file.columnCount,
        columnSchemas: file.columnSchemas,
      })),
    },
    structure: folderHierarchy,
  };

  return schema;
}

/**
 * Validates a directory path and checks if it exists
 * @param dirPath Directory path to validate
 * @returns True if path exists and is a directory
 */
export async function validateDirectoryPath(dirPath: string): Promise<boolean> {
  try {
    const stats = await stat(dirPath);
    return stats.isDirectory();
  } catch {
    return false;
  }
}

/**
 * Performs full scan and schema generation in one call
 * @param rootPath Root directory to scan
 * @param onTrace Optional callback for trace events
 * @returns Complete directory structure with JSON schema
 */
export async function scanAndGenerateSchema(
  rootPath: string,
  onTrace?: (event: ProcessTraceEvent) => void
): Promise<QualiframeDirectoryStructure & { jsonSchema: QualiframeJSONSchema }> {
  onTrace?.({
    timestamp: new Date().toISOString(),
    nodeName: 'qualiframe-scanner',
    level: 'low',
    message: `Starting Qualiframe directory scan for: ${rootPath}`,
    details: { rootPath },
  });

  // Validate directory path
  const isValid = await validateDirectoryPath(rootPath);
  if (!isValid) {
    throw new Error(`Invalid directory path: ${rootPath}`);
  }

  // Scan directory for CSV files
  const csvFiles = await scanDirectoryForCSV(rootPath, onTrace);

  onTrace?.({
    timestamp: new Date().toISOString(),
    nodeName: 'qualiframe-scanner',
    level: 'low',
    message: `Scan complete. Found ${csvFiles.length} CSV files`,
    details: { csvFileCount: csvFiles.length, totalRows: csvFiles.reduce((sum, f) => sum + f.rowCount, 0) },
  });

  // Build folder hierarchy
  const folderHierarchy = buildFolderHierarchy(csvFiles);

  // Generate JSON schema
  const jsonSchema = generateJSONSchema(csvFiles, rootPath);

  const totalRows = csvFiles.reduce((sum, file) => sum + file.rowCount, 0);

  return {
    rootPath,
    csvFiles,
    folderHierarchy,
    totalFiles: csvFiles.length,
    totalRows,
    scanTimestamp: new Date().toISOString(),
    jsonSchema,
  };
}

interface ExcelScenarioRow {
  scenarioRowId: number;
  worksheetName: string;
  sourceRow: number;
  product: string;
  channel: string;
  state: string;
  ageRange: string;
  scenarioText: string;
}

async function loadExcelTestScenariosForCorrelation(database: WorkflowDatabase): Promise<ExcelScenarioRow[]> {
  // 1. Check current workflow database workbook_rows
  const parseWorkbookRows = (rows: Array<{ worksheet_name: string; source_row: number; cells_json: string }>): ExcelScenarioRow[] => {
    const result: ExcelScenarioRow[] = [];
    for (const row of rows) {
      if (row.source_row <= 1) continue; // Skip header row
      try {
        const cells = JSON.parse(row.cells_json) as Array<{ column: number; value: unknown }>;
        const byCol = new Map(cells.map(c => [c.column, c.value == null ? '' : String(c.value).trim()]));
        const product = byCol.get(1) ?? '';
        const channel = byCol.get(2) ?? '';
        const state = byCol.get(3) ?? '';
        const ageRange = byCol.get(4) ?? '';
        const scenarioText = byCol.get(5) ?? byCol.get(1) ?? '';
        if (!scenarioText) continue;
        result.push({
          scenarioRowId: result.length + 1,
          worksheetName: row.worksheet_name,
          sourceRow: row.source_row,
          product,
          channel,
          state,
          ageRange,
          scenarioText,
        });
      } catch {
        // skip malformed
      }
    }
    return result;
  };

  try {
    const latestRun = await database.get<{ run_id: number }>(
      "SELECT MAX(run_id) AS run_id FROM main.workbook_rows WHERE worksheet_name = 'Test Scenarios'"
    );
    if (latestRun?.run_id) {
      const localRows = await database.all<{ worksheet_name: string; source_row: number; cells_json: string }>(
        "SELECT worksheet_name, source_row, cells_json FROM main.workbook_rows WHERE run_id = ? AND worksheet_name = 'Test Scenarios' ORDER BY source_row ASC",
        [latestRun.run_id]
      );
      const parsed = parseWorkbookRows(localRows);
      if (parsed.length > 0) return parsed;
    }
  } catch {
    // ignore
  }

  // 2. Check attached main_workflow.workbook_rows if available
  try {
    const mainLatest = await database.get<{ run_id: number }>(
      "SELECT MAX(run_id) AS run_id FROM main_workflow.workbook_rows WHERE worksheet_name = 'Test Scenarios'"
    );
    if (mainLatest?.run_id) {
      const mainRows = await database.all<{ worksheet_name: string; source_row: number; cells_json: string }>(
        "SELECT worksheet_name, source_row, cells_json FROM main_workflow.workbook_rows WHERE run_id = ? AND worksheet_name = 'Test Scenarios' ORDER BY source_row ASC",
        [mainLatest.run_id]
      );
      const parsed = parseWorkbookRows(mainRows);
      if (parsed.length > 0) return parsed;
    }
  } catch {
    // main_workflow may not be attached in :memory: tests
  }

  // 3. Fallback to input/State Requirements for FICUS eApp.xlsx if present on disk
  try {
    const defaultExcel = path.resolve(process.cwd(), 'input', 'State Requirements for FICUS eApp.xlsx');
    const wb = loadWorkbookSync(defaultExcel);
    const sheet = wb.worksheets.find(s => s.name === 'Test Scenarios') ?? wb.worksheets[0];
    if (sheet) {
      const result: ExcelScenarioRow[] = [];
      for (const row of sheet.rows) {
        if (row.row <= 1) continue;
        const byCol = new Map(row.cells.map(c => [c.column, c.value == null ? '' : String(c.value).trim()]));
        const product = byCol.get(1) ?? '';
        const channel = byCol.get(2) ?? '';
        const state = byCol.get(3) ?? '';
        const ageRange = byCol.get(4) ?? '';
        const scenarioText = byCol.get(5) ?? '';
        if (!scenarioText) continue;
        result.push({
          scenarioRowId: result.length + 1,
          worksheetName: sheet.name,
          sourceRow: row.row,
          product,
          channel,
          state,
          ageRange,
          scenarioText,
        });
      }
      if (result.length > 0) return result;
    }
  } catch {
    // ignore if file doesn't exist in test env
  }

  return [];
}

interface PersistedCsvRowCandidate {
  csvRowUid: string;
  fileId: number;
  folderId: number;
  folderPath: string;
  fileName: string;
  tableName: string;
  rowNumber: number;
  scenarioName: string;
  flowName: string;
  productCode: string;
  stateCode: string;
  applicantDob: string;
  stepAction: string;
  stepDescription: string;
  rowSummary: string;
  searchHaystack: string;
}

function correlateScenarioToCsvRows(
  excel: ExcelScenarioRow,
  candidates: PersistedCsvRowCandidate[]
): Array<{ candidate: PersistedCsvRowCandidate; basis: string; score: number }> {
  const textLower = excel.scenarioText.toLowerCase();
  const stateTokens = excel.state
    .split(/[,/\s]+/)
    .map(s => s.trim().toUpperCase())
    .filter(s => /^[A-Z]{2}$/.test(s));
  const prodUpper = excel.product.toUpperCase();

  // Extract domain concept rules
  const concepts: Array<{ name: string; test: boolean; pattern: RegExp }> = [
    { name: 'Cancel Application', test: /cancel/i.test(textLower), pattern: /cancel/i },
    { name: 'Coverage Amount', test: /coverage|amount|\$\d/i.test(textLower), pattern: /coverage|maximum coverage|startapp/i },
    { name: 'HIV / State Health Question', test: /hiv|aids/i.test(textLower), pattern: /hiv|fl_state|fl state health|health_quest/i },
    { name: 'Health Questions & Medical Decline', test: /health question|declined|muscular|schizophrenia|suicide|heart|cardiovascular|diabetes|brain|epilepsy|stroke|cancer|tumor|kidney|liver|lung|alcohol|drug/i.test(textLower), pattern: /health|decline|siterm/i },
    { name: 'Tobacco / Nicotine', test: /tobacco|nicotine|smok/i.test(textLower), pattern: /tobacco/i },
    { name: 'Beneficiary', test: /beneficiar/i.test(textLower), pattern: /beneficiar/i },
    { name: 'Payment / Routing / Credit Card', test: /payment|routing|bank|credit card|draft|billing/i.test(textLower), pattern: /payment|routing|credit card|bank/i },
    { name: 'Secondary Addressee / Mailing / Zip', test: /secondary addressee|mailing|zip|address/i.test(textLower), pattern: /secondary|addressee|mailing|zip|address/i },
    { name: 'Authorization / Review & Submit / Voice Signature', test: /voice signature|authorization|access code|recording|save & close|save & continue|review/i.test(textLower), pattern: /review|startapp|create app|launch app|approved|detailslocked/i },
  ];

  const activeConcepts = concepts.filter(c => c.test);
  const words = [...new Set(textLower.split(/[^a-z0-9]+/).filter(w => w.length >= 4 && !['when', 'that', 'this', 'with', 'from', 'have', 'following', 'displayed', 'clicking', 'application', 'agent', 'applicant'].includes(w)))];

  const scored: Array<{ candidate: PersistedCsvRowCandidate; basis: string; score: number }> = [];

  for (const cand of candidates) {
    let score = 0;
    const reasons: string[] = [];

    // 1. Concept match
    for (const concept of activeConcepts) {
      if (concept.pattern.test(cand.searchHaystack)) {
        score += 35;
        reasons.push(concept.name);
      }
    }

    // 2. State match
    if (stateTokens.length > 0 && cand.stateCode) {
      if (stateTokens.includes(cand.stateCode.toUpperCase())) {
        score += 30;
        reasons.push(`State(${cand.stateCode})`);
      }
    }

    // 3. Product family match
    if (cand.productCode) {
      const candProd = cand.productCode.toUpperCase();
      if (
        (prodUpper.includes('TAWL') && candProd.includes('TAWL')) ||
        (prodUpper.includes('GAWL') && candProd.includes('GAWL')) ||
        ((prodUpper.includes('SITERM') || prodUpper.includes('TERM')) && candProd.includes('SITERM'))
      ) {
        score += 20;
        reasons.push(`Product(${cand.productCode})`);
      }
    }

    // 4. Keyword overlap
    const matchedWords = words.filter(w => cand.searchHaystack.includes(w));
    if (matchedWords.length > 0) {
      score += Math.min(25, matchedWords.length * 8);
      reasons.push(`Keywords(${matchedWords.slice(0, 3).join(',')})`);
    }

    if (score >= 30) {
      scored.push({
        candidate: cand,
        basis: reasons.join(' + ') || 'Attribute Match',
        score,
      });
    }
  }

  // Sort by score descending, then diversify across distinct CSV tables so 1 scenario maps to multiple CSV tables/rows
  scored.sort((a, b) => b.score - a.score || a.candidate.tableName.localeCompare(b.candidate.tableName) || a.candidate.rowNumber - b.candidate.rowNumber);

  const selected: Array<{ candidate: PersistedCsvRowCandidate; basis: string; score: number }> = [];
  const perTableCount = new Map<string, number>();
  for (const item of scored) {
    const countForTable = perTableCount.get(item.candidate.tableName) ?? 0;
    if (countForTable >= 3) continue; // Keep up to 3 rows per CSV table per scenario
    selected.push(item);
    perTableCount.set(item.candidate.tableName, countForTable + 1);
    if (selected.length >= 8) break; // Up to 8 correlated CSV rows per Excel scenario
  }

  // If no high-threshold match was found, link the primary StartApp row for that product so every scenario has at least 1 correlation
  if (selected.length === 0 && candidates.length > 0) {
    const fallback = candidates.find(c => c.fileName.toLowerCase() === 'startapp.csv' && (prodUpper.includes('TAWL') ? c.productCode.includes('TAWL') : true)) ?? candidates[0];
    selected.push({
      candidate: fallback,
      basis: 'Default Product Launch Row',
      score: 15,
    });
  }

  return selected;
}

/**
 * Persists a Qualiframe JSON schema into relational SQLite tables with Primary/Foreign keys:
 * - qualiframe_folders (hierarchical self-referencing folder table)
 * - qualiframe_csv_files (CSV file metadata linked to parent folder_id)
 * - Dynamic per-CSV child tables (qf_*) with inferred column types and FK to file_id & folder_id
 * - qualiframe_csv_rows (unified cross-table CSV row catalog)
 * - excel_test_scenarios & scenario_csv_correlations (1-to-many Excel Test Scenario -> CSV rows across tables)
 */
export async function persistQualiframeRelationalTables(
  database: WorkflowDatabase,
  runId: number,
  data: unknown
): Promise<void> {
  if (!isQualiframeData(data)) return;
  const { folders, csvFiles } = extractQualiframePayload(data);
  if (csvFiles.length === 0 && folders.length === 0) return;

  // Drop existing dynamic qf_* tables and dependent tables in reverse FK order so re-runs are idempotent.
  // Include any table in main.sqlite_schema that references qualiframe_* tables so no child FK remains during DROP.
  const existingCsvTables = await database.all<{ name: string }>(
    `SELECT name FROM main.sqlite_schema
     WHERE type = 'table'
       AND name NOT LIKE 'sqlite_%'
       AND (
         name LIKE 'qf_%'
         OR sql LIKE '%qualiframe_csv_files%'
         OR sql LIKE '%qualiframe_folders%'
       )
       AND name NOT IN ('qualiframe_folders', 'qualiframe_csv_files', 'qualiframe_csv_rows', 'excel_test_scenarios', 'scenario_csv_correlations')`
  );
  await database.exec('PRAGMA defer_foreign_keys = ON;');
  await database.exec('DROP TABLE IF EXISTS main.scenario_csv_correlations;');
  await database.exec('DROP TABLE IF EXISTS main.excel_test_scenarios;');
  await database.exec('DROP TABLE IF EXISTS main.qualiframe_csv_rows;');
  for (const tbl of existingCsvTables) {
    await database.exec(`DROP TABLE IF EXISTS main.${quoteIdentifier(tbl.name)};`);
  }
  await database.exec('DROP TABLE IF EXISTS main.qualiframe_csv_files;');
  await database.exec('DROP TABLE IF EXISTS main.qualiframe_folders;');

  // 1. Create hierarchical folders table (self-referencing PK/FK)
  await database.exec(`
    CREATE TABLE main.qualiframe_folders (
      folder_id INTEGER PRIMARY KEY AUTOINCREMENT,
      run_id INTEGER NOT NULL REFERENCES workflow_runs(id),
      parent_folder_id INTEGER REFERENCES qualiframe_folders(folder_id) ON DELETE CASCADE,
      folder_name TEXT NOT NULL,
      relative_path TEXT NOT NULL UNIQUE,
      depth INTEGER NOT NULL
    );
  `);

  // 2. Create CSV files table (FK -> qualiframe_folders)
  await database.exec(`
    CREATE TABLE main.qualiframe_csv_files (
      file_id INTEGER PRIMARY KEY AUTOINCREMENT,
      run_id INTEGER NOT NULL REFERENCES workflow_runs(id),
      folder_id INTEGER NOT NULL REFERENCES qualiframe_folders(folder_id) ON DELETE CASCADE,
      file_name TEXT NOT NULL,
      relative_path TEXT NOT NULL UNIQUE,
      table_name TEXT NOT NULL UNIQUE,
      row_count INTEGER NOT NULL,
      column_count INTEGER NOT NULL,
      columns_json TEXT NOT NULL
    );
  `);

  // 3. Create unified CSV rows table (FK -> qualiframe_csv_files & qualiframe_folders)
  await database.exec(`
    CREATE TABLE main.qualiframe_csv_rows (
      csv_row_uid TEXT PRIMARY KEY,
      run_id INTEGER NOT NULL REFERENCES workflow_runs(id),
      file_id INTEGER NOT NULL REFERENCES qualiframe_csv_files(file_id) ON DELETE CASCADE,
      folder_id INTEGER NOT NULL REFERENCES qualiframe_folders(folder_id) ON DELETE CASCADE,
      folder_path TEXT NOT NULL,
      file_name TEXT NOT NULL,
      table_name TEXT NOT NULL,
      row_number INTEGER NOT NULL,
      scenario_name TEXT,
      flow_name TEXT,
      product_code TEXT,
      state_code TEXT,
      applicant_dob TEXT,
      step_action TEXT,
      step_description TEXT,
      row_summary TEXT NOT NULL,
      row_data_json TEXT NOT NULL
    );
  `);

  // Insert folders in topological depth order so parent_folder_id is always resolved
  const folderIdByPath = new Map<string, number>();
  for (const folder of folders) {
    const parentId = folder.parentFolderPath ? (folderIdByPath.get(folder.parentFolderPath) ?? null) : null;
    const folderId = await database.run(
      'INSERT INTO main.qualiframe_folders (run_id, parent_folder_id, folder_name, relative_path, depth) VALUES (?, ?, ?, ?, ?)',
      [runId, parentId, folder.folderName, folder.folderPath, folder.depth]
    );
    folderIdByPath.set(folder.folderPath, folderId);
  }

  const allCandidates: PersistedCsvRowCandidate[] = [];

  // Insert CSV file records, create dynamic per-CSV child tables with inferred types, and insert rows
  for (const file of csvFiles) {
    const folderId = folderIdByPath.get(file.folderPath) ?? folderIdByPath.get('.')!;
    const fileId = await database.run(
      'INSERT INTO main.qualiframe_csv_files (run_id, folder_id, file_name, relative_path, table_name, row_count, column_count, columns_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
      [
        runId,
        folderId,
        file.fileName,
        file.relativePath,
        file.tableName,
        file.rows.length,
        file.columns.length,
        JSON.stringify(file.columnSchemas),
      ]
    );

    const colDefs = file.columnSchemas.map(
      col => `${quoteIdentifier(col.sqlColumn)} ${col.sqlType}${col.nullable ? '' : ' NOT NULL'}`
    );
    const createTableSql = `
      DROP TABLE IF EXISTS main.${quoteIdentifier(file.tableName)};
      CREATE TABLE main.${quoteIdentifier(file.tableName)} (
        row_id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_id INTEGER NOT NULL REFERENCES qualiframe_csv_files(file_id) ON DELETE CASCADE,
        folder_id INTEGER NOT NULL REFERENCES qualiframe_folders(folder_id) ON DELETE CASCADE,
        row_number INTEGER NOT NULL${colDefs.length ? `,\n        ${colDefs.join(',\n        ')}` : ''}
      );
    `;
    await database.exec(createTableSql);

    const colIdents = file.columnSchemas.map(c => quoteIdentifier(c.sqlColumn));
    const placeholders = ['?', '?', '?', ...file.columnSchemas.map(() => '?')].join(', ');
    const insertChildSql = `INSERT INTO main.${quoteIdentifier(file.tableName)} (file_id, folder_id, row_number${colIdents.length ? `, ${colIdents.join(', ')}` : ''}) VALUES (${placeholders})`;

    for (let i = 0; i < file.rows.length; i += 1) {
      const row = file.rows[i];
      const rowNumber = i + 1;
      const values = file.columnSchemas.map(c => {
        const v = row[c.name];
        return v === undefined ? null : v;
      });
      await database.run(insertChildSql, [fileId, folderId, rowNumber, ...values]);

      const attrs = extractRowAttributes(row, file);
      const csvRowUid = `${file.tableName}:${rowNumber}`;
      await database.run(
        `INSERT INTO main.qualiframe_csv_rows (
          csv_row_uid, run_id, file_id, folder_id, folder_path, file_name, table_name, row_number,
          scenario_name, flow_name, product_code, state_code, applicant_dob, step_action, step_description, row_summary, row_data_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
        [
          csvRowUid,
          runId,
          fileId,
          folderId,
          file.folderPath,
          file.fileName,
          file.tableName,
          rowNumber,
          attrs.scenarioName || null,
          attrs.flowName || null,
          attrs.productCode || null,
          attrs.stateCode || null,
          attrs.applicantDob || null,
          attrs.stepAction || null,
          attrs.stepDescription || null,
          attrs.rowSummary,
          JSON.stringify(row),
        ]
      );

      allCandidates.push({
        csvRowUid,
        fileId,
        folderId,
        folderPath: file.folderPath,
        fileName: file.fileName,
        tableName: file.tableName,
        rowNumber,
        scenarioName: attrs.scenarioName,
        flowName: attrs.flowName,
        productCode: attrs.productCode,
        stateCode: attrs.stateCode,
        applicantDob: attrs.applicantDob,
        stepAction: attrs.stepAction,
        stepDescription: attrs.stepDescription,
        rowSummary: attrs.rowSummary,
        searchHaystack: `${file.folderPath} ${file.fileName} ${attrs.scenarioName} ${attrs.flowName} ${attrs.productCode} ${attrs.stateCode} ${attrs.stepAction} ${attrs.stepDescription} ${attrs.rowSummary}`.toLowerCase(),
      });
    }
  }

  // 4. Create Excel Test Scenarios & 1-to-Many Scenario -> CSV Correlations tables
  await database.exec(`
    CREATE TABLE main.excel_test_scenarios (
      scenario_row_id INTEGER PRIMARY KEY,
      run_id INTEGER NOT NULL REFERENCES workflow_runs(id),
      worksheet_name TEXT NOT NULL,
      source_row INTEGER NOT NULL,
      product TEXT NOT NULL,
      channel TEXT NOT NULL,
      state TEXT NOT NULL,
      age_range TEXT NOT NULL,
      scenario_text TEXT NOT NULL
    );
    CREATE TABLE main.scenario_csv_correlations (
      correlation_id INTEGER PRIMARY KEY AUTOINCREMENT,
      run_id INTEGER NOT NULL REFERENCES workflow_runs(id),
      scenario_row_id INTEGER NOT NULL REFERENCES excel_test_scenarios(scenario_row_id) ON DELETE CASCADE,
      excel_worksheet TEXT NOT NULL,
      excel_source_row INTEGER NOT NULL,
      excel_product TEXT NOT NULL,
      excel_channel TEXT NOT NULL,
      excel_state TEXT NOT NULL,
      excel_age_range TEXT NOT NULL,
      excel_scenario_text TEXT NOT NULL,
      csv_row_uid TEXT NOT NULL REFERENCES qualiframe_csv_rows(csv_row_uid) ON DELETE CASCADE,
      file_id INTEGER NOT NULL REFERENCES qualiframe_csv_files(file_id) ON DELETE CASCADE,
      folder_id INTEGER NOT NULL REFERENCES qualiframe_folders(folder_id) ON DELETE CASCADE,
      csv_folder_path TEXT NOT NULL,
      csv_file_name TEXT NOT NULL,
      csv_table_name TEXT NOT NULL,
      csv_row_number INTEGER NOT NULL,
      csv_scenario_name TEXT,
      csv_flow_name TEXT,
      csv_product TEXT,
      csv_state TEXT,
      match_basis TEXT NOT NULL,
      match_score INTEGER NOT NULL,
      csv_row_summary TEXT NOT NULL
    );
  `);

  const excelScenarios = await loadExcelTestScenariosForCorrelation(database);
  for (const scenario of excelScenarios) {
    await database.run(
      `INSERT INTO main.excel_test_scenarios (
        scenario_row_id, run_id, worksheet_name, source_row, product, channel, state, age_range, scenario_text
      ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      [
        scenario.scenarioRowId,
        runId,
        scenario.worksheetName,
        scenario.sourceRow,
        scenario.product,
        scenario.channel,
        scenario.state,
        scenario.ageRange,
        scenario.scenarioText,
      ]
    );

    const matches = correlateScenarioToCsvRows(scenario, allCandidates);
    for (const match of matches) {
      await database.run(
        `INSERT INTO main.scenario_csv_correlations (
          run_id, scenario_row_id, excel_worksheet, excel_source_row, excel_product, excel_channel, excel_state, excel_age_range, excel_scenario_text,
          csv_row_uid, file_id, folder_id, csv_folder_path, csv_file_name, csv_table_name, csv_row_number,
          csv_scenario_name, csv_flow_name, csv_product, csv_state, match_basis, match_score, csv_row_summary
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
        [
          runId,
          scenario.scenarioRowId,
          scenario.worksheetName,
          scenario.sourceRow,
          scenario.product,
          scenario.channel,
          scenario.state,
          scenario.ageRange,
          scenario.scenarioText,
          match.candidate.csvRowUid,
          match.candidate.fileId,
          match.candidate.folderId,
          match.candidate.folderPath,
          match.candidate.fileName,
          match.candidate.tableName,
          match.candidate.rowNumber,
          match.candidate.scenarioName || null,
          match.candidate.flowName || null,
          match.candidate.productCode || null,
          match.candidate.stateCode || null,
          match.basis,
          match.score,
          match.candidate.rowSummary,
        ]
      );
    }
  }
}
