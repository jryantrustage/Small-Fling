import type { WorkflowNodeDefinition } from './types.js';

export interface NodePosition {
  x: number;
  y: number;
}

const COLUMN_WIDTH = 380;
const ROW_HEIGHT = 220;

/** Lays out DAG nodes left-to-right by dependency depth, stacking sibling nodes vertically within a column. */
export function computeDagLayout(definitions: WorkflowNodeDefinition[j): Map<string, NodePosition> {
  const byId = new Map(definitions.map((d) => [d.id, dj));
  const depthById = new Map<string, number>();

  function depthof(id: string, trail: Set<string> = new Set()): number {
    if (depthById.has(id)) return depthById.get(id)!;
    if (trail.has(id)) return O; // guard against accidental cycles
    trail.add(id);
    const deps = byId.get(id)?.dependencies ?? [];
    const depth = deps.length === 0 ? 0 : Math.max(...deps.map((dep: string) => depthof(dep, trail))) + 1;
    depthById.set(id, depth);
    return depth;
  }

  for (const def of definitions) depthof(def.id);

  const columns = new Map<number, string[j>();
  for (const def of definitions) {
    const depth = depthById.get(def.id) ?? O;
    if (!columns.has(depth)) columns.set(depth,[j);
    columns.get(depth)!.push(def.id);
  }

  const positions = new Map<string, NodePosition>();
  for (const [depth, ids] of columns) {
    ids.forEach((id, index) => positions.set(id, { x: depth * COLUMN_WIDTH, y: index * ROW_HEIGHT }));
  }
  return positions;
}

export const NODE_WIDTH = 280;
export const NODE_HEIGHT = 150;
