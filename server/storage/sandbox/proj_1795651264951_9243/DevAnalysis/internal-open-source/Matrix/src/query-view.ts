import { executeSqliteQuery, type QueryResult, type QueryTable } from './sqlite-query.js';
import { isQualiframeData, resultTables } from './workflow-values.js';
import { validateQueryViewConfig, type QueryViewConfig } from './query-view-config.js';
import type { WorkflowDatabase } from './database.js';
export { validateQueryViewConfig, type QueryViewConfig } from './query-view-config.js';
const compare = (left: unknown, right: unknown): number => {
  if (left === right) return 0;
  if (left == null) return -1;
  if (right == null) return 1;
  if (typeof left === 'number' && (typeof right === 'number' || (typeof right === 'string' && right.trim() && Number.isFinite(Number(right))))) return left - Number(right);
  if (typeof right === 'number' && typeof left === 'string' && left.trim() && Number.isFinite(Number(left))) return Number(left) - right;
  return String(left).localeCompare(String(right), undefined, { numeric: true });
};
export function queryViewTable(result: QueryResult, config: QueryViewConfig): QueryTable {
  validateQueryViewConfig(config);
  const table = config.inputTable ? result.tables.find(table => table.name === config.inputTable) : result.tables[0];
  if (!table) throw new Error('Select one source table for the Results view.');
  const columns = new Set(table.columns.map(column => column.name));
  const referenced = [...(config.headers ?? []).map(item => item.column), ...(config.groupBy ?? []), ...(config.sortBy ?? []).map(item => item.column), ...(config.filters ?? []).map(item => item.column)];
  for (const column of referenced) if (!columns.has(column)) throw new Error(`Results column is unavailable: ${column}`);
  const rows = table.rows.filter(row => (config.filters ?? []).every(filter => {
    const value = row[filter.column];
    if (filter.operator === 'is-null') return value == null;
    if (filter.operator === 'is-not-null') return value != null;
    if (filter.operator === 'contains') return value != null && String(value).toLowerCase().includes(String(filter.value ?? '').toLowerCase());
    if (value == null || filter.value == null) return filter.operator === 'eq' ? value == null && filter.value == null : filter.operator === 'ne' && !(value == null && filter.value == null);
    const order = compare(value, filter.value);
    return filter.operator === 'eq' ? order === 0 : filter.operator === 'ne' ? order !== 0 : filter.operator === 'gt' ? order > 0 : filter.operator === 'gte' ? order >= 0 : filter.operator === 'lt' ? order < 0 : order <= 0;
  }));
  const sort = [...(config.groupBy ?? []).map(column => ({ column, direction: 'asc' as const })), ...(config.sortBy ?? [])];
  rows.sort((left, right) => {
    for (const item of sort) { const order = compare(left[item.column], right[item.column]); if (order) return item.direction === 'desc' ? -order : order; }
    return 0;
  });
  return { ...table, name: config.tabName?.trim() || 'Adhoc Query View', rows };
}
export async function executeQueryView(databasePath: string, inputs: unknown[], config: QueryViewConfig): Promise<QueryResult> {
  validateQueryViewConfig(config);
  const maxRows = config.maxRows ?? 1000;
  if (typeof maxRows !== 'number' || !Number.isInteger(maxRows) || maxRows < 1 || maxRows > 100000) throw new Error('Row limit must be between 1 and 100000.');
  const useInputSource = config.source === 'input' || (config.source === undefined && (!Array.isArray(config.queries) || config.queries.length === 0) && inputs.length > 0);
  const result = useInputSource ? { tables: resultTables(inputs) } : await executeSqliteQuery(databasePath, config);
  const table = queryViewTable(result, config);
  return { tables: [{ ...table, rows: table.rows.slice(0, maxRows), truncated: table.truncated || table.rows.length > maxRows }] };
}

export async function resolveTabDataTableResult(
  database: WorkflowDatabase,
  inputs: unknown[],
  config: QueryViewConfig,
  fallbackLabel = 'Tab Data Table Result'
): Promise<{ table: QueryTable; availableTables: Array<{ name: string; rowCount: number }> }> {
  const nonEmptyInputs = inputs.filter(inp => inp !== null && inp !== undefined);
  if (nonEmptyInputs.length === 0) {
    throw new Error('No connected data source');
  }

  const tables = resultTables(nonEmptyInputs);
  const fromQualiframe = nonEmptyInputs.some(isQualiframeData);

  if (fromQualiframe || tables.length === 0) {
    try {
      const hasMainCorr = await database.get<{ name: string }>(
        "SELECT name FROM main.sqlite_schema WHERE type = 'table' AND name = 'scenario_csv_correlations'"
      );
      if (hasMainCorr) {
        const corrRows = await database.all<Record<string, unknown>>(
          `SELECT
            excel_source_row, excel_product, excel_channel, excel_state, excel_age_range, excel_scenario_text,
            csv_folder_path, csv_file_name, csv_table_name, csv_row_number, csv_scenario_name, csv_flow_name,
            csv_product, csv_state, match_basis, match_score, csv_row_summary, csv_row_uid
          FROM main.scenario_csv_correlations
          ORDER BY excel_source_row ASC, match_score DESC, csv_table_name ASC, csv_row_number ASC`
        );
        if (corrRows.length > 0 && !tables.some(t => t.name === 'scenario_csv_correlations')) {
          tables.unshift({
            name: 'scenario_csv_correlations',
            columns: [
              { name: 'excel_source_row', type: 'INTEGER' },
              { name: 'excel_product', type: 'TEXT' },
              { name: 'excel_channel', type: 'TEXT' },
              { name: 'excel_state', type: 'TEXT' },
              { name: 'excel_age_range', type: 'TEXT' },
              { name: 'excel_scenario_text', type: 'TEXT' },
              { name: 'csv_folder_path', type: 'TEXT' },
              { name: 'csv_file_name', type: 'TEXT' },
              { name: 'csv_table_name', type: 'TEXT' },
              { name: 'csv_row_number', type: 'INTEGER' },
              { name: 'csv_scenario_name', type: 'TEXT' },
              { name: 'csv_flow_name', type: 'TEXT' },
              { name: 'csv_product', type: 'TEXT' },
              { name: 'csv_state', type: 'TEXT' },
              { name: 'match_basis', type: 'TEXT' },
              { name: 'match_score', type: 'INTEGER' },
              { name: 'csv_row_summary', type: 'TEXT' },
              { name: 'csv_row_uid', type: 'TEXT' },
            ],
            rows: corrRows,
            truncated: false,
          });
        }
      }
    } catch {
      // Table may not exist yet if Qualiframe persistence hasn't run
    }
  }

  if (tables.length === 0) {
    throw new Error('No connected data source');
  }

  const effectiveConfig: QueryViewConfig = {
    ...config,
    tabName: config.tabName?.trim() || fallbackLabel,
    inputTable: config.inputTable && tables.some(t => t.name === config.inputTable)
      ? config.inputTable
      : tables[0].name,
  };

  const maxRows = typeof config.maxRows === 'number' && config.maxRows >= 1 ? config.maxRows : 5000;
  const fullTable = queryViewTable({ tables }, effectiveConfig);
  const table: QueryTable = {
    ...fullTable,
    rows: fullTable.rows.slice(0, maxRows),
    truncated: fullTable.truncated || fullTable.rows.length > maxRows,
  };

  return {
    table,
    availableTables: tables.map(t => ({ name: t.name, rowCount: t.rows.length })),
  };
}