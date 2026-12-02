import assert from 'node:assert/strict';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { WorkflowDatabase } from './database.js';
import { createWorkflow, deleteWorkflowById, exportWorkflow, listWorkflows, renameWorkflowById, selectWorkflow } from './workflow-workspaces.js';
import { envelope, latestArtifact, latestArtifactSummaries, loadGraph, saveArtifact, saveGraph } from './workflow-store.js';
import { historyState } from './workflow-history.js';
import { databaseObjects, nodeDatabaseObjects } from './sqlite-query.js';
import { workflowDirectory } from './workflow-databases.js';
import { readdir } from 'node:fs/promises';

test('workspaces preserve the original editor, isolate new graphs, and round trip portable definitions', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-workspaces-'));
  const database = await WorkflowDatabase.open(path.join(directory, 'test.db'));
  try {
    const original = await loadGraph(database);
    await database.saveNodeConfig(original.nodes[0].id, { enabled: true });
    await database.saveNodePosition(original.nodes[0].id, 12, 34);
    const mainRun = await database.createRun('original');
    await saveArtifact(database, mainRun, envelope('shared-id', ['main output']), 'main');
    assert.equal((await listWorkflows(database)).activeId, 'main');
    const sandbox = await createWorkflow(database, 'Figma sandbox');
    assert.deepEqual((await loadGraph(database)).nodes, []);
    assert.deepEqual(await database.getNodeConfigs(), {});
    assert.equal(await latestArtifact(database, 'shared-id'), null);
    assert.deepEqual(await latestArtifactSummaries(database), {});
    assert.equal((await database.getLatestRunSummary()).run, undefined);
    const sandboxRun = await database.createRun('sandbox');
    await saveArtifact(database, sandboxRun, envelope('shared-id', ['sandbox output']), 'sandbox');
    await saveGraph(database, { version: 1, nodes: [{ id: 'test', type: 'persist-json', label: 'Test' }], edges: [] });
    assert.equal((await historyState(database)).canUndo, true);
    const document = await exportWorkflow(database);
    await selectWorkflow(database, 'main');
    assert.deepEqual(await loadGraph(database), original);
    assert.deepEqual((await latestArtifact(database, 'shared-id'))?.data, ['main output']);
    assert.equal((await database.getLatestRunSummary()).run?.id, mainRun);
    assert.deepEqual((await database.getNodeConfigs())[original.nodes[0].id], { enabled: true });
    assert.deepEqual((await database.getNodePositions())[original.nodes[0].id], { x: 12, y: 34 });
    assert.equal((await database.get<{ workflow_id: string }>('SELECT workflow_id FROM workflow_runs WHERE id=?', [mainRun]))?.workflow_id, 'main');
    await selectWorkflow(database, sandbox);
    assert.equal((await historyState(database)).canUndo, true);
    const imported = await createWorkflow(database, 'Imported sandbox', document);
    assert.notEqual(imported, sandbox);
    assert.deepEqual((await exportWorkflow(database)).graph, document.graph);
    await assert.rejects(createWorkflow(database, 'Bad', { ...document, version: 2 }), /Unsupported/);
    await assert.rejects(createWorkflow(database, 'Bad config', { ...document, configs: { test: { queries: 'not-an-array' } } }), /Queries/);
    assert.equal(await database.activeWorkflowId(), imported);
    await renameWorkflowById(database, imported, 'Renamed sandbox');
    assert.equal((await listWorkflows(database)).workflows.find(w => w.id === imported)?.name, 'Renamed sandbox');
    await database.saveWorkflowOptions({ filtersOpen: false, resultsTab: 'view:custom' });
    assert.deepEqual(await database.getWorkflowOptions(), { filtersOpen: false, resultsTab: 'view:custom' });
    const afterDelete = await deleteWorkflowById(database, imported);
    assert.equal(afterDelete.activeId, 'main');
    assert.equal((await listWorkflows(database)).workflows.some(w => w.id === imported), false);
    await assert.rejects(deleteWorkflowById(database, 'main'), /Main workflow cannot be deleted/);
  } finally { await database.close(); await rm(directory, { recursive: true, force: true }); }
});

test('renaming a workflow updates its database schema/file moniker, preserves node data, and cleanly handles orphaned IDs and deletion', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-rename-delete-'));
  const filePath = path.join(directory, 'workflow.db');
  const database = await WorkflowDatabase.open(filePath);
  try {
    const workflowId = await createWorkflow(database, 'new workbook 3');
    const initialCatalog = await listWorkflows(database);
    const created = initialCatalog.workflows.find(w => w.id === workflowId)!;
    assert.equal(created.schema_name, 'new_workbook_3');
    assert.equal(created.database_file, 'new_workbook_3.db');

    await saveGraph(database, {
      version: 1,
      nodes: [
        { id: 'convert-1', type: 'convert-workbook-to-json', label: 'Convert Workbook to JSON' },
        { id: 'tab-1', type: 'tab-data-table-result', label: 'Tab Data Table Result' },
      ],
      edges: [
        { id: 'e1', source: 'convert-1', sourcePort: 'output', target: 'tab-1', targetPort: 'data' },
      ],
    });
    await database.saveNodeConfig('convert-1', { selectedFile: 'LifeeAppWebAutomation-UAF.xlsx' });
    const runId = await database.createRun('LifeeAppWebAutomation-UAF.xlsx');
    await saveArtifact(database, runId, envelope('convert-1', [{ row: 1 }]), 'rev-1');

    const renamed = await renameWorkflowById(database, workflowId, 'LifeeAppWebAutomation-UAF');
    assert.equal(renamed.id, workflowId);
    assert.equal(renamed.name, 'LifeeAppWebAutomation-UAF');
    assert.equal(renamed.schema_name, 'lifeeappwebautomation_uaf');
    assert.equal(renamed.database_file, 'lifeeappwebautomation_uaf.db');

    const filesAfterRename = await readdir(workflowDirectory(filePath));
    assert.ok(filesAfterRename.includes('lifeeappwebautomation_uaf.db'));
    assert.ok(!filesAfterRename.includes('new_workbook_3.db'));

    const objects = await databaseObjects(filePath);
    const convertTables = nodeDatabaseObjects('convert-workbook-to-json', {}, objects);
    const tabTables = nodeDatabaseObjects('tab-data-table-result', {}, objects);
    assert.equal(convertTables[0]?.schema, 'lifeeappwebautomation_uaf');
    assert.equal(convertTables[0]?.workflowName, 'LifeeAppWebAutomation-UAF');
    assert.equal(tabTables[0]?.schema, 'lifeeappwebautomation_uaf');
    assert.equal(tabTables[0]?.workflowName, 'LifeeAppWebAutomation-UAF');

    // Renaming via a stale/orphaned client UUID while this workflow is active targets the active workflow
    const orphanedUuid = 'f0d2c4f6-e84a-4016-afd2-cb0938ee3bdf';
    const renamedBack = await renameWorkflowById(database, orphanedUuid, 'new workbook 3');
    assert.equal(renamedBack.id, workflowId);
    assert.equal(renamedBack.name, 'new workbook 3');
    assert.equal(renamedBack.schema_name, 'new_workbook_3');
    assert.equal(renamedBack.database_file, 'new_workbook_3.db');

    // Deleting via the orphaned UUID or real ID deletes cleanly without SQLITE_MISUSE
    const deleted = await deleteWorkflowById(database, orphanedUuid);
    assert.equal(deleted.activeId, 'main');
    assert.equal((await listWorkflows(database)).workflows.some(w => w.id === workflowId), false);

    // Repeating delete with an already-deleted orphaned UUID while main is active is idempotent and does not close/misuse the DB
    const deletedAgain = await deleteWorkflowById(database, orphanedUuid);
    assert.equal(deletedAgain.activeId, 'main');
  } finally {
    await database.close();
    await rm(directory, { recursive: true, force: true });
  }
});
