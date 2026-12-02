import type { WorkbookDocument } from './types.js';
import type { TextRecord } from './workflow-model.js';
import type { QueryTable } from './sqlite-query.js';

export type InferredSqlType = 'INTEGER' | 'REAL' | 'BOOLEAN' | 'DATETIME' | 'JSON' | 'TEXT';

export interface QualiframeColumnSchema {
  name: string;
  sqlColumn: string;
  sqlType: InferredSqlType;
  nullable: boolean;
}

export interface QualiframeFolderRecord {
  folderPath: string;
  folderName: string;
  parentFolderPath: string | null;
  depth: number;
}

export interface NormalizedQualiframeCSV {
  relativePath: string;
  folderPath: string;
  fileName: string;
  tableName: string;
  columns: string[];
  columnSchemas: QualiframeColumnSchema[];
  rows: Record<string, unknown>[];
}

export function inferColumnSchemas(columns: string[], rows: Record<string, unknown>[]): QualiframeColumnSchema[] {
  const usedNames = new Set<string>(['row_id', 'file_id', 'folder_id', 'row_number']);
  return columns.map((col, idx) => {
    let base = col.trim().toLowerCase().replace(/[^a-z0-9_]+/g, '_').replace(/^_+|_+$/g, '') || `column_${idx + 1}`;
    if (/^\d/.test(base)) base = `col_${base}`;
    let sqlColumn = base;
    let suffix = 2;
    while (usedNames.has(sqlColumn)) {
      sqlColumn = `${base}_${suffix++}`;
    }
    usedNames.add(sqlColumn);

    const rawValues = rows.map(r => r[col]);
    const nonEmpty = rawValues
      .map(v => (v == null ? '' : String(v).trim()))
      .filter(v => v.length > 0);
    const nullable = nonEmpty.length < rows.length || rows.length === 0;
    let sqlType: InferredSqlType = 'TEXT';

    if (nonEmpty.length > 0) {
      if (nonEmpty.every(v => /^-?\d+$/.test(v) && Number.isSafeInteger(Number(v)))) {
        sqlType = 'INTEGER';
      } else if (nonEmpty.every(v => /^-?\d+(\.\d+)?$/.test(v) && Number.isFinite(Number(v)))) {
        sqlType = 'REAL';
      } else if (nonEmpty.every(v => /^(true|false)$/i.test(v))) {
        sqlType = 'BOOLEAN';
      } else if (nonEmpty.every(v => /^\d{4}-\d{2}-\d{2}(?:[T\s]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?$/.test(v))) {
        sqlType = 'DATETIME';
      } else if (
        nonEmpty.every(v => {
          if (!((v.startsWith('{') && v.endsWith('}')) || (v.startsWith('[') && v.endsWith(']')))) return false;
          try {
            JSON.parse(v);
            return true;
          } catch {
            return false;
          }
        })
      ) {
        sqlType = 'JSON';
      }
    }

    return { name: col, sqlColumn, sqlType, nullable };
  });
}

export function coerceCsvValue(raw: unknown, sqlType: InferredSqlType): unknown {
  if (raw == null) return null;
  const trimmed = String(raw).trim();
  if (trimmed === '') return null;
  switch (sqlType) {
    case 'INTEGER': {
      const n = Number(trimmed);
      return Number.isSafeInteger(n) ? n : trimmed;
    }
    case 'REAL': {
      const n = Number(trimmed);
      return Number.isFinite(n) ? n : trimmed;
    }
    case 'BOOLEAN':
      return /^true$/i.test(trimmed) ? 1 : /^false$/i.test(trimmed) ? 0 : trimmed;
    default:
      return trimmed;
  }
}

export function toQualiframeTableName(relativePath: string, usedTables?: Set<string>): string {
  const withoutExt = relativePath.replace(/\\/g, '/').replace(/\.csv$/i, '');
  let slug = withoutExt.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');
  if (!slug) slug = 'csv_table';
  if (slug.length > 52) {
    slug = slug.slice(0, 52).replace(/_+$/g, '');
  }
  let candidate = `qf_${slug}`;
  if (usedTables) {
    let suffix = 2;
    while (usedTables.has(candidate)) {
      candidate = `qf_${slug}_${suffix++}`;
    }
    usedTables.add(candidate);
  }
  return candidate;
}

export function extractFolderRecords(csvFiles: Array<{ relativePath: string }>, rootPath: string): QualiframeFolderRecord[] {
  const rootName = rootPath.replace(/[\\/]+$/, '').split(/[\\/]/).pop() || 'root';
  const folders = new Map<string, QualiframeFolderRecord>();
  folders.set('.', {
    folderPath: '.',
    folderName: rootName,
    parentFolderPath: null,
    depth: 0,
  });

  for (const file of csvFiles) {
    const normalized = file.relativePath.replace(/\\/g, '/');
    const parts = normalized.split('/');
    for (let i = 0; i < parts.length - 1; i += 1) {
      const folderPath = parts.slice(0, i + 1).join('/');
      if (!folders.has(folderPath)) {
        const parentFolderPath = i === 0 ? '.' : parts.slice(0, i).join('/');
        folders.set(folderPath, {
          folderPath,
          folderName: parts[i],
          parentFolderPath,
          depth: i + 1,
        });
      }
    }
  }

  return [...folders.values()].sort((a, b) => a.depth - b.depth || a.folderPath.localeCompare(b.folderPath));
}

export function isQualiframeData(value: unknown): value is Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const obj = value as Record<string, unknown>;
  if (obj.version !== '1.0' || !obj.metadata || typeof obj.metadata !== 'object') return false;
  return ('structure' in obj && typeof obj.structure === 'object' && obj.structure !== null) ||
         ('data' in obj && Array.isArray(obj.data));
}

export function extractQualiframePayload(value: unknown): {
  sourcePath: string;
  folders: QualiframeFolderRecord[];
  csvFiles: NormalizedQualiframeCSV[];
} {
  if (!isQualiframeData(value)) {
    return { sourcePath: '', folders: [], csvFiles: [] };
  }
  const meta = (value.metadata ?? {}) as Record<string, unknown>;
  const sourcePath = typeof meta.source === 'string' ? meta.source : 'Qualiframe';
  const usedTableNames = new Set<string>();
  const csvFiles: NormalizedQualiframeCSV[] = [];

  if ('structure' in value && value.structure && typeof value.structure === 'object' && !Array.isArray(value.structure)) {
    const walk = (node: Record<string, unknown>, pathSegments: string[]) => {
      for (const [key, child] of Object.entries(node)) {
        if (!child || typeof child !== 'object' || Array.isArray(child)) continue;
        const childObj = child as Record<string, unknown>;
        if ('_meta' in childObj && '_data' in childObj && Array.isArray(childObj._data)) {
          const csvMeta = (childObj._meta ?? {}) as Record<string, unknown>;
          const fileName = typeof csvMeta.fileName === 'string' ? csvMeta.fileName : `${key}.csv`;
          const folderPath = pathSegments.length > 0 ? pathSegments.join('/') : '.';
          const relativePath = typeof csvMeta.relativePath === 'string'
            ? csvMeta.relativePath.replace(/\\/g, '/')
            : (folderPath === '.' ? fileName : `${folderPath}/${fileName}`);
          const rawRows = childObj._data as Record<string, unknown>[];
          const columns = Array.isArray(csvMeta.columns)
            ? (csvMeta.columns as string[])
            : (rawRows.length > 0 ? Object.keys(rawRows[0]) : []);
          const columnSchemas = Array.isArray(csvMeta.columnSchemas)
            ? (csvMeta.columnSchemas as QualiframeColumnSchema[])
            : inferColumnSchemas(columns, rawRows);
          const tableName = typeof csvMeta.tableName === 'string' && !usedTableNames.has(csvMeta.tableName)
            ? (usedTableNames.add(csvMeta.tableName), csvMeta.tableName)
            : toQualiframeTableName(relativePath, usedTableNames);
          const rows = rawRows.map(row => {
            const coerced: Record<string, unknown> = {};
            for (const schema of columnSchemas) {
              coerced[schema.name] = coerceCsvValue(row[schema.name], schema.sqlType);
            }
            return coerced;
          });
          csvFiles.push({
            relativePath,
            folderPath,
            fileName,
            tableName,
            columns,
            columnSchemas,
            rows,
          });
        } else {
          walk(childObj, [...pathSegments, key]);
        }
      }
    };
    walk(value.structure as Record<string, unknown>, []);
  } else if ('data' in value && Array.isArray(value.data)) {
    const items = value.data as Array<Record<string, unknown>>;
    if (items.length > 0 && 'data' in items[0] && Array.isArray(items[0].data)) {
      for (const item of items) {
        const rawPath = String(item.path ?? item.fileName ?? 'table');
        const normalizedRel = rawPath.endsWith('.csv') ? rawPath : `${rawPath}.csv`;
        const lastSlash = normalizedRel.lastIndexOf('/');
        const folderPath = lastSlash >= 0 ? normalizedRel.slice(0, lastSlash) : '.';
        const fileName = String(item.fileName ?? normalizedRel.slice(lastSlash + 1));
        const rawRows = (item.data ?? []) as Record<string, unknown>[];
        const columns = Array.isArray(item.columns)
          ? (item.columns as string[])
          : (rawRows.length > 0 ? Object.keys(rawRows[0]) : []);
        const columnSchemas = inferColumnSchemas(columns, rawRows);
        const tableName = toQualiframeTableName(normalizedRel, usedTableNames);
        const rows = rawRows.map(row => {
          const coerced: Record<string, unknown> = {};
          for (const schema of columnSchemas) {
            coerced[schema.name] = coerceCsvValue(row[schema.name], schema.sqlType);
          }
          return coerced;
        });
        csvFiles.push({
          relativePath: normalizedRel,
          folderPath,
          fileName,
          tableName,
          columns,
          columnSchemas,
          rows,
        });
      }
    } else {
      const grouped = new Map<string, Record<string, unknown>[]>();
      for (const item of items) {
        const fp = String(item._filePath ?? 'Results');
        const clone = { ...item };
        delete item._filePath;
        grouped.set(fp, [...(grouped.get(fp) ?? []), clone]);
      }
      for (const [fp, rawRows] of grouped) {
        const normalizedRel = fp.endsWith('.csv') ? fp : `${fp}.csv`;
        const lastSlash = normalizedRel.lastIndexOf('/');
        const folderPath = lastSlash >= 0 ? normalizedRel.slice(0, lastSlash) : '.';
        const fileName = normalizedRel.slice(lastSlash + 1);
        const columns = rawRows.length > 0 ? Object.keys(rawRows[0]) : [];
        const columnSchemas = inferColumnSchemas(columns, rawRows);
        const tableName = toQualiframeTableName(normalizedRel, usedTableNames);
        csvFiles.push({
          relativePath: normalizedRel,
          folderPath,
          fileName,
          tableName,
          columns,
          columnSchemas,
          rows: rawRows,
        });
      }
    }
  }

  const folders = extractFolderRecords(csvFiles, sourcePath);
  return { sourcePath, folders, csvFiles };
}

export function extractRowAttributes(row: Record<string, unknown>, file: NormalizedQualiframeCSV): {
  scenarioName: string;
  flowName: string;
  productCode: string;
  stateCode: string;
  applicantDob: string;
  stepAction: string;
  stepDescription: string;
  rowSummary: string;
} {
  const getCI = (candidates: string[]): string => {
    for (const key of Object.keys(row)) {
      if (candidates.some(c => c.toLowerCase() === key.trim().toLowerCase())) {
        const v = row[key];
        if (v != null && String(v).trim() !== '') return String(v).trim();
      }
    }
    return '';
  };

  let scenarioName = getCI(['Scenario', 'TestCase', 'Test Case', 'TestSet', 'Test Set']);
  let flowName = getCI(['Flow', 'ObjectName', 'Segment']);
  let productCode = getCI(['Product', 'ProductCode', 'Product Type']);
  let stateCode = getCI(['State', 'StateCode']);
  let applicantDob = getCI(['dateOfBirth', 'DOB', 'BirthDate']);
  const stepAction = getCI(['Action']);
  const stepDescription = getCI(['Description', 'Input', 'Condition', 'Exposition Text']);

  for (const [key, val] of Object.entries(row)) {
    if (/request/i.test(key) && typeof val === 'string' && val.trim().startsWith('{')) {
      try {
        const parsed = JSON.parse(val.trim()) as Record<string, unknown>;
        if (!productCode && typeof parsed.productCode === 'string') {
          productCode = parsed.productCode;
        }
        const applicant = parsed.applicant as Record<string, unknown> | undefined;
        if (applicant && typeof applicant === 'object') {
          if (!stateCode && typeof applicant.state === 'string') stateCode = applicant.state;
          if (!applicantDob && typeof applicant.dateOfBirth === 'string') applicantDob = applicant.dateOfBirth;
        }
      } catch {
        // ignore
      }
    }
  }

  if (!stateCode) {
    const combinedPath = `${file.folderPath}/${file.fileName} ${flowName} ${scenarioName}`;
    const stateMatch = combinedPath.match(/\b(FL|VT|WI|CA|NY|CT|IL|TX|WA|ME|MT|RI|UT|ID)\b/);
    if (stateMatch) stateCode = stateMatch[1];
  }

  if (!scenarioName && file.folderPath.startsWith('TestPlan/')) {
    scenarioName = file.folderPath.slice('TestPlan/'.length);
  }

  const summaryParts: string[] = [];
  if (scenarioName) summaryParts.push(`Scenario: ${scenarioName}`);
  if (flowName) summaryParts.push(`Flow/Obj: ${flowName}`);
  if (productCode) summaryParts.push(`Product: ${productCode}`);
  if (stateCode) summaryParts.push(`State: ${stateCode}`);
  if (stepAction) summaryParts.push(`Action: ${stepAction}`);
  if (stepDescription) summaryParts.push(`Desc: ${stepDescription.slice(0, 80)}`);
  if (summaryParts.length === 0) {
    const entries = Object.entries(row)
      .filter(([, v]) => v != null && String(v).trim() !== '')
      .slice(0, 4)
      .map(([k, v]) => `${k}=${String(v).slice(0, 40)}`);
    summaryParts.push(...entries);
  }

  return {
    scenarioName,
    flowName,
    productCode,
    stateCode,
    applicantDob,
    stepAction,
    stepDescription,
    rowSummary: summaryParts.join(' | '),
  };
}

export function qualiframeToQueryTables(value: unknown): QueryTable[] {
  const { folders, csvFiles } = extractQualiframePayload(value);
  if (csvFiles.length === 0 && folders.length === 0) return [];

  const allCsvRows: Record<string, unknown>[] = [];
  for (const file of csvFiles) {
    file.rows.forEach((row, idx) => {
      const rowNumber = idx + 1;
      const attrs = extractRowAttributes(row, file);
      allCsvRows.push({
        csv_row_uid: `${file.tableName}:${rowNumber}`,
        folder_path: file.folderPath,
        file_name: file.fileName,
        table_name: file.tableName,
        row_number: rowNumber,
        scenario_name: attrs.scenarioName,
        flow_name: attrs.flowName,
        product_code: attrs.productCode,
        state_code: attrs.stateCode,
        applicant_dob: attrs.applicantDob,
        step_action: attrs.stepAction,
        step_description: attrs.stepDescription,
        row_summary: attrs.rowSummary,
      });
    });
  }

  const tables: QueryTable[] = [
    {
      name: 'qualiframe_csv_rows',
      columns: [
        { name: 'csv_row_uid', type: 'TEXT' },
        { name: 'folder_path', type: 'TEXT' },
        { name: 'file_name', type: 'TEXT' },
        { name: 'table_name', type: 'TEXT' },
        { name: 'row_number', type: 'INTEGER' },
        { name: 'scenario_name', type: 'TEXT' },
        { name: 'flow_name', type: 'TEXT' },
        { name: 'product_code', type: 'TEXT' },
        { name: 'state_code', type: 'TEXT' },
        { name: 'applicant_dob', type: 'TEXT' },
        { name: 'step_action', type: 'TEXT' },
        { name: 'step_description', type: 'TEXT' },
        { name: 'row_summary', type: 'TEXT' },
      ],
      rows: allCsvRows,
      truncated: false,
    },
    {
      name: 'qualiframe_csv_files',
      columns: [
        { name: 'file_name', type: 'TEXT' },
        { name: 'folder_path', type: 'TEXT' },
        { name: 'relative_path', type: 'TEXT' },
        { name: 'table_name', type: 'TEXT' },
        { name: 'row_count', type: 'INTEGER' },
        { name: 'column_count', type: 'INTEGER' },
        { name: 'columns_typed', type: 'TEXT' },
      ],
      rows: csvFiles.map(f => ({
        file_name: f.fileName,
        folder_path: f.folderPath,
        relative_path: f.relativePath,
        table_name: f.tableName,
        row_count: f.rows.length,
        column_count: f.columns.length,
        columns_typed: f.columnSchemas.map(c => `${c.sqlColumn}:${c.sqlType}`).join(', '),
      })),
      truncated: false,
    },
    {
      name: 'qualiframe_folders',
      columns: [
        { name: 'folder_path', type: 'TEXT' },
        { name: 'folder_name', type: 'TEXT' },
        { name: 'parent_folder_path', type: 'TEXT' },
        { name: 'depth', type: 'INTEGER' },
      ],
      rows: folders.map(f => ({
        folder_path: f.folderPath,
        folder_name: f.folderName,
        parent_folder_path: f.parentFolderPath,
        depth: f.depth,
      })),
      truncated: false,
    },
  ];

  for (const file of csvFiles) {
    tables.push({
      name: file.tableName,
      columns: [
        { name: 'row_number', type: 'INTEGER' },
        ...file.columnSchemas.map(c => ({ name: c.name, type: c.sqlType })),
      ],
      rows: file.rows.map((r, i) => ({ row_number: i + 1, ...r })),
      truncated: false,
    });
  }

  return tables;
}

export function isWorkbook(value: unknown): value is WorkbookDocument {
  return Boolean(value && typeof value === 'object' && Array.isArray((value as WorkbookDocument).worksheets));
}
export function textRecords(data: unknown, source = 'JSON', pointer = ''): TextRecord[] {
  if (isWorkbook(data)) return data.worksheets.flatMap((sheet) => sheet.rows
    .filter((row) => row.row !== sheet.metadata?.headerRow)
    .flatMap((row) => row.cells.filter((cell) => typeof cell.value === 'string').map((cell) => ({ text: String(cell.value), source: sheet.name, row: row.row, address: cell.address }))));
  if (Array.isArray(data)) return data.flatMap((value, index) => textRecords(value, source, `${pointer}/${index}`));
  if (data && typeof data === 'object') {
    const record = data as Partial<TextRecord>;
    if (typeof record.text === 'string' && typeof record.source === 'string' && typeof record.row === 'number' && typeof record.address === 'string') return [record as TextRecord];
    return Object.entries(data).flatMap(([key, value]) => textRecords(value, source, `${pointer}/${key}`));
  }
  return typeof data === 'string' ? [{ text: data, source, row: 0, address: pointer }] : [];
}
export function discoverFigmaUrls(data: unknown): string[] {
  if (typeof data === 'string') return data.match(/https:\/\/(?:www\.)?figma\.com\/(?:design|file|proto|board)\/[^\s<>"']+/g) ?? [];
  if (Array.isArray(data)) return [...new Set(data.flatMap(discoverFigmaUrls))];
  if (data && typeof data === 'object') return [...new Set(Object.values(data).flatMap(discoverFigmaUrls))];
  return [];
}
export function iterationRows(data: unknown, tableName?: unknown): Record<string, unknown>[] {
  if (data && typeof data === 'object' && !Array.isArray(data) && 'tables' in data) {
    const tables = (data as { tables: Array<{ name: string; rows: unknown; truncated?: boolean }> }).tables;
    if (!Array.isArray(tables)) throw new Error('Iterator input tables must be an array.');
    const table = tableName ? tables.find(table => table.name === tableName) : tables.length === 1 ? tables[0] : undefined;
    if (!table) throw new Error('Select one input result table for row iteration.');
    if (table.truncated) throw new Error('Iterator input is truncated. Increase the query limit or filter its rows.');
    data = table.rows;
  }
  if (!Array.isArray(data) || data.some(row => !row || typeof row !== 'object' || Array.isArray(row))) throw new Error('For Each Row requires an array of row objects.');
  return data as Record<string, unknown>[];
}
export function resultTables(inputs: unknown[]): QueryTable[] {
  const isRecord = (value: unknown): value is Record<string, unknown> => Boolean(value) && typeof value === 'object' && !Array.isArray(value);
  const tables = new Map<string, QueryTable>();
  const normalizeRow = (row: Record<string, unknown>): Record<string, unknown> => {
    if (isRecord(row.matchedPhrase) && 'id' in row && 'title' in row) {
      const mp = row.matchedPhrase as Record<string, unknown>;
      return {
        work_item_id: row.id,
        title: row.title,
        work_item_type: row.workItemType ?? row.work_item_type ?? '',
        state: row.state ?? '',
        url: row.url ?? '',
        worksheet_name: mp.worksheetName ?? '',
        source_row: mp.sourceRow ?? 0,
        source_address: mp.sourceAddress ?? '',
        source_text: mp.sourceText ?? '',
        matched_phrase: mp.phrase ?? '',
        assigned_to: row.assignedTo ?? row.assigned_to ?? '',
        updated_by: row.updatedBy ?? row.updated_by ?? '',
        matched_field: row.matchedField ?? row.matched_field ?? '',
        matched_term: row.matchedTerm ?? row.matched_term ?? '',
        matched_value: row.matchedValue ?? row.matched_value ?? '',
      };
    }
    return row;
  };
  const append = (table: QueryTable) => {
    const normalizedRows = table.rows.map(normalizeRow);
    const colNames = [...new Set([...table.columns.map(c => c.name), ...normalizedRows.flatMap(r => Object.keys(r))])];
    const normalizedCols = colNames.map(name => table.columns.find(c => c.name === name) ?? { name, type: '' });
    const saved = tables.get(table.name);
    if (saved) {
      saved.rows.push(...normalizedRows); saved.truncated ||= table.truncated;
      for (const column of normalizedCols) if (!saved.columns.some(item => item.name === column.name)) saved.columns.push(column);
    } else tables.set(table.name, { ...table, columns: normalizedCols, rows: [...normalizedRows] });
  };
  const visit = (value: unknown): void => {
    if (isQualiframeData(value)) {
      for (const table of qualiframeToQueryTables(value)) {
        append(table);
      }
      return;
    }
    if (isWorkbook(value)) {
      for (const sheet of value.worksheets) {
        const headerRow = sheet.rows[0];
        const headers = headerRow ? headerRow.cells.map(c => ({ col: c.column, name: String(c.value ?? `Column_${c.column}`).trim() || `Column_${c.column}` })) : [];
        const dataRows = sheet.rows.slice(1).map(r => {
          const obj: Record<string, unknown> = { source_row: r.row };
          for (const h of headers) {
            const cell = r.cells.find(c => c.column === h.col);
            obj[h.name] = cell?.value ?? null;
          }
          return obj;
        });
        append({
          name: sheet.name,
          columns: [{ name: 'source_row', type: 'INTEGER' }, ...headers.map(h => ({ name: h.name, type: 'TEXT' }))],
          rows: dataRows,
          truncated: false,
        });
      }
      return;
    }
    if (isRecord(value) && Array.isArray(value.tables)) {
      for (const table of value.tables) {
        if (!isRecord(table) || typeof table.name !== 'string' || !Array.isArray(table.columns) || !Array.isArray(table.rows) || !table.rows.every(isRecord)) throw new Error('Invalid query result table.');
        append(table as unknown as QueryTable);
      }
    } else if (Array.isArray(value)) {
      if (value.length && value.every(item => isRecord(item) && !Array.isArray(item.tables))) {
        const normalized = (value as Record<string, unknown>[]).map(normalizeRow);
        append({ name: 'Results', columns: [...new Set(normalized.flatMap(item => Object.keys(item)))].map(name => ({ name, type: '' })), rows: normalized, truncated: false });
      } else value.forEach(visit);
    } else if (isRecord(value)) {
      const normalized = normalizeRow(value);
      append({ name: 'Results', columns: Object.keys(normalized).map(name => ({ name, type: '' })), rows: [normalized], truncated: false });
    }
  };
  inputs.forEach(visit);
  return [...tables.values()];
}
