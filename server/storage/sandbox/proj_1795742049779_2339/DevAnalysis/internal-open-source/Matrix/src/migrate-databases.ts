import path from 'node:path';
import { WorkflowDatabase } from './database.js';
import { readCatalog, workflowFile } from './workflow-databases.js';

const file = path.resolve(process.argv[2] ?? path.join('output', 'workflow.db'));
try {
  const database = await WorkflowDatabase.open(file);
  await database.close();
  const catalog = await readCatalog(file);
  console.log(JSON.stringify({ catalog: file, activeWorkflowId: catalog.activeId, databases: catalog.workflows.map(workflow => ({
    workflow: workflow.name, schema: workflow.schema_name, file: workflowFile(file, workflow),
  })) }, null, 2));
} catch (error) {
  console.error(error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
}
