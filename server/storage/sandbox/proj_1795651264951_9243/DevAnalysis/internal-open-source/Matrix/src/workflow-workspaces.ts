import { randomUUID } from 'node:crypto';
import { WorkflowDatabase } from './database.js';
import { loadGraph } from './workflow-store.js';
import { validateDataNodeConfig, validateGraph, validateSupplemental, type WorkflowGraph } from './workflow-model.js';
import { validateFigmaAnnotations } from './figma-model.js';

interface EditorState {
  graph: WorkflowGraph;
  configs: Record<string, Record<string, unknown>>;
  positions: Record<string, { x: number; y: number }>;
  edits: Array<{ id: number; label: string; before_json: string; after_json: string; created_at: string }>;
  cursor: string;
}
export interface WorkflowDocument {
  format: 'matrix-workflow';
  version: 1;
  name: string;
  graph: WorkflowGraph;
  configs: EditorState['configs'];
  positions: EditorState['positions'];
}
async function initialize(database: WorkflowDatabase): Promise<void> {
  await loadGraph(database);
}
async function capture(database: WorkflowDatabase): Promise<EditorState> {
  return {
    graph: await loadGraph(database), configs: await database.getNodeConfigs(), positions: await database.getNodePositions(),
    edits: await database.all('SELECT id,label,before_json,after_json,created_at FROM workflow_edits ORDER BY id'),
    cursor: await database.getSyncState('workflow:edit-cursor') ?? '0',
  };
}
function nameOf(value: unknown): string {
  if (typeof value !== 'string' || !value.trim() || value.trim().length > 120) throw new Error('Workflow name must contain 1 to 120 characters.');
  return value.trim();
}
export function validateWorkflowDocument(value: unknown): WorkflowDocument {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Expected a workflow document.');
  const document = value as WorkflowDocument;
  if (document.format !== 'matrix-workflow' || document.version !== 1) throw new Error('Unsupported workflow document format or version.');
  nameOf(document.name);
  validateGraph(document.graph);
  for (const field of ['configs', 'positions'] as const) {
    if (!document[field] || typeof document[field] !== 'object' || Array.isArray(document[field])) throw new Error(`Workflow ${field} must be an object.`);
    for (const id of Object.keys(document[field])) if (!document.graph.nodes.some(node => node.id === id)) throw new Error(`Unknown workflow node: ${id}`);
  }
  for (const config of Object.values(document.configs)) {
    if (!config || typeof config !== 'object' || Array.isArray(config)) throw new Error('Node configuration must be an object.');
    if (config.supplementalSchema !== undefined) validateSupplemental(config.supplementalSchema);
    if (config.annotations !== undefined) validateFigmaAnnotations(config.annotations);
    validateDataNodeConfig(config);
  }
  for (const point of Object.values(document.positions)) if (!point || !Number.isFinite(point.x) || !Number.isFinite(point.y) || point.x < 0 || point.y < 0) throw new Error('Invalid workflow node position.');
  return document;
}
export async function listWorkflows(database: WorkflowDatabase) {
  await initialize(database);
  return {
    activeId: await database.activeWorkflowId(),
    workflows: await database.all<{ id: string; name: string; schema_name: string; database_file: string; created_at: string; updated_at: string }>(
      'SELECT id, name, schema_name, database_file, created_at, updated_at FROM catalog.workflows ORDER BY created_at, id'
    ),
  };
}
export async function selectWorkflow(database: WorkflowDatabase, id: string): Promise<void> {
  await initialize(database);
  if (id !== await database.activeWorkflowId()) await database.selectWorkspace(id);
}
export async function createWorkflow(database: WorkflowDatabase, name: unknown, imported?: unknown): Promise<string> {
  const validName = nameOf(name);
  const document = imported === undefined ? undefined : validateWorkflowDocument(imported);
  await initialize(database);
  const id = randomUUID();
  const state: EditorState = {
    graph: document?.graph ?? { version: 1, nodes: [], edges: [] }, configs: document?.configs ?? {}, positions: document?.positions ?? {}, edits: [], cursor: '0',
  };
  await database.createWorkspace(id, validName, state);
  return id;
}
export async function exportWorkflow(database: WorkflowDatabase): Promise<WorkflowDocument> {
  await initialize(database);
  const state = await capture(database);
  const workflow = await database.get<{ name: string }>('SELECT name FROM catalog.workflows WHERE id=?', [await database.activeWorkflowId()]);
  const ids = new Set(state.graph.nodes.map(node => node.id));
  return { format: 'matrix-workflow', version: 1, name: workflow!.name, graph: state.graph,
    configs: Object.fromEntries(Object.entries(state.configs).filter(([id]) => ids.has(id))),
    positions: Object.fromEntries(Object.entries(state.positions).filter(([id]) => ids.has(id))),
  };
}
export async function renameWorkflowById(database: WorkflowDatabase, id: string, name: unknown): Promise<{ id: string; name: string; schema_name: string; database_file: string }> {
  const validName = nameOf(name);
  await initialize(database);
  const updated = await database.renameWorkspace(id, validName);
  return { id: updated.id, name: updated.name, schema_name: updated.schema_name, database_file: updated.database_file };
}
export async function deleteWorkflowById(database: WorkflowDatabase, id: string): Promise<{ activeId: string }> {
  await initialize(database);
  const activeId = await database.deleteWorkspace(id);
  return { activeId };
}
