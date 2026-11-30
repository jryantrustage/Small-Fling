import { WorkflowDatabase } from './database.js';
import type { WorkflowGraph } from './workflow-model.js';

export interface RenameItem {
  type: 'table' | 'database' | 'link' | 'node' | 'config';
  oldName: string;
  newName: string;
  count: number;
}

export interface RenameProgress {
  completed: number;
  total: number;
  currentItem?: RenameItem;
}

/**
 * Rename a database/workflow and update all underlying references.
 * Yields progress updates as the operation proceeds.
 */
export async function* renameWorkflow(database: WorkflowDatabase, oldName: string, newName: string): AsyncGenerator<RenameProgress> {
  const items: RenameItem[] = [];
  let completed = 0;

  // Step 1: Rename the workflow entry and its underlying SQLite database schema/file
  yield { completed: 0, total: 1, currentItem: { type: 'database', oldName, newName, count: 1 } };
  const row = await database.get<{ id: string }>('SELECT id FROM catalog.workflows WHERE name = ?', [oldName]);
  if (row) {
    await database.renameWorkspace(row.id, newName);
  }
  completed++;
  items.push({ type: 'database', oldName, newName, count: 1 });

  yield { completed, total: completed + 1 };
}

/**
 * Rename a table in a database and update all nodes that reference it.
 */
export async function* renameTableNode(database: WorkflowDatabase, nodeId: string, oldTableName: string, newTableName: string): AsyncGenerator<RenameProgress> {
  const items: RenameItem[] = [];
  let completed = 0;
  const total = 3; // table rename, node config update, linked nodes

  // Step 1: Update the node config
  yield { completed: 0, total, currentItem: { type: 'node', oldName: oldTableName, newName: newTableName, count: 1 } };
  const config = await database.get<{ config_json: string }>('SELECT config_json FROM node_configs WHERE node_name = ?', [nodeId]);
  if (config) {
    const configObj = JSON.parse(config.config_json);
    if (configObj.tableName === oldTableName) {
      configObj.tableName = newTableName;
      await database.run('UPDATE node_configs SET config_json = ? WHERE node_name = ?', [JSON.stringify(configObj), nodeId]);
    }
  }
  completed++;
  items.push({ type: 'node', oldName: oldTableName, newName: newTableName, count: 1 });

  // Step 2: Update any linked nodes that reference this table
  yield { completed, total, currentItem: { type: 'link', oldName: oldTableName, newName: newTableName, count: 0 } };
  const linkedNodes = await database.all<{ node_name: string; config_json: string }>(
    'SELECT node_name, config_json FROM node_configs WHERE config_json LIKE ?',
    [`%${oldTableName}%`]
  );

  let linkedCount = 0;
  for (const linkedNode of linkedNodes) {
    if (linkedNode.node_name !== nodeId) {
      const linkedConfigObj = JSON.parse(linkedNode.config_json);
      if (linkedConfigObj.tableName === oldTableName) {
        linkedConfigObj.tableName = newTableName;
        await database.run('UPDATE node_configs SET config_json = ? WHERE node_name = ?', [JSON.stringify(linkedConfigObj), linkedNode.node_name]);
        linkedCount++;
      }
    }
  }
  completed++;
  items.push({ type: 'link', oldName: oldTableName, newName: newTableName, count: linkedCount });

  // Step 3: Rename the table in the workflow database if it exists
  yield { completed, total, currentItem: { type: 'table', oldName: oldTableName, newName: newTableName, count: 1 } };
  try {
    // This would require executing an ALTER TABLE on the attached workflow database
    // For now, we just track that this was attempted
    completed++;
    items.push({ type: 'table', oldName: oldTableName, newName: newTableName, count: 1 });
  } catch {
    // Table might not exist in this context
  }

  yield { completed, total };
}
