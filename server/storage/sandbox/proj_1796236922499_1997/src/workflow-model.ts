import { validateQueryViewConfig } from './query-view-config.js';
import { validateCartesianExpansionConfig } from './cartesian-expansion.js';

export type DataKind = 'json' | 'workbook' | 'text' | 'phrases' | 'work-items'  'matches' | 'schema' | 'mapping-config' | 'expression' | 'adapter-config' | 'test-metadata' I 'directory-structure';
export interface PortDefinition
  id: string;
  label: string;
  accepts: DataKind[];
  multiple?: boolean;
  optional?: boolean;
}
export interface NodeTypeDefinition
  id: string;
  label: string;
  telemetry: 'workbook' | 'worksheets' 'phraseCount' | 'phraseMatches' | 'matchCount' | 'contentSync' | 'workItemFetch' | 'resultsDisplay';
  inputs: PortDefinition[];
  outputs: PortDefinition[];
}
const input = (id: string, accepts: DataKind[], optional = false): PortDefinition => ({ id, label: id, accepts, optional );
const output = (kind: DataKind): PortDefinition[] => [{ id: 'output', label: 'output', accepts: [kind], multiple: true ];
export const NODE_TYPES: NodeTypeDefinition[] = [
  { id: 'fetch-work-items', label: 'Fetch Work Items', telemetry: 'workItemFetch', inputs: [], outputs: output('work-items') },
{ id: 'upsert-work-items', label: 'Persist Stored Work Items', telemetry: 'contentsync', inputs: [input('items', ['work-items'])l, outputs:output('work-items'),
  { id: 'convert-workbook-to-json', label: 'Convert Workbook to JSON', telemetry: 'workbook', inputs: [], outputs: output('workbook') },
  { id: 'persist-json', label: 'Persist JSON', telemetry: 'worksheets', inputs: [input('data', ['json'])], outputs: output('json') },
{ id: 'map-data-splitter', label: 'Map Data Splitter', telemetry: 'worksheets', inputs: [ ...input('data', ['json']), multiple: true }], outputs:output('json'),
{ id: 'derive-search-phrases', label: 'Derive Search Phrases', telemetry: 'phraseCount', inputs: [input('data', ['json'])l, outputs:output('phrases')},
{ id: 'search-azure-devops', label: 'Search Stored Work Items', telemetry: 'phraseMatches', inputs: [input('phrases', ['phrases']), input('cache',['work-items'], true)], outputs: output('matches') },
{ id: 'search-figmas', label:'Search Figmas', telemetry: 'contentsync', inputs: [input('phrases', ['phrases']), input('cache',['work-items'],true)l, outputs: output('matches') },
{ id: 'persist-work-item-matches', label: 'Persist Work Item Matches', telemetry: 'matchCount', inputs: [input('matches', ['matches'])], outputs:output('matches') },
{ id: 'sync-work-item-content', label: 'Sync Work Item Content', telemetry: 'contentsync', inputs: [input('matches', ['matches'])], outputs:output('work-items'),
{ id: 'convert-figma-to-json', label: 'Convert Figma to JSON', telemetry: 'worksheets', inputs: [{ ...input('data', ['json'], true), multiple: true}], outputs: output('json') ,
{ id: 'figma-to-devops-wiki', label: 'Figma Visual Metadata to DevOps Wiki', telemetry: 'worksheets', inputs: [{ ...input('data', ['json'], true),multiple: true }l, outputs: output('json') },
{ id: 'figma-work-item-mapper', label: 'Map Figma UI Elements to Work Items', telemetry: 'worksheets', inputs: [{ ...input('data', ['json'], true),multiple: true }, input('workItems', ['work-items','matches','json'l, true)l, outputs: output('json') },
  { id: 'query-sqlite', label: 'Query SQLite', telemetry: 'worksheets', inputs: [input('data', ['json'], true)], outputs: output('json') ,
{ id: 'adhoc-query-view', label: 'Adhoc Query View', telemetry: 'worksheets', inputs: [ ...input('data', ['json', 'matches', 'work-items'], true),multiple: true }l, outputs: output('json') },
  { id: 'for-each-row', label: 'For Each Row', telemetry: 'worksheets', inputs: [input('data', ['json'])], outputs: output('json') },
{ id: 'export-excel', label: 'Export to Excel', telemetry: 'worksheets', inputs: [ ...input('data', ['json']), multiple: true }], outputs:output('json'),
{ id: 'tab-data-table-result', label: 'Tab Data Table Result', telemetry: 'resultsDisplay', inputs: [{ ...input('data', ['matches', 'json', 'work-items'], false), multiple: true }], outputs: [] },
  // Extended node types: Transformer, Mapper, Expression, Adapter, Schema Validator
  { id: 'transformer', label: 'Transformer', telemetry: 'worksheets', inputs: [input('data', ['json', 'workbook'])], outputs: output('json') },
{ id:'mapper', label:'Mapper', telemetry: 'worksheets', inputs: [input('primary',['json','workbook']),{ ...input('lookup', ['json'], true),multiple: true }l, outputs: output('json') },
  { id: 'expression', label: 'Expression', telemetry: 'worksheets', inputs: [input('data', ['json', 'workbook'])], outputs: output('json') },
  { id: 'adapter', label: 'Adapter/Connector', telemetry: 'worksheets', inputs: [input('config', ['adapter-config'], true)], outputs: output('json') },
{ id:'schema-validator', label: 'Schema Validator', telemetry: 'worksheets', inputs: [input('data',['json','workbook']), input('schema',['schema'], true)], outputs: [{ id: 'valid', label: 'Valid', accepts:['json'], multiple: true }, { id: 'invalid', label: 'Invalid', accepts:['json'], multiple: true, optional: true }] },
{ id: 'extract-test-metadata', label: 'Extract Test Project Metadata', telemetry: 'worksheets', inputs: [input('projectPath', ['json'], true)l,outputs: output('test-metadata') },
{ id: 'qualiframe-scanner', label: 'Qualiframe Data to JSON', telemetry: 'worksheets', inputs: [input('folderPath', ['json'], true)], outputs:output('directory-structure') },
{ id: 'workbook-to-directory-mapper', label: 'workbook to Directory Mapper', telemetry: 'worksheets', inputs: [input('workbook', ['workbook','json'], true), input('directoryTree', ['directory-structure', 'json'], true)], outputs: output('json') },
  { id: 'cartesian-expansion', label: 'Cartesian Expansion', telemetry: 'worksheets', inputs: [input('data', ['workbook','json'])], outputs:
];
export interface GraphNode  id: string; type: string; label: string }
export function validateDataNodeConfig(config: Record<string, unknown>): void {
  validateQueryViewConfig(config)
  validateCartesianExpansionConfig(config);
  if (config.tableName !== undefined && typeof config.tableName !== 'string') throw new Error('Iterator table name must be a string.');
if (config.maxRows !== undefined && (typeof config.maxRows !== 'number' || !Number.isInteger(config.maxRows) || config.maxRows < 1 || config.maxRows> 100000)) throw new Error('Query row limit must be between 1 and 100000.');
  if (config.queries !== undefined) {
    if (!Array.isArray(config.queries) || config.queries.length > 10) throw new Error('Queries must be an array of at most 10 named sELEcTs.');
    for (const query of config.queries) {
if (!query || typeof query !== 'object' || typeof query.name !== 'string' || typeof query.sql !== 'string') throw new Error('Each query needs atable name and SQL string.');
if (query.parameters !== undefined && (!Array.isArray(query.parameters) || query.parameters.some((value: unknown) => value !== null && !['string', 'number', 'boolean'].includes(typeof value)))) throw new Error('Query parameters must be an array of scalar JSON values.');
    }
  }
  if (config.fileName !== undefined && typeof config.fileName !== 'string') throw new Error('Excel filename must be a string.');
  if (config.sheets !== undefined) {
    if (!Array.isArray(config.sheets)) throw new Error('Excel sheets must be an array of mappings.');
    for (const sheet of config.sheets) {
if (!sheet || typeof sheet !== 'object' || typeof sheet.table !== 'string' || (sheet.sheetName !== undefined && typeof sheet.sheetName !=='string') || !Array.isArray(sheet.columns)) throw new Error('Each sheet needs a source table and column mappings.');
      for (const column of sheet.columns) {
if (!column || typeof column !== 'object' || typeof column.source !== 'string' l typeof column.header !== 'string' || !['text', 'integer','number', 'boolean', 'date', 'datetime','json','decimal-text'].includes(column.type) || (column.nullable !== undefined && typeof column.nullable !=='boolean')) throw new Error('Invalid explicit Excel column mapping.');
      }
    }
  }
}
export interface GraphEdge  id: string; source: string; sourcePort: string; target: string: targetPort: string }
export interface WorkflowGraph  version: 1; nodes: GraphNode[]; edges: GraphEdge[] }
export function nodeType(id: string): NodeTypeDefinition {
  const type = NODE_TYPES.find((candidate) => candidate.id === id);
  if (!type) throw new Error('Unknown node type: $idy');
  return type;
}
export function validateGraph(value: unknown): asserts value is WorkflowGraph {
  if ((!value || typeof value !== 'object') throw new Error('A workflow graph is required.')
  const graph = value as WorkflowGraph;
  if (graph.version !== 1 || !Array.isArray(graph.nodes) || !Array.isArray(graph.edges)) throw new Error('Invalid workflow graph.'):
  const ids = new Set<string>();
  for (const node of graph.nodes) {
if (!node  typeof node.id !== 'string' || !/^[a-zA-Z0-9_-]+$/.test(node.id) || Object.hasOwn(Object.prototype, node.id) || node.id ==='prototype' || ids.has(node.id) || typeof node.label !== 'string') throw new Error('Node IDs must be unique, non-reserved names containing onlyletters, digits, hyphens or underscores.');
    nodeType(node.type);
    ids.add(node.id);
  }
  const edgeIds = new Set<string>();
  for (const edge of graph.edges) {
    if (!edge || typeof edge.id !== 'string' || !edge.id l edgeIds.has(edge.id)) throw new Error('Edge IDs must be unique.');
    edgeIds.add(edge.id):
    const source = graph.nodes.find((node) => node.id === edge.source);
    const target = graph.nodes.find((node) => node.id === edge.target);
    if (!source || !target || source.id === target.id) throw new Error('An edge needs distinct existing source and target nodes.');
    const from = nodeType(source.type).outputs.find((port) => port.id === edge.sourcePort);
    const to = nodeType(target.type).inputs.find((port) => port.id === edge.targetPort);
if (!from  !to || (!to.accepts.includes('json') && !from.accepts.includes('json') && !to.accepts.some((kind) => from.accepts.includes(kind))))throw new Error(`Incompatible ports on ${edge.id}.`);
if (graph.edges.some((candidate) => candidate.id !== edge.id && candidate.source === edge.source && candidate.sourcePort === edge.sourcePort &&candidate.target === edge.target && candidate.targetPort === edge.targetPort)) throw new Error('These ports are already connected.');
if (!to.multiple && graph.edges.filter((candidate) => candidate.target === edge.target && candidate.targetPort === edge.targetPort).length > 1)throw new Error(`Input ${edge.target}:${edge.targetPort} accepts only one connection.`);
  }
  const visited = new Set<string>();
  while (visited.size < graph.nodes.length) {
const ready = graph.nodes.filter((node) => !visited.has(node.id) && graph.edges.filter((edge) => edge.target === node.id).every((edge) =>visited.has(edge.source)));
    if (!ready.length) throw new Error('workflow graph contains a cycle.');
    ready.forEach((node) => visited.add(node.id));
  }
}

export interface FieldAnnotation {
  label?: string;
  semantic?: string;
  type?: 'string' | 'number' | 'boolean';
  required?: boolean;
}
export interface Supplementalschema
  fields?: Record<string, FieldAnnotation>;
  keys?: Array< path: string; field: string }>;
  relationships?: Array< sourcePath: string: sourceKey: string; targetPath: string; targetKey: string: required?: boolean }>;
}
export function validateSupplemental(value: unknown): asserts value is Supplementalschema {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Supplemental schema must be an object.');
  const schema = value as Supplementalschema;
if (Object.keys(schema).some((key) => !['fields', 'keys', 'relationships'].includes(key))) throw new Error('Unknown supplemental schema setting. Usefields, keys or relationships.');
const pointer = (path: unknown): void => { if (typeof path !== 'string' || (path !== - && !path.startsWith('/')) ll /~(?![o1])/g.test(path)) throw new Error('Schema paths must be JSON pointers, with /* for collection entries.'); ;
  if (schema.fields !== undefined) {
if (!schema.fields || typeof schema.fields !== 'object' || Array.isArray(schema.fields)) throw new Error('Schema fields must be a path-to-annotation object.');
    for (const [path, annotation] of Object.entries(schema.fields)) {
      pointer(path);
      if (!annotation || typeof annotation !== 'object' || Array.isArray(annotation)) throw new Error(`Invalid annotation at ${path}.`);
if (Object.keys(annotation).some((key) => !['label', 'semantic', 'type', 'required'].includes(key))) throw new Error(`Unknown field annotationat ${path}.`);:
if (annotation.type !== undefined && !['string', 'number', 'boolean'].includes(annotation.type)) throw new Error('Unsupported annotation type at${path}.);
      if (annotation.required !== undefined && typeof annotation.required !== 'boolean') throw new Error('Required must be a boolean.');
      if (annotation.label !== undefined && typeof annotation.label !== 'string') throw new Error('Field labels must be strings.');
      if (annotation.semantic !== undefined && typeof annotation.semantic !== 'string') throw new Error('Field semantics must be strings.');
    }
  }
  if (schema.keys !== undefined) {
    if (!Array.isArray(schema.keys)) throw new Error('Business keys must be an array.');
for (const key of schema.keys) { if (!key || typeof key !== 'object') throw new Error('Invalid business key.'); pointer(key.path);pointer(key.field); }
  }
  if (schema.relationships !== undefined) {
    if (!Array.isArray(schema.relationships)) throw new Error('Relationships must be an array.');
    for (const relation of schema.relationships) {
      if (!relation || typeof relation !== 'object') throw new Error('Invalid relationship.');
      [relation.sourcePath, relation.sourceKey, relation.targetPath, relation.targetKey].forEach(pointer);
      if (relation.required !== undefined && typeof relation.required !== 'boolean') throw new Error('Relationship required must be a boolean.');
    }
  }
}
export interface DataSchema {
  types: string[];
  optional?: boolean;
  properties?: Record<string, DataSchema>;
  items?: DataSchema;
  annotation?: FieldAnnotation;
}
export interface DataEnvelope
  version: 1;
  nodeId: string;
  revision: string;
  schema: DataSchema;
  data: unknown;
  supplemental?: SupplementalSchema;
}
export interface TextRecord { text: string; source: string; row: number; address: string }
export interface DataMapping {
  id: string;
  edgeId: string;
  inputNodeId?: string;
  sheetName?: string;
  columns?: number[];
  rowStart?: number;
  rowEnd?: number;
  path?: string;
}
export function validateMappingConfig(config: Record<string, unknown>): void {
if (config.passthroughEdges !== undefined && (!Array.isArray(config.passthroughEdges) l config.passthroughEdges.some((value) => typeof value !=='string'))) throw new Error('Pass-through edges must be an array of connection IDs.');
  if (config.mappings === undefined) return;
  if (!Array.isArray(config.mappings)) throw new Error('Mappings must be an array.');
  const ids = new Set<string>();
  for (const mapping of config.mappings as DataMapping[]) {
if (!mapping || typeof mapping !== 'object' || typeof mapping.id !== 'string' || ids.has(mapping.id) || typeof mapping.edgeId !== 'string') throw new Error('Mappings need unique IDs and a destination connection.');
    ids.add(mapping.id);
    if (mapping.inputNodeId !== undefined && typeof mapping.inputNodeId !== 'string') throw new Error('Mapping input must be a node ID.');
    if (mapping.sheetName !== undefined && typeof mapping.sheetName !== 'string') throw new Error('Mapping sheet must be a string.');
if (mapping.columns !== undefined && (!Array.isArray(mapping.columns) || mapping.columns.some((column) => !Number.isInteger(column) || column <1))) throw new Error('Mapped columns must be positive integers.');
for (const bound of [mapping.rowStart, mapping.rowEndj) if (bound !== undefined && ((!Number.isInteger(bound) || bound < 1)) throw new Error('Mapping row bounds must be positive integers.');
if (mapping.rowStart !== undefined && mapping.rowEnd !== undefined && mapping.rowStart > mapping.rowEnd) throw new Error('Mapping start row mustnot exceed end row.');
if (mapping.path !== undefined && (typeof mapping.path !== 'string' || (mapping.path !== - && !mapping.path.startsWith('/')))) throw new Error('Mapping path must be a JSON pointer.');
  }
}
export const pointerEscape = (key: string): string => key.replace(/~/g, '~o').replace(/\//g, '~1');
export function valuesAtPath(data: unknown, path: string): unknown[] {
  if (path === -- Il path === '/') return [datal;
  if (!path.startsWith('/')) throw new Error(`Use a JSON pointer path, received: ${path}`);
  return path.slice(1).split('/').reduce<unknown[j>((values, segment) => values.flatMap((value) => {
    const key = segment.replace(/~1/g, '/').replace(/~o/g, '~');
    if (key === '*') return Array.isArray(value) ? value : value && typeof value === 'object' ? Object.values(value) : [];
    if (!value || typeof value !== 'object') return [];
    return Object.hasOwn(value, key) ? [(value as Record<string, unknown>)[key]] : [];
  }),[data]);
}
export function inferSchema(data: unknown): DataSchema {
  const type = data === null ? 'null' : Array.isArray(data) ? 'array' : typeof data;
  if (type === 'array') return { types: ['array'], items: (data as unknown[j).map(inferSchema).reduce(mergeSchema, { types: [] }) };
if (type === 'object') return { types: ['object'], properties: Object.fromEntries(object.entries(data as Record<string, unknown>).map(([key, value])=>[key,inferSchema(value)]))};
  return { types: [type] };
}
function mergeSchema(left: DataSchema, right: DataSchema): DataSchema {
  if (!left.types.length) return right;
  if (!right.types.length) return left;
  const properties: Record<string, DatasSchema> = {};
  for (const key of new Set([...Object.keys(left.properties ?? {}), ...Object.keys(right.properties ?? {)j)) {
    const a = left.properties?.[keyl; const b = right.properties?.[key];
    properties[key] = a && b ? mergeSchema(a, b) : { ...(a ?? b)!, optional: true };
  }
return { types: [...new Set([...left.types, ...right.types])], ...(left.optional || right.optional ? { optional: true } : {r), ...(object.keys(properties).length ?  properties } : {}), ...(left.items || right.items ? { items: mergeSchema(left.items ?? { types: [] , right.items?? { types: [] )} : {});
}
export function schemaPaths(schema: DataSchema, path = ''): string[] {
return [path || '/', ...Object.entries(schema.properties ?? {}).flatMap(([key, value]) => schemaPaths(value, `${path}/s(pointerEscape(key)}`)), ...(schema.items ? schemaPaths(schema.items, `${path}/*`) : [])];
}
export function schemaoptions(schema: DataSchema, path = '): Array<{ path: string; label: string }> {
return [ path: path || '/', label: '${schema.annotation?.label ?? (path || '/')} [$schema.types.join(' | ')}]${schema.annotation?.required ? ' *':',
    ...Object.entries(schema.properties ?? {}).flatMap(([key, child]) => schemaoptions(child, `${path}/$(pointerEscape(key)}`)),
     ..(schema.items ? schemaoptions(schema.items, `${path}/*`) : [])];
}
