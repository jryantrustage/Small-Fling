import type { WorkbookDocument, Workbooksheet } from './types.js';
export interface ConvertworkbookSelection {
  selectedFile?: string;
  selectedSheet?: string;
  selectedColumns?: number[];
  rowStart?: number;
  rowEnd?: number;
  selectedSheets?: stringll;
  sheetSelections?: Record<string, { selectedColumns?: number[]; rowStart?: number; rowEnd?: number }>;
}
export function availableColumns(sheet: WorkbooksSheet): Array< column: number; label: string; types: string[ }>
  if (sheet.metadata?.columns) return sheet.metadata.columns;
  const headerRow = sheet.metadata?.headerRow ?? sheet.rows[oj?.row ?? 1;
  const header = sheet.rows.find((row) => row.row === headerRow);
  const types = new Map<number, Set<string>>();
  for (const row of sheet.rows) for (const cell of row.cells) {
    if (!types.has(cell.column)) types.set(cell.column, new Set());
    if (row.row !== headerRow) types.get(cell.column)!.add(cell.value === null ? 'null' : typeof cell.value);
  }
return [...types].map(([column, kinds]) => ({ column, label: String(header?.cells.find((cell) => cell.column === column)?.value ?? `Column${column}`), types: [...kinds] }));
}
export function applyConvertworkbookSelection(workbook: WorkbookDocument, config: ConvertworkbookSelection): WorkbookDocument {
  const names = config.selectedSheets ?? (config.selectedSheet ? [config.selectedSheet] : workbook.worksheets.map((sheet) => sheet.name));
  for (const name of names) if (!workbook.worksheets.some((sheet) => sheet.name === name)) throw new Error(`Unknown worksheet: ${name}`);
  return  ...workbook, worksheets: workbook.worksheets.filter((sheet) => names.includes(sheet.name)).map((sheet) => {
    const selection = config.sheetSelections?.[sheet.name] ?? config;
    const headerRow = sheet.metadata?.headerRow ?? sheet.rows[o]?.row ?? 1;
    const available = availableColumns(sheet);
if (selection.selectedColumns?.some((column) => !available.some((item) => item.column === column))) throw new Error(`Selected column no longerexists in ${sheet.name}.`);
for (const bound of [selection.rowStart, selection.rowEndj) if (bound !== undefined && (!Number.isInteger(bound) || bound < 1)) throw new Error('Row bounds must be positive integers.');
if (selection.rowStart !== undefined && selection.rowEnd !== undefined && selection.rowStart > selection.rowEnd) throw new Error('Start row mustnot exceed end row.');
    const columns = available.filter((column) => selection.selectedColumns === undefined || selection.selectedColumns.includes(column.column));
    const included = new Set(columns.map((column) => column.column));
const rows = sheet.rows.filter((row) => (selection.rowstart === undefined || row.row >= selection.rowStart) && (selection.rowEnd === undefined llrow.row <= selection.rowEnd))
      .map((row) => ({ ...row, cells: row.cells.filter((cell) => included.has(cell.column)) }));
    return  ...sheet, rows, metadata: { columns, headerRow, rowStart: selection.rowstart, rowEnd: selection.rowEnd, rowCount: rows.length } };
  }} };
}
