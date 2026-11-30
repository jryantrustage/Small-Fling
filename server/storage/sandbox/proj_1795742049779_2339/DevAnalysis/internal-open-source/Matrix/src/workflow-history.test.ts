import assert from 'node:assert/strict';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { WorkflowDatabase } from './database.js';
import { DEFAULT_GRAPH } from './workflow-definition.js';
import { editWorkflow, historyState, moveHistory } from './workflow-history.js';
import { loadGraph, saveGraph } from './workflow-store.js';
test('undo restores removed nodes, all edges, configuration and position; redo survives restart', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-undo-'));
  const file = path.join(directory, 'workflow.db');
  let database = await WorkflowDatabase.open(file);
  try {
    await loadGraph(database);
    await database.saveNodeConfig('upsert-work-items', { contentBatchSize: 123 });
    await database.saveNodePosition('upsert-work-items', 120, 80);
    const removed = { ...DEFAULT_GRAPH, nodes: DEFAULT_GRAPH.nodes.filter((node) => node.id !== 'upsert-work-items'), edges: DEFAULT_GRAPH.edges.filter((edge) => edge.source !== 'upsert-work-items' && edge.target !== 'upsert-work-items') };
    await saveGraph(database, removed);
    assert.equal((await historyState(database)).canUndo, true);
    await moveHistory(database, 'undo');
    assert.deepEqual(await loadGraph(database), DEFAULT_GRAPH);
    assert.deepEqual((await database.getNodeConfigs())['upsert-work-items'], { contentBatchSize: 123 });
    assert.deepEqual((await database.getNodePositions())['upsert-work-items'], { x: 120, y: 80 });
    await database.close();
    database = await WorkflowDatabase.open(file);
    assert.equal((await historyState(database)).canRedo, true);
    await moveHistory(database, 'redo');
    assert.deepEqual(await loadGraph(database), removed);
    await moveHistory(database, 'undo');
    await editWorkflow(database, 'Configuring cache', () => database.saveNodeConfig('upsert-work-items', { contentBatchSize: 200 }));
    assert.equal((await historyState(database)).canRedo, false);
    await editWorkflow(database, 'Moving cache', () => database.saveNodePosition('upsert-work-items', 300, 200));
    await moveHistory(database, 'undo');
    assert.deepEqual((await database.getNodePositions())['upsert-work-items'], { x: 120, y: 80 });
    await moveHistory(database, 'undo');
    assert.deepEqual((await database.getNodeConfigs())['upsert-work-items'], { contentBatchSize: 123 });
    await assert.rejects(moveHistory(database, 'undo'), /No workflow change/);
  } finally { await database.close(); await rm(directory, { recursive: true, force: true }); }
});
test('node creation and position form one edit and failed edits roll back without altering history', async () => {
  const database = await WorkflowDatabase.open(':memory:');
  try {
    await loadGraph(database);
    const graph = { ...DEFAULT_GRAPH, nodes: [...DEFAULT_GRAPH.nodes, { id: 'new', type: 'persist-json', label: 'New' }] };
    await saveGraph(database, graph, { new: { x: 400, y: 300 } });
    await moveHistory(database, 'undo');
    assert.deepEqual(await loadGraph(database), DEFAULT_GRAPH);
    assert.equal((await database.getNodePositions()).new, undefined);
    const entries = await database.get<{ count: number }>('SELECT COUNT(*) AS count FROM workflow_edits');
    await saveGraph(database, DEFAULT_GRAPH);
    assert.deepEqual(await database.get('SELECT COUNT(*) AS count FROM workflow_edits'), entries);
    assert.equal((await historyState(database)).canRedo, true);
    await moveHistory(database, 'redo');
    assert.deepEqual((await database.getNodePositions()).new, { x: 400, y: 300 });
    const before = await historyState(database);
    await assert.rejects(editWorkflow(database, 'Invalid edit', async () => { await database.saveNodePosition('new', 10, 20); throw new Error('Aborted'); }), /Aborted/);
    assert.deepEqual((await database.getNodePositions()).new, { x: 400, y: 300 });
    assert.deepEqual(await historyState(database), before);
  } finally { await database.close(); }
});
