import { WorkflowDatabase } from './database.js';
import { DEFAULT_GRAPH } from './workflow-definition.js';
import { validateGraph, type WorkflowGraph } from './workflow-model.js';

interface WorkflowSnapshot {
  graph: WorkflowGraph;
  configs: Record<string, Record<string, unknown>>;
  positions: Record<string, { x: number; y: number }>;
}
const CURSOR_KEY = 'workflow:edit-cursor';
async function cursor(database: WorkflowDatabase): Promise<number> {
  const value = Number(await database.getSyncState(CURSOR_KEY) ?? '0');
  if (!Number.isSafeInteger(value) || value < 0) throw new Error('Workflow edit history cursor is invalid.');
  return value;
}
async function snapshot(database: WorkflowDatabase): Promise<WorkflowSnapshot> {
  const saved = await database.getSyncState('workflow:graph:v1');
  const graph: unknown = saved ? JSON.parse(saved) : DEFAULT_GRAPH;
  validateGraph(graph);
  return { graph, configs: await database.getNodeConfigs(), positions: await database.getNodePositions() };
}
export async function historyState(database: WorkflowDatabase) {
  const current = await cursor(database);
  const undo = await database.get<{ label: string }>('SELECT label FROM workflow_edits WHERE id<=? ORDER BY id DESC LIMIT 1', [current]);
  const redo = await database.get<{ label: string }>('SELECT label FROM workflow_edits WHERE id>? ORDER BY id LIMIT 1', [current]);
  return { canUndo: Boolean(undo), canRedo: Boolean(redo), undoLabel: undo?.label ?? null, redoLabel: redo?.label ?? null };
}
export async function fullHistory(database: WorkflowDatabase) {
  const current = await cursor(database);
  const all = await database.all<{ id: number; label: string; created_at: string }>('SELECT id, label, created_at FROM workflow_edits ORDER BY id');
  return {
    currentId: current,
    entries: all.map(entry => ({
      id: entry.id,
      label: entry.label,
      createdAt: entry.created_at,
      isCurrent: entry.id === current,
    })),
  };
}
export async function restoreToHistory(database: WorkflowDatabase, targetId: number): Promise<void> {
  await database.exec('BEGIN IMMEDIATE');
  try {
    const target = await database.get<{ id: number; before_json: string; after_json: string }>(
      'SELECT id,before_json,after_json FROM workflow_edits WHERE id=?', [targetId]);
    if (!target) throw Object.assign(new Error('History entry not found.'), { status: 404 });
    const state = JSON.parse(target.after_json) as WorkflowSnapshot;
    validateGraph(state.graph);
    await database.setSyncState('workflow:graph:v1', JSON.stringify(state.graph));
    await database.run('DELETE FROM node_configs');
    for (const [id, config] of Object.entries(state.configs)) await database.saveNodeConfig(id, config);
    await database.run('DELETE FROM node_positions');
    for (const [id, position] of Object.entries(state.positions)) await database.saveNodePosition(id, position.x, position.y);
    await database.setSyncState(CURSOR_KEY, String(targetId));
    await database.exec('COMMIT');
  } catch (error) { await database.exec('ROLLBACK'); throw error; }
}
export async function editWorkflow(database: WorkflowDatabase, label: string, action: () => Promise<void>): Promise<void> {
  await database.exec('BEGIN IMMEDIATE');
  try {
    const before = JSON.stringify(await snapshot(database));
    await action();
    const after = JSON.stringify(await snapshot(database));
    if (before !== after) {
      await database.run('DELETE FROM workflow_edits WHERE id>?', [await cursor(database)]);
      const id = await database.run('INSERT INTO workflow_edits(label,before_json,after_json,created_at) VALUES (?,?,?,?)', [label, before, after, new Date().toISOString()]);
      await database.setSyncState(CURSOR_KEY, String(id));
    }
    await database.exec('COMMIT');
  } catch (error) { await database.exec('ROLLBACK'); throw error; }
}
export async function moveHistory(database: WorkflowDatabase, direction: 'undo' | 'redo'): Promise<void> {
  await database.exec('BEGIN IMMEDIATE');
  try {
    const current = await cursor(database);
    const entry = await database.get<{ id: number; before_json: string; after_json: string }>(direction === 'undo'
      ? 'SELECT id,before_json,after_json FROM workflow_edits WHERE id<=? ORDER BY id DESC LIMIT 1'
      : 'SELECT id,before_json,after_json FROM workflow_edits WHERE id>? ORDER BY id LIMIT 1', [current]);
    if (!entry) throw Object.assign(new Error(`No workflow change is available to ${direction}.`), { status: 409 });
    const state = JSON.parse(direction === 'undo' ? entry.before_json : entry.after_json) as WorkflowSnapshot;
    validateGraph(state.graph);
    await database.setSyncState('workflow:graph:v1', JSON.stringify(state.graph));
    await database.run('DELETE FROM node_configs');
    for (const [id, config] of Object.entries(state.configs)) await database.saveNodeConfig(id, config);
    await database.run('DELETE FROM node_positions');
    for (const [id, position] of Object.entries(state.positions)) await database.saveNodePosition(id, position.x, position.y);
    const previous = await database.get<{ id: number }>('SELECT MAX(id) AS id FROM workflow_edits WHERE id<?', [entry.id]);
    await database.setSyncState(CURSOR_KEY, String(direction === 'redo' ? entry.id : previous?.id ?? 0));
    await database.exec('COMMIT');
  } catch (error) { await database.exec('ROLLBACK'); throw error; }
}
