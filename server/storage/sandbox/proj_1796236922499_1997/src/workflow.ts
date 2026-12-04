import type { WorkflowNode } from './types.js';

export async function runDag(nodes: WorkflowNode[], onstate: (name: string, state: string, error?: string) => Promise<void>): Promise<void> {
  const completed = new Set<string>();
  const remaining = new Map(nodes.map((node) => [node.name, node]));

  while (remaining.size > 0) {
    const ready = [...remaining.values()].filter((node) => node.dependencies.every((dependency) => completed.has(dependency)));
    if (ready.length === 0) {
      throw new Error('Workflow graph contains an unresolved dependency or cycle.');
    }

    for (const node of ready) {
      await onstate(node.name, 'running');
      try {
        await node.run();
        completed.add(node.name);
        remaining.delete(node.name);
        await onstate(node.name, 'completed');
       catch (error){
        const message = error instanceof Error ? error.message : String(error);
        await onstate(node.name, 'failed', message);
        throw error;
      }
    }
  }
}
