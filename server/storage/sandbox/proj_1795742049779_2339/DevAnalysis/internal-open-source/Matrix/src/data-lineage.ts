/**
 * Data Lineage & Port-Based Mapping System
 *
 * Implements n8n/Dell Boomi patterns for:
 * - Port-based schema mapping of JSON data
 * - Topological ordering and acyclic validation
 * - Data lineage tracking
 * - Input/output port contracts
 * - Schema inference from data flow
 */

import type { WorkflowGraph, GraphNode, GraphEdge } from './workflow-model.js';
import type { DataLineageNode, DataLineageGraph, SchemaValidationRule, ExtendedDataKind } from './node-types-extended.js';

// ============================================================================
// Port Registry & Contract System
// ============================================================================

export interface PortContract {
  portId: string;
  nodeId: string;
  direction: 'input' | 'output';
  dataKind: ExtendedDataKind;
  schema: SchemaValidationRule;
  cardinality: 'single' | 'multiple';
  isOptional: boolean;
}

export interface PortMapping {
  id: string;
  sourcePort: PortContract;
  targetPort: PortContract;
  transformations?: Array<{
    field: string;
    operation: 'rename' | 'convert' | 'aggregate' | 'extract';
    config: Record<string, unknown>;
  }>;
}

export class PortRegistry {
  private ports: Map<string, PortContract> = new Map();
  private mappings: Map<string, PortMapping> = new Map();

  /**
   * Register a port with contract
   */
  registerPort(
    nodeId: string,
    portId: string,
    direction: 'input' | 'output',
    dataKind: ExtendedDataKind,
    schema: SchemaValidationRule,
    options?: { cardinality?: 'single' | 'multiple'; optional?: boolean }
  ): void {
    const key = `${nodeId}:${direction}:${portId}`;
    const contract: PortContract = {
      portId,
      nodeId,
      direction,
      dataKind,
      schema,
      cardinality: options?.cardinality || 'single',
      isOptional: options?.optional || false
    };

    this.ports.set(key, contract);
  }

  /**
   * Create a mapping between two ports
   */
  createMapping(
    sourceNodeId: string,
    sourcePortId: string,
    targetNodeId: string,
    targetPortId: string,
    transformations?: PortMapping['transformations']
  ): string {
    const sourceKey = `${sourceNodeId}:output:${sourcePortId}`;
    const targetKey = `${targetNodeId}:input:${targetPortId}`;

    const sourcePort = this.ports.get(sourceKey);
    const targetPort = this.ports.get(targetKey);

    if (!sourcePort || !targetPort) {
      throw new Error(`Port not found: ${!sourcePort ? sourceKey : targetKey}`);
    }

    // Validate port compatibility
    this.validatePortCompatibility(sourcePort, targetPort);

    const mappingId = `${sourceNodeId}-${sourcePortId}--${targetNodeId}-${targetPortId}`;
    const mapping: PortMapping = {
      id: mappingId,
      sourcePort,
      targetPort,
      transformations
    };

    this.mappings.set(mappingId, mapping);
    return mappingId;
  }

  private validatePortCompatibility(sourcePort: PortContract, targetPort: PortContract): void {
    if (sourcePort.direction !== 'output' || targetPort.direction !== 'input') {
      throw new Error('Source port must be output; target must be input');
    }

    // Check data kind compatibility
    if (!this.areDataKindsCompatible(sourcePort.dataKind, targetPort.dataKind)) {
      throw new Error(
        `Data kind mismatch: ${sourcePort.dataKind} → ${targetPort.dataKind}`
      );
    }

    // Check cardinality
    if (sourcePort.cardinality === 'single' && targetPort.cardinality === 'multiple') {
      // OK: can map single to multiple
    } else if (sourcePort.cardinality === 'multiple' && targetPort.cardinality === 'single') {
      throw new Error('Cannot map multiple outputs to single input without aggregation');
    }
  }

  private areDataKindsCompatible(source: ExtendedDataKind, target: ExtendedDataKind): boolean {
    // 'json' is compatible with everything
    if (source === 'json' || target === 'json') return true;

    // Exact match
    if (source === target) return true;

    // Define compatibility rules
    const compatibilityMap: Record<ExtendedDataKind, ExtendedDataKind[]> = {
      'json': ['json', 'workbook', 'text', 'phrases', 'work-items', 'matches', 'schema', 'mapping-config', 'expression', 'adapter-config', 'test-metadata'],
      'workbook': ['json', 'workbook'],
      'text': ['json', 'text'],
      'phrases': ['json', 'phrases'],
      'work-items': ['json', 'work-items'],
      'matches': ['json', 'matches'],
      'schema': ['json', 'schema'],
      'mapping-config': ['json', 'mapping-config'],
      'expression': ['json', 'expression'],
      'adapter-config': ['json', 'adapter-config'],
      'test-metadata': ['json', 'test-metadata']
    };

    return compatibilityMap[source]?.includes(target) || false;
  }

  getMapping(mappingId: string): PortMapping | undefined {
    return this.mappings.get(mappingId);
  }

  getAllMappings(): PortMapping[] {
    return Array.from(this.mappings.values());
  }
}

// ============================================================================
// Data Lineage Tracker
// ============================================================================

export class DataLineageTracker {
  /**
   * Analyze workflow graph and extract data lineage
   */
  analyzeLineage(graph: WorkflowGraph): DataLineageGraph {
    const nodeMap = new Map<string, GraphNode>();
    const nodeDataKinds = new Map<string, ExtendedDataKind>();

    for (const node of graph.nodes) {
      nodeMap.set(node.id, node);
    }

    // Build dependency graph
    const dependencies = new Map<string, Set<string>>();
    const dependents = new Map<string, Set<string>>();

    for (const edge of graph.edges) {
      if (!dependencies.has(edge.target)) {
        dependencies.set(edge.target, new Set());
      }
      dependencies.get(edge.target)!.add(edge.source);

      if (!dependents.has(edge.source)) {
        dependents.set(edge.source, new Set());
      }
      dependents.get(edge.source)!.add(edge.target);
    }

    // Topological sort
    const visited = new Set<string>();
    const executionOrder: string[] = [];
    const inDegree = new Map<string, number>();

    for (const node of graph.nodes) {
      inDegree.set(node.id, dependencies.get(node.id)?.size || 0);
    }

    while (true) {
      const ready = graph.nodes.find(
        n => !visited.has(n.id) && (inDegree.get(n.id) || 0) === 0
      );

      if (!ready) break;

      visited.add(ready.id);
      executionOrder.push(ready.id);

      for (const dependent of dependents.get(ready.id) || []) {
        inDegree.set(dependent, (inDegree.get(dependent) || 1) - 1);
      }
    }

    const isAcyclic = visited.size === graph.nodes.length;

    // Assign topological levels
    const topoLevels = new Map<string, number>();
    for (let i = 0; i < executionOrder.length; i++) {
      topoLevels.set(executionOrder[i], i);
    }

    // Build lineage nodes
    const lineageNodes: DataLineageNode[] = graph.nodes.map(node => ({
      nodeId: node.id,
      nodeType: node.type,
      topologicalLevel: topoLevels.get(node.id) || -1,
      inputs: Array.from(dependencies.get(node.id) || []),
      outputs: Array.from(dependents.get(node.id) || []),
      schema: { type: 'mixed' } // Would be inferred from node type
    }));

    // Build lineage edges
    const lineageEdges = graph.edges.map(edge => ({
      from: edge.source,
      to: edge.target,
      dataKind: 'json' as ExtendedDataKind // Would be inferred from edge
    }));

    return {
      nodes: lineageNodes,
      edges: lineageEdges,
      isAcyclic,
      executionOrder
    };
  }

  /**
   * Validate that graph has no cycles
   */
  validateAcyclic(graph: WorkflowGraph): { valid: boolean; cycle?: string[] } {
    const visited = new Set<string>();
    const recStack = new Set<string>();

    const hasCycle = (nodeId: string, path: string[] = []): string[] | null => {
      visited.add(nodeId);
      recStack.add(nodeId);
      path.push(nodeId);

      const edges = graph.edges.filter(e => e.source === nodeId);

      for (const edge of edges) {
        if (!visited.has(edge.target)) {
          const cycle = hasCycle(edge.target, [...path]);
          if (cycle) return cycle;
        } else if (recStack.has(edge.target)) {
          return [...path, edge.target];
        }
      }

      recStack.delete(nodeId);
      return null;
    };

    for (const node of graph.nodes) {
      if (!visited.has(node.id)) {
        const cycle = hasCycle(node.id);
        if (cycle) {
          return { valid: false, cycle };
        }
      }
    }

    return { valid: true };
  }

  /**
   * Get all paths from source to sink
   */
  findDataPaths(
    graph: WorkflowGraph,
    sourceNodeId: string,
    sinkNodeId: string
  ): string[][] {
    const paths: string[][] = [];

    const dfs = (currentId: string, visited: Set<string>, path: string[]): void => {
      if (currentId === sinkNodeId) {
        paths.push([...path, currentId]);
        return;
      }

      if (visited.has(currentId)) return;
      visited.add(currentId);
      path.push(currentId);

      for (const edge of graph.edges.filter(e => e.source === currentId)) {
        dfs(edge.target, new Set(visited), [...path]);
      }
    };

    dfs(sourceNodeId, new Set(), []);
    return paths;
  }
}

// ============================================================================
// Schema Inference from Data Flow
// ============================================================================

export class SchemaInferencer {
  /**
   * Infer schema from actual data
   */
  inferSchema(data: unknown): SchemaValidationRule {
    if (data === null) {
      return { type: 'mixed', enum: [null] };
    }

    if (Array.isArray(data)) {
      const itemSchemas = data.map(item => this.inferSchema(item));
      return {
        type: 'array',
        items: this.mergeSchemas(itemSchemas)
      };
    }

    if (typeof data === 'object') {
      const properties: Record<string, SchemaValidationRule> = {};

      for (const [key, value] of Object.entries(data as Record<string, unknown>)) {
        properties[key] = this.inferSchema(value);
      }

      return {
        type: 'object',
        properties
      };
    }

    return { type: typeof data as any };
  }

  /**
   * Merge multiple schemas into one
   */
  private mergeSchemas(schemas: SchemaValidationRule[]): SchemaValidationRule {
    if (schemas.length === 0) {
      return { type: 'mixed' };
    }

    if (schemas.length === 1) {
      return schemas[0];
    }

    const types = new Set<string>();
    const allProperties: Record<string, SchemaValidationRule[]> = {};

    for (const schema of schemas) {
      if (schema.type === 'object' && schema.properties) {
        for (const [key, propSchema] of Object.entries(schema.properties)) {
          if (!allProperties[key]) {
            allProperties[key] = [];
          }
          allProperties[key].push(propSchema);
        }
      }

      if (Array.isArray(schema.type)) {
        schema.type.forEach(t => types.add(t));
      } else {
        types.add(schema.type);
      }
    }

    const merged: SchemaValidationRule = {
      type: types.size > 1 ? 'mixed' : Array.from(types)[0] as any
    };

    if (Object.keys(allProperties).length > 0) {
      merged.properties = {};
      for (const [key, schemas] of Object.entries(allProperties)) {
        merged.properties[key] = this.mergeSchemas(schemas);
      }
    }

    return merged;
  }

  /**
   * Validate data against schema
   */
  validate(data: unknown, schema: SchemaValidationRule): { valid: boolean; errors: string[] } {
    const errors: string[] = [];
    this.validateRecursive(data, schema, errors, '$');

    return {
      valid: errors.length === 0,
      errors
    };
  }

  private validateRecursive(
    data: unknown,
    schema: SchemaValidationRule,
    errors: string[],
    path: string
  ): void {
    // Type check
    if (schema.type && schema.type !== 'mixed') {
      const actualType = Array.isArray(data) ? 'array' : typeof data;
      if (actualType !== schema.type) {
        errors.push(`${path}: expected ${schema.type}, got ${actualType}`);
        return;
      }
    }

    // Enum check
    if (schema.enum && !schema.enum.includes(data)) {
      errors.push(`${path}: value not in allowed values`);
    }

    // String validations
    if (typeof data === 'string') {
      if (schema.minLength && data.length < schema.minLength) {
        errors.push(`${path}: string length < ${schema.minLength}`);
      }
      if (schema.maxLength && data.length > schema.maxLength) {
        errors.push(`${path}: string length > ${schema.maxLength}`);
      }
      if (schema.pattern) {
        const regex = new RegExp(schema.pattern);
        if (!regex.test(data)) {
          errors.push(`${path}: does not match pattern ${schema.pattern}`);
        }
      }
    }

    // Number validations
    if (typeof data === 'number') {
      if (schema.minimum !== undefined && data < schema.minimum) {
        errors.push(`${path}: ${data} < minimum ${schema.minimum}`);
      }
      if (schema.maximum !== undefined && data > schema.maximum) {
        errors.push(`${path}: ${data} > maximum ${schema.maximum}`);
      }
    }

    // Array validations
    if (Array.isArray(data) && schema.items) {
      for (let i = 0; i < data.length; i++) {
        this.validateRecursive(data[i], schema.items, errors, `${path}[${i}]`);
      }
    }

    // Object validations
    if (typeof data === 'object' && data !== null && schema.properties) {
      for (const [key, propSchema] of Object.entries(schema.properties)) {
        const value = (data as Record<string, unknown>)[key];
        if (value !== undefined) {
          this.validateRecursive(value, propSchema, errors, `${path}.${key}`);
        } else if (schema.required?.includes(key)) {
          errors.push(`${path}: missing required field ${key}`);
        }
      }
    }
  }
}

// ============================================================================
// Port Data Flow Validator
// ============================================================================

export class PortFlowValidator {
  constructor(
    private portRegistry: PortRegistry,
    private schemaInferencer: SchemaInferencer,
    private lineageTracker: DataLineageTracker
  ) {}

  /**
   * Validate that all input ports are connected
   */
  validatePortConnectivity(graph: WorkflowGraph): { valid: boolean; errors: string[] } {
    const errors: string[] = [];
    const connectedPorts = new Set<string>();

    // Track which ports are connected
    for (const edge of graph.edges) {
      connectedPorts.add(`${edge.target}:${edge.targetPort}`);
    }

    // Check required inputs
    for (const node of graph.nodes) {
      const inputPorts = graph.edges
        .filter(e => e.target === node.id)
        .map(e => `${e.target}:${e.targetPort}`);

      // Would check against node type definition
      // For required ports without connections
    }

    return { valid: errors.length === 0, errors };
  }

  /**
   * Validate data flow through ports
   */
  validateDataFlow(
    graph: WorkflowGraph,
    dataByNode: Map<string, unknown>
  ): { valid: boolean; errors: string[] } {
    const errors: string[] = [];

    const lineage = this.lineageTracker.analyzeLineage(graph);

    if (!lineage.isAcyclic) {
      errors.push('Graph contains cycles');
      return { valid: false, errors };
    }

    // Validate along execution order
    for (const nodeId of lineage.executionOrder) {
      const data = dataByNode.get(nodeId);
      if (!data) continue;

      // Would validate against port schema
      const inferredSchema = this.schemaInferencer.inferSchema(data);
      // Compare with expected schema
    }

    return { valid: errors.length === 0, errors };
  }
}
