import { randomUUID } from 'node:crypto';
import { mkdir } from 'node:fs/promises';
import path from 'node:path';
import XLSX from 'xlsx';
import { resultTables } from './workflow-values.js';

export type ExcelType = 'text' | 'integer' | 'number' | 'boolean' | 'date' | 'datetime' | 'json' | 'decimal-text';
export interface ExcelColumnMap { source: string; header: string; type: ExcelType; nullable?: boolean }
export interface ExcelSheetMap { table: string; sheetName?: string; columns: ExcelColumnMap[] }
function cell(value: unknown, mapping: ExcelColumnMap): XLSX.CellObject | undefined {
  if (value === undefined) throw new Error(`Missing column: ${mapping.source}`);
  if (value === null) {
    if (mapping.nullable === false) throw new Error(`Column ${mapping.source} cannot be null.`);
    return undefined;
  }
  const fail = (): never => { throw new Error(`Cannot convert ${mapping.source} to ${mapping.type} without loss. Use text or decimal-text for exact values.`); };
  switch (mapping.type) {
    case 'text':
      if (!['string', 'number', 'boolean'].includes(typeof value) || (typeof value === 'number' && !Number.isFinite(value))) return fail();
      if (String(value).length > 32767) throw new Error(`Column ${mapping.source} exceeds Excel's 32767-character cell limit.`);
      return { t: 's', v: String(value) };
    case 'decimal-text':
      if (typeof value !== 'string' || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(value)) return fail();
      if (value.length > 32767) return fail();
      return { t: 's', v: value };
    case 'integer':
    case 'number': {
      if ((typeof value !== 'number' && typeof value !== 'string') || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(String(value))) return fail();
      const numeric = Number(value);
      const significant = String(value).split(/[eE]/)[0].replace(/[.+-]/g, '').replace(/^0+/, '').replace(/0+$/, '');
      if (!Number.isFinite(numeric) || (numeric === 0 && significant.length > 0) || significant.length > 15 || (Number.isInteger(numeric) && !Number.isSafeInteger(numeric)) || (mapping.type === 'integer' && !Number.isInteger(numeric))) return fail();
      return { t: 'n', v: numeric, z: mapping.type === 'integer' ? '0' : undefined };
    }
    case 'boolean':
      if (![true, false, 1, 0, 'true', 'false', '1', '0'].includes(value as never)) return fail();
      return { t: 'b', v: value === true || value === 1 || value === 'true' || value === '1' };
    case 'date':
    case 'datetime': {
      if (typeof value !== 'string' || !(mapping.type === 'date' ? /^\d{4}-\d{2}-\d{2}$/ : /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?Z$/).test(value)) return fail();
      const date = new Date(mapping.type === 'date' ? `${value}T00:00:00.000Z` : value);
      if (!Number.isFinite(date.getTime()) || date.toISOString().slice(0, 10) !== value.slice(0, 10) || date.getUTCFullYear() < 1900) return fail();
      return { t: 'd', v: date, z: mapping.type === 'date' ? 'yyyy-mm-dd' : 'yyyy-mm-dd"T"hh:mm:ss.000"Z"' };
    }
    case 'json': {
      const serialized = JSON.stringify(value);
      if (serialized.length > 32767) throw new Error(`JSON column ${mapping.source} exceeds Excel's cell limit.`);
      return { t: 's', v: serialized };
    }
    default: throw new Error(`Unknown Excel type mapping: ${String(mapping.type)}`);
  }
}
export async function exportExcel(databasePath: string, inputs: unknown[], config: Record<string, unknown>) {
  const tables = resultTables(inputs);
  if (!Array.isArray(config.sheets) || !config.sheets.length) throw new Error('Declare at least one sheet and its column type mappings.');
  const fileName = config.fileName ?? 'workflow-export.xlsx';
  if (typeof fileName !== 'string' || !/^[a-zA-Z0-9][a-zA-Z0-9._-]{0,100}\.xlsx$/.test(fileName)) throw new Error('Use an .xlsx filename without directory components.');
  const workbook = XLSX.utils.book_new();
  const summaries = [];
  const names = new Set<string>();
  for (const mapping of config.sheets as ExcelSheetMap[]) {
    const table = tables.find(table => table.name === mapping.table);
    if (!table) throw new Error(`Input result table not found: ${mapping.table}`);
    if (table.truncated) throw new Error(`Result ${table.name} is truncated. Increase the query limit or filter its rows before exporting.`);
    const sheetName = mapping.sheetName ?? table.name;
    if (typeof sheetName !== 'string' || !sheetName.trim() || sheetName.length > 31 || /[\[\]:*?\/\\]/.test(sheetName) || /^'|'$/.test(sheetName) || names.has(sheetName.toLowerCase())) throw new Error('Sheet names must be unique, valid Excel names of at most 31 characters.');
    names.add(sheetName.toLowerCase());
    if (!Array.isArray(mapping.columns) || !mapping.columns.length || mapping.columns.length > 16384 || table.rows.length > 1048575) throw new Error('Declare columns within Excel row and column limits.');
    const headers = new Set<string>();
    for (const column of mapping.columns) {
      if (!column || typeof column.source !== 'string' || !table.columns.some(item => item.name === column.source) || typeof column.header !== 'string' || !column.header.trim() || column.header.length > 32767 || headers.has(column.header)) throw new Error('Each column mapping needs an existing source and a unique non-empty header.');
      if (!['text', 'integer', 'number', 'boolean', 'date', 'datetime', 'json', 'decimal-text'].includes(column.type)) throw new Error('Declare an explicit supported Excel type for each column.');
      headers.add(column.header);
    }
    const sheet = XLSX.utils.aoa_to_sheet([mapping.columns.map(column => column.header)]);
    table.rows.forEach((row, rowIndex) => mapping.columns.forEach((column, columnIndex) => {
      const converted = cell(row[column.source], column);
      if (converted) sheet[XLSX.utils.encode_cell({ r: rowIndex + 1, c: columnIndex })] = converted;
    }));
    sheet['!ref'] = XLSX.utils.encode_range({ r: 0, c: 0 }, { r: table.rows.length, c: mapping.columns.length - 1 });
    sheet['!cols'] = mapping.columns.map(column => ({ wch: Math.min(50, Math.max(12, column.header.length + 2)) }));
    XLSX.utils.book_append_sheet(workbook, sheet, sheetName);
    summaries.push({ name: sheetName, rows: table.rows.length, columns: mapping.columns.length });
  }
  const directory = path.join(path.dirname(databasePath), 'exports');
  await mkdir(directory, { recursive: true });
  const storedName = `${randomUUID()}-${fileName}`;
  XLSX.writeFile(workbook, path.join(directory, storedName), { bookType: 'xlsx', cellDates: true });
  return { fileName: storedName, downloadUrl: `/api/exports/${encodeURIComponent(storedName)}`, sheets: summaries };
}