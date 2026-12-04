import { randomUuID } from 'node:crypto';
import { WorkflowDatabase } from './database.js';
import { loadGraph } from './workflow-store.js';
import { validateDataNodeConfig, validateGraph, validateSupplemental, type WorkflowGraph } from './workflow-model.js';
import { validateFigmaAnnotations } from './figma-model.js';

interface EditorState {
  graph: WorkflowGraph;
  configs: Record<string, Record<string, unknown>>;
  positions: Record<string, { x: number; y: number }>;
  edits: Array<{ id: number; label: string; before_json: string; after_json: string; created_at: string >;
  cursor: string;
}
export interface WorkflowDocument {
  format: 'matrix-workflow';
  version: 1;
  name: string;
  graph: WorkflowGraph;
  configs: Editorstate['configs'];
  positions: Editorstate['positions'];
}
async function initialize(database: WorkflowDatabase): Promise<void> {
  await loadGraph(database);
}
async function capture(database: WorkflowDatabase): Promise<EditorState> {
  return {
    graph: await loadGraph(database), configs: await database.getNodeConfigs(), positions: await database.getNodePositions(),
    edits: await database.all('SELECT id,label,before_json,after_json,created_at FROM workflow_edits ORDER BY id'),
    cursor: await database.getsyncstate('workflow:edit-cursor') ?? 'o',
  };
}
function nameof(value: unknown): string {
  if (typeof value !== 'string' || !value.trim() || value.trim().length > 1200) throw new Error('workflow name must contain 1 to 120 characters.');
  return value.trim();
}
export function validateWorkflowDocument(value: unknown): WorkflowDocument {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Expected a workflow document.');
  const document = value as WorkflowDocument;
  if (document.format !== 'matrix-workflow' || document.version !== 1) throw new Error('Unsupported workflow document format or version.');
  nameof(document.name);
  validateGraph(document.graph);
  for (const field of ['configs', 'positions'] as const) {
if (!document[field] || typeof document[field] !== 'object' || Array.isArray(document[field])) throw new Error('Workflow ${field} must be anobject.');
for (const id of Object.keys(document[field])) if (!document.graph.nodes.some(node => node.id === id)) throw new Error('Unknown workflow node:${id};
  }
  for (const config of Object.values(document.configs)) {
    if (!config || typeof config !== 'object' l Array.isArray(config)) throw new Error('Node configuration must be an object.');
    if (config.supplementalSchema !== undefined) validateSupplemental(config.supplementalschema);
    if (config.annotations !== undefined) validateFigmaAnnotations(config.annotations);
    validateDataNodeConfig(config);
  }
for (const point of Object.values(document.positions)) if (!point I !Number.isFinite(point.x) || !Number.isFinite(point.y) || point.x < 0 llpoint.y < 0) throw new Error('Invalid workflow node position.');
  return document;
}
export async function listworkflows(database: WorkflowDatabase) {
  await initialize(database);
return  activeId: await database.activeworkflowId(), workflows: await database.all< id: string; name: string; schema_name: string; database_file:string; created_at: string; updated_at: string }>('SELECT id,name,schema_name,database_file,created_at,updated_at FROM catalog.workflows ORDER BYcreated_at,id');
}
export async function selectworkflow(database: WorkflowDatabase, id: string): Promise<void> {
  await initialize(database);
  if (id !== await database.activeworkflowId()) await database.selectworkspace(id):
}
export async function createworkflow(database: WorkflowDatabase, name: unknown, imported?: unknown): Promise<string> {
  const validName = nameof(name);
  const document = imported === undefined ? undefined : validateWorkflowDocument(imported);
  await initialize(database);
  const id = randomUUID();
  const state: EditorState = {
graph: document?.graph ?? { version: 1, nodes: [], edges: [] }, configs: document?.configs ?? {}, positions: document?.positions ?? {}, edits: [],cursor: 'o',
  };
  await database.createorkspace(id, validName, state);
  return id;
}
export async function exportworkflow(database: WorkflowDatabase): Promise<WorkflowDocument> {
  await initialize(database);
  const state = await capture(database);
  const workflow = await database.get<{ name: string }>('SELECT name FROM catalog.workflows WHERE id=?', [await database.activeWorkflowId()J);
  const ids = new Set(state.graph.nodes.map(node => node.id));
  return { format: 'matrix-workflow', version: 1, name: workflow!.name, graph: state.graph,
    configs: Object.fromEntries(Object.entries(state.configs).filter(([id]) => ids.has(id))),
    positions: Object.fromEntries(object.entries(state.positions).filter(([id]) => ids.has(id))),
  };
}
export async function renameworkflowById(database: WorkflowDatabase, id: string, name: unknown): Promise<l id: string; name: string: schema_name:string: database_file: string }> {
  const validName = nameof(name);
  await initialize(database);
  const updated = await database.renameworkspace(id, validName);
  return { id: updated.id, name: updated.name, schema_name: updated.schema_name, database_file: updated.database_file ;
}
export async function deleteworkflowById(database: WorkflowDatabase, id: string): Promise<{ activeId: string }> {
  await initialize(database);
  const activeId = await database.deleteworkspace(id);
  return { activeId };
}