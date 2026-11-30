export interface QueryViewConfig extends Record<string, unknown> {
  source?: 'sqlite' | 'input';
  tabName?: string;
  inputTable?: string;
  headers?: Array<{ column: string; header: string }>;
  groupBy?: string[];
  sortBy?: Array<{ column: string; direction: 'asc' | 'desc' }>;
  filters?: Array<{ column: string; operator: string; value?: string | number | boolean | null }>;
}
const operators = ['eq', 'ne', 'contains', 'gt', 'gte', 'lt', 'lte', 'is-null', 'is-not-null'];
export function validateQueryViewConfig(config: QueryViewConfig): void {
  if (config.source !== undefined && !['sqlite', 'input'].includes(config.source)) throw new Error('Choose SQLite or connected input as the Results source.');
  if (config.tabName !== undefined && (typeof config.tabName !== 'string' || !config.tabName.trim() || config.tabName.length > 120)) throw new Error('Results tab name must contain 1 to 120 characters.');
  if (config.inputTable !== undefined && typeof config.inputTable !== 'string') throw new Error('Input table must be a name.');
  if (config.headers !== undefined && (!Array.isArray(config.headers) || !config.headers.length || config.headers.length > 100 || config.headers.some(item => !item || typeof item.column !== 'string' || typeof item.header !== 'string' || !item.header.trim()) || new Set(config.headers.map(item => item.column)).size !== config.headers.length)) throw new Error('Headers need unique source columns and nonempty labels.');
  if (config.groupBy !== undefined && (!Array.isArray(config.groupBy) || config.groupBy.length > 10 || config.groupBy.some(column => typeof column !== 'string'))) throw new Error('Group by must be a list of up to 10 column names.');
  if (config.sortBy !== undefined && (!Array.isArray(config.sortBy) || config.sortBy.length > 10 || config.sortBy.some(item => !item || typeof item.column !== 'string' || !['asc', 'desc'].includes(item.direction)))) throw new Error('Sort needs column names and asc/desc directions.');
  if (config.filters !== undefined && (!Array.isArray(config.filters) || config.filters.length > 30 || config.filters.some(item => !item || typeof item.column !== 'string' || !operators.includes(item.operator) || (item.value !== undefined && item.value !== null && !['string', 'number', 'boolean'].includes(typeof item.value))))) throw new Error('Filters need valid columns, operators, and scalar values.');
}