import { createHash } from 'node:crypto';
import { WorkflowDatabase } from './database.js';
import { DEFAULT_GRAPH, DEFAULT_NODE_CONFIGS, NODE_IDS } from './workflow-definition.js';
import { inferSchema, pointerEscape, validateGraph, validateSupplemental, valuesAtPath, type DataEnvelope, type SupplementalSchema, type WorkflowGraph } from './workflow-model.js';
import { isWorkbook } from './workflow-values.js';
import { editWorkflow } from './workflow-history.js';
import { extractQualiframePayload, isQualiframeData, persistQualiframeRelationalTables } from './qualiframe-scanner.js';
import { isCartesianExpansionResult } from './cartesian-expansion.js';

export function revision(value: unknown): string {
  return createHash('sha256').update(JSON.stringify(value)).digest('hex').slice(0, 20);
}
export function dataRevision(value: unknown): string {
  const serialized = JSON.stringify(value, (_key, item: unknown) => isWorkbook(item) ? { ...item, generatedAt: '' } : item);
  return createHash('sha256').update(serialized ?? 'null').digest('hex').slice(0, 20);
}
export async function loadGraph(database: WorkflowDatabase): Promise<WorkflowGraph> {
  const saved = await database.getSyncState('workflow:graph:v1');
  if (saved) {
    const graph: unknown = JSON.parse(saved);
    validateGraph(graph);
    const activeId = await database.activeWorkflowId();
    const migratedResultsNodes = await database.getSyncState('workflow:migrated-results-nodes:v1');
    if (activeId === 'main' && !migratedResultsNodes) {
      let changed = false;
      const configs = await database.getNodeConfigs();
      const hasSearchAdo = graph.nodes.some((n) => n.id === NODE_IDS.searchAzureDevOps);
      const hasPersistMatches = graph.nodes.some((n) => n.id === NODE_IDS.persistMatches);
      if (
        (hasSearchAdo || hasPersistMatches) &&
        !graph.nodes.some((n) => n.id === NODE_IDS.resultsWorkItemMatches)
      ) {
        graph.nodes.push({
          id: NODE_IDS.resultsWorkItemMatches,
          type: 'adhoc-query-view',
          label: 'Work Item Matches',
        });
        if (hasSearchAdo) {
          graph.edges.push({
            id: `${NODE_IDS.searchAzureDevOps}--${NODE_IDS.resultsWorkItemMatches}`,
            source: NODE_IDS.searchAzureDevOps,
            sourcePort: 'output',
            target: NODE_IDS.resultsWorkItemMatches,
            targetPort: 'data',
          });
        }
        if (hasPersistMatches) {
          graph.edges.push({
            id: `${NODE_IDS.persistMatches}--${NODE_IDS.resultsWorkItemMatches}`,
            source: NODE_IDS.persistMatches,
            sourcePort: 'output',
            target: NODE_IDS.resultsWorkItemMatches,
            targetPort: 'data',
          });
        }
        if (!configs[NODE_IDS.resultsWorkItemMatches]) {
          await database.saveNodeConfig(
            NODE_IDS.resultsWorkItemMatches,
            DEFAULT_NODE_CONFIGS[NODE_IDS.resultsWorkItemMatches]
          );
        }
        changed = true;
      }
      const hasSearchFigmas = graph.nodes.some((n) => n.id === NODE_IDS.searchFigmas);
      const hasSyncContent = graph.nodes.some((n) => n.id === NODE_IDS.syncWorkItemContent);
      if (
        (hasSearchFigmas || hasSyncContent) &&
        !graph.nodes.some((n) => n.id === NODE_IDS.resultsFigmaLinks)
      ) {
        graph.nodes.push({
          id: NODE_IDS.resultsFigmaLinks,
          type: 'adhoc-query-view',
          label: 'Figmas Extracted from Work Item Description',
        });
        if (hasSearchFigmas) {
          graph.edges.push({
            id: `${NODE_IDS.searchFigmas}--${NODE_IDS.resultsFigmaLinks}`,
            source: NODE_IDS.searchFigmas,
            sourcePort: 'output',
            target: NODE_IDS.resultsFigmaLinks,
            targetPort: 'data',
          });
        }
        if (hasSyncContent) {
          graph.edges.push({
            id: `${NODE_IDS.syncWorkItemContent}--${NODE_IDS.resultsFigmaLinks}`,
            source: NODE_IDS.syncWorkItemContent,
            sourcePort: 'output',
            target: NODE_IDS.resultsFigmaLinks,
            targetPort: 'data',
          });
        }
        if (!configs[NODE_IDS.resultsFigmaLinks]) {
          await database.saveNodeConfig(
            NODE_IDS.resultsFigmaLinks,
            DEFAULT_NODE_CONFIGS[NODE_IDS.resultsFigmaLinks]
          );
        }
        changed = true;
      }
      await database.setSyncState('workflow:migrated-results-nodes:v1', '1');
      if (changed) {
        validateGraph(graph);
        await database.setSyncState('workflow:graph:v1', JSON.stringify(graph));
      }
    }
    return graph;
  }
  const configs = await database.getNodeConfigs();
  for (const [nodeId, defaultCfg] of Object.entries(DEFAULT_NODE_CONFIGS)) {
    if (!configs[nodeId]) {
      await database.saveNodeConfig(nodeId, defaultCfg);
    }
  }
  await database.setSyncState('workflow:migrated-results-nodes:v1', '1');
  const convert = configs[NODE_IDS.convertWorkbook];
  if (convert) {
    const migrated = structuredClone(convert);
    if (Array.isArray(migrated.selectedColumns) && !migrated.selectedColumns.length) delete migrated.selectedColumns;
    if (Array.isArray(migrated.selectedSheets) && !migrated.selectedSheets.length) delete migrated.selectedSheets;
    for (const selection of Object.values((migrated.sheetSelections ?? {}) as Record<string, Record<string, unknown>>)) {
      if (Array.isArray(selection.selectedColumns) && !selection.selectedColumns.length) delete selection.selectedColumns;
    }
    await database.saveNodeConfig(NODE_IDS.convertWorkbook, migrated);
  }
  const old = configs['persist-workbook'] ?? configs[NODE_IDS.persistWorkbook];
  if (old) {
    const mappings = Array.isArray(old.outputMappings) ? old.outputMappings as Array<{ id: string; sheetName: string; scenarioColumn?: number; output: string }> : [];
    const selected = Array.isArray(old.selectedSheets) ? old.selectedSheets as string[] : [];
    const workMappings = selected.map((sheetName, index) => ({ id: `migrated-work-${index}`, sheetName, edgeId: `${NODE_IDS.mapData}--${NODE_IDS.deriveSearchPhrases}` }));
    const figmaMappings = mappings.filter((mapping) => mapping.output === 'figmas').map((mapping, index) => ({ id: `migrated-figma-${index}`, sheetName: mapping.sheetName, ...(mapping.scenarioColumn ? { columns: [mapping.scenarioColumn] } : {}), edgeId: `${NODE_IDS.mapData}--${NODE_IDS.deriveFigmaSearchPhrases}` }));
    if (!configs[NODE_IDS.mapData]) await database.saveNodeConfig(NODE_IDS.mapData, { mappings: [...workMappings, ...figmaMappings], passthroughEdges: selected.length ? [] : [`${NODE_IDS.mapData}--${NODE_IDS.deriveSearchPhrases}`] });
    if (!configs[NODE_IDS.persistWorkbook]) await database.saveNodeConfig(NODE_IDS.persistWorkbook, {});
    const positions = await database.getNodePositions();
    if (positions['persist-workbook'] && !positions[NODE_IDS.persistWorkbook]) await database.saveNodePosition(NODE_IDS.persistWorkbook, positions['persist-workbook'].x, positions['persist-workbook'].y);
  } else if (!configs[NODE_IDS.mapData]) {
    await database.saveNodeConfig(NODE_IDS.mapData, { passthroughEdges: [`${NODE_IDS.mapData}--${NODE_IDS.deriveSearchPhrases}`], mappings: [] });
  }
  await database.setSyncState('workflow:graph:v1', JSON.stringify(DEFAULT_GRAPH));
  return structuredClone(DEFAULT_GRAPH);
}
export async function saveGraph(database: WorkflowDatabase, graph: unknown, positions?: Record<string, { x: number; y: number }>): Promise<void> {
  validateGraph(graph);
  if (positions !== undefined && (!positions || typeof positions !== 'object' || Array.isArray(positions))) throw new Error('Node positions must be an object keyed by node ID.');
  if (positions) for (const [id, position] of Object.entries(positions)) {
    if (!graph.nodes.some((node) => node.id === id) || !position || !Number.isFinite(position.x) || !Number.isFinite(position.y) || position.x < 0 || position.y < 0) throw new Error('Node positions must be finite non-negative coordinates for existing nodes.');
  }
  await loadGraph(database);
  await editWorkflow(database, 'Editing workflow nodes and connections', async () => {
    await database.setSyncState('workflow:graph:v1', JSON.stringify(graph));
    const currentNodeIds = new Set(graph.nodes.map((node) => node.id));
    const existingConfigs = await database.getNodeConfigs();
    for (const nodeId of Object.keys(existingConfigs)) {
      if (!currentNodeIds.has(nodeId)) {
        await database.run('DELETE FROM node_configs WHERE node_name = ?', [nodeId]);
      }
    }
    const existingPositions = await database.getNodePositions();
    for (const nodeId of Object.keys(existingPositions)) {
      if (!currentNodeIds.has(nodeId)) {
        await database.run('DELETE FROM node_positions WHERE node_name = ?', [nodeId]);
      }
    }
    for (const [id, position] of Object.entries(positions ?? {})) await database.saveNodePosition(id, position.x, position.y);
  });
}
export function envelope(nodeId: string, data: unknown, supplemental?: SupplementalSchema): DataEnvelope {
  const serialized = JSON.stringify(data);
  if (serialized === undefined) throw new Error('Node output must be JSON serializable.');
  data = JSON.parse(serialized);
  const schema = inferSchema(data);
  function annotate(current: typeof schema, path: string): void {
    if (supplemental?.fields?.[path]) current.annotation = supplemental.fields[path];
    Object.entries(current.properties ?? {}).forEach(([key, child]) => annotate(child, `${path}/${pointerEscape(key)}`));
    if (current.items) annotate(current.items, `${path}/*`);
  }
  annotate(schema, '');
  return { version: 1, nodeId, revision: revision({ data, supplemental }), schema, data, supplemental };
}
export interface ArtifactCount { name: string; count: number }
/** Shape-derived highlights for node cards; every field is optional because artifacts are self-describing. */
export interface ArtifactDetails {
  sourceFile?: string;
  worksheets?: ArtifactCount[];
  phrases?: number;
  phraseSources?: ArtifactCount[];
  workItems?: number;
  workItemTypes?: ArtifactCount[];
  topPhrases?: ArtifactCount[];
  outputs?: ArtifactCount[];
}
export interface ArtifactSummary { count: number; revision: string; types: string[]; details?: ArtifactDetails; createdAt?: string }
const record = (value: unknown): value is Record<string, unknown> => Boolean(value) && typeof value === 'object' && !Array.isArray(value);
function tally(values: Iterable<string>, limit = 5): ArtifactCount[] {
  const counts = new Map<string, number>();
  for (const value of values) counts.set(value, (counts.get(value) ?? 0) + 1);
  return [...counts].map(([name, count]) => ({ name, count })).sort((a, b) => b.count - a.count || a.name.localeCompare(b.name)).slice(0, limit);
}
export function describeArtifactData(data: unknown): ArtifactDetails {
  if (isCartesianExpansionResult(data)) {
    return {
      worksheets: [
        { name: 'Expanded User Stories', count: data.stories.length },
        { name: `${data.metrics.sourceWorksheet || 'Test Scenarios'} (input)`, count: data.metrics.inputRowCount },
        { name: 'Distinct Jurisdictions', count: data.metrics.uniqueStates },
      ],
    };
  }
  if (isQualiframeData(data)) {
    const { sourcePath, csvFiles } = extractQualiframePayload(data);
    return {
      sourceFile: sourcePath || undefined,
      worksheets: csvFiles.map((file) => ({
        name: file.folderPath && file.folderPath !== '.' ? `${file.folderPath}/${file.fileName}` : file.fileName,
        count: file.rows.length,
      })),
    };
  }
  if (record(data) && Array.isArray(data.worksheets)) {
    return {
      sourceFile: typeof data.sourceFile === 'string' ? data.sourceFile : undefined,
      worksheets: data.worksheets.filter(record).map((sheet) => ({ name: String(sheet.name ?? ''), count: Array.isArray(sheet.rows) ? sheet.rows.length : 0 })),
    };
  }
  if (record(data)) {
    return { outputs: Object.entries(data).map(([name, value]) => ({ name, count: Array.isArray(value) ? value.length : record(value) && Array.isArray(value.worksheets) ? value.worksheets.length : 1 })) };
  }
  if (!Array.isArray(data) || !data.length) return {};
  const items = data.filter(record);
  if (items.length && items.every((item) => record(item.matchedPhrase))) {
    return {
      workItems: new Set(items.map((item) => item.id)).size,
      workItemTypes: tally(items.map((item) => String(item.workItemType || 'Unknown'))),
      topPhrases: tally(items.map((item) => String((item.matchedPhrase as Record<string, unknown>).phrase ?? ''))),
    };
  }
  if (items.length && items.every((item) => typeof item.phrase === 'string')) {
    return { phrases: new Set(items.map((item) => String(item.phrase).toLowerCase())).size, phraseSources: tally(items.map((item) => String(item.worksheetName ?? 'Unknown')), 3) };
  }
  if (items.length && items.every((item) => typeof item.workItemType === 'string')) {
    return { workItems: items.length, workItemTypes: tally(items.map((item) => String(item.workItemType || 'Unknown'))) };
  }
  if (data.every((item) => typeof item === 'number')) return { workItems: data.length };
  return {};
}
export function summarizeArtifact(artifact: DataEnvelope): ArtifactSummary {
  const count = isCartesianExpansionResult(artifact.data)
    ? artifact.data.stories.length
    : Array.isArray(artifact.data)
      ? artifact.data.length
      : artifact.data && typeof artifact.data === 'object'
        ? Object.keys(artifact.data).length
        : artifact.data === null
          ? 0
          : 1;
  return { count, revision: artifact.revision, types: artifact.schema.types, details: describeArtifactData(artifact.data) };
}
export async function saveArtifact(database: WorkflowDatabase, runId: number, artifact: DataEnvelope, configRevision: string): Promise<void> {
  await database.run('INSERT INTO node_artifacts(run_id,node_id,revision,config_revision,envelope_json,summary_json) VALUES (?,?,?,?,?,?)', [runId, artifact.nodeId, artifact.revision, configRevision, JSON.stringify(artifact), JSON.stringify(summarizeArtifact(artifact))]);
}
/** Latest per-node summaries. Rows saved before details existed are summarized once and cached in summary_json. */
export async function latestArtifactSummaries(database: WorkflowDatabase): Promise<Record<string, ArtifactSummary>> {
  const workflowId = await database.activeWorkflowId();
  const latest = 'SELECT MAX(id) FROM node_artifacts WHERE run_id IN (SELECT id FROM workflow_runs WHERE workflow_id=?) GROUP BY node_id';
  const missing = await database.all<{ id: number }>(`SELECT id FROM node_artifacts WHERE id IN (${latest}) AND (summary_json IS NULL OR json_type(summary_json,'$.details') IS NULL)`, [workflowId]);
  for (const { id } of missing) {
    const row = await database.get<{ envelope_json: string }>('SELECT envelope_json FROM node_artifacts WHERE id=?', [id]);
    if (row) await database.run('UPDATE node_artifacts SET summary_json=? WHERE id=?', [JSON.stringify(summarizeArtifact(JSON.parse(row.envelope_json) as DataEnvelope)), id]);
  }
  const rows = await database.all<{ node_id: string; summary_json: string; created_at: string | null }>(
    `SELECT a.node_id, a.summary_json, r.started_at AS created_at FROM node_artifacts a LEFT JOIN workflow_runs r ON r.id = a.run_id WHERE a.id IN (${latest})`,
    [workflowId]
  );
  return Object.fromEntries(rows.map((row) => [row.node_id, { ...JSON.parse(row.summary_json) as ArtifactSummary, createdAt: row.created_at ?? undefined }]));
}
export async function latestArtifact(database: WorkflowDatabase, nodeId: string): Promise<(DataEnvelope & { runId: number; configRevision: string }) | null> {
  const row = await database.get<{ run_id: number; config_revision: string; envelope_json: string }>('SELECT run_id,config_revision,envelope_json FROM node_artifacts WHERE node_id=? AND run_id IN (SELECT id FROM workflow_runs WHERE workflow_id=?) ORDER BY id DESC LIMIT 1', [nodeId, await database.activeWorkflowId()]);
  return row ? { ...JSON.parse(row.envelope_json) as DataEnvelope, runId: row.run_id, configRevision: row.config_revision } : null;
}
export async function persistJson(database: WorkflowDatabase, runId: number, nodeId: string, data: unknown, supplemental: SupplementalSchema = {}): Promise<number> {
  validateSupplemental(supplemental);
  const serialized = JSON.stringify(data);
  if (serialized === undefined) throw new Error('Persist JSON requires a JSON value.');
  data = JSON.parse(serialized);
  const entries: Array<{ path: string; value: unknown; id: number }> = [];
  const isQualiframe = isQualiframeData(data);
  if (isQualiframe) {
    // Temporarily disable FK enforcement before BEGIN IMMEDIATE so dropping & recreating dynamic tables never triggers cross-schema cascade checks
    await database.exec('PRAGMA foreign_keys = OFF;');
  }
  await database.exec('BEGIN IMMEDIATE');
  try {
    const documentId = await database.run('INSERT INTO json_documents(run_id,node_id,schema_json,payload_json) VALUES (?,?,?,?)', [runId, nodeId, JSON.stringify(envelope(nodeId, data, supplemental).schema), JSON.stringify(data)]);
    async function insert(value: unknown, path: string, parentId: number | null, name: string, ordinal: number | null): Promise<void> {
      const kind = value === null ? 'null' : Array.isArray(value) ? 'array' : typeof value;
      const id = await database.run('INSERT INTO json_values(document_id,parent_id,path,property_name,ordinal,kind,string_value,number_value,boolean_value) VALUES (?,?,?,?,?,?,?,?,?)', [
        documentId, parentId, path, name, ordinal, kind, kind === 'string' ? value : null, kind === 'number' ? value : null, kind === 'boolean' ? Number(value) : null,
      ]);
      entries.push({ path, value, id });
      if (Array.isArray(value)) {
        for (let index = 0; index < value.length; index++) await insert(value[index], `${path}/${index}`, id, '', index);
      } else if (value && typeof value === 'object') {
        for (const [key, child] of Object.entries(value)) await insert(child, `${path}/${pointerEscape(key)}`, id, key, null);
      }
    }
    await insert(data, '', null, '', null);
    const matchesPath = (actual: string, pattern: string): boolean => {
      const left = actual.split('/');
      const right = pattern.split('/');
      return left.length === right.length && right.every((part, index) => part === '*' || part === left[index]);
    };
    for (const [path, annotation] of Object.entries(supplemental.fields ?? {})) {
      const values = entries.filter((entry) => matchesPath(entry.path, path));
      if (!values.length) {
        const parentPath = path.slice(0, path.lastIndexOf('/'));
        if (annotation.required && !path.endsWith('/*') && valuesAtPath(data, parentPath).length) throw new Error(`Required field is missing: ${path}`);
        continue;
      }
      if (annotation.required && path.includes('/') && !path.endsWith('/*')) {
        const split = path.lastIndexOf('/');
        const parents = valuesAtPath(data, path.slice(0, split));
        const field = path.slice(split + 1).replace(/~1/g, '/').replace(/~0/g, '~');
        if (parents.some((parent) => !parent || typeof parent !== 'object' || Array.isArray(parent) || !Object.hasOwn(parent, field))) throw new Error(`Required field is missing: ${path}`);
      }
      for (const entry of values) {
        if (annotation.required && (entry.value === null || entry.value === '')) throw new Error(`Required field is empty: ${entry.path}`);
        if (annotation.type && entry.value !== null && typeof entry.value !== annotation.type) throw new Error(`Expected ${annotation.type} at ${entry.path}.`);
      }
    }
    for (const key of supplemental.keys ?? []) {
      const seen = new Set<string>();
      for (const entry of entries.filter((entry) => matchesPath(entry.path, key.path))) {
        const values = valuesAtPath(entry.value, key.field);
        const value = values[0];
        if (values.length !== 1 || value === undefined || value === null || typeof value === 'object') throw new Error(`Missing or non-scalar business key at ${entry.path}${key.field}.`);
        const serialized = JSON.stringify(value);
        if (seen.has(serialized)) throw new Error(`Duplicate business key at ${key.path}${key.field}.`);
        seen.add(serialized);
        await database.run('INSERT INTO json_business_keys(document_id,collection_path,key_path,key_value,value_id) VALUES (?,?,?,?,?)', [documentId, key.path, key.field, serialized, entry.id]);
      }
    }
    for (const relation of supplemental.relationships ?? []) {
      const targets = new Map<string, number>();
      for (const entry of entries.filter((entry) => matchesPath(entry.path, relation.targetPath))) {
        const keys = valuesAtPath(entry.value, relation.targetKey);
        const key = keys[0];
        if (keys.length !== 1 || key === undefined || key === null || typeof key === 'object') throw new Error(`Invalid relationship target key at ${entry.path}.`);
        const serialized = JSON.stringify(key);
        if (targets.has(serialized)) throw new Error(`Ambiguous relationship target at ${relation.targetPath}.`);
        targets.set(serialized, entry.id);
      }
      for (const entry of entries.filter((entry) => matchesPath(entry.path, relation.sourcePath))) {
        const keys = valuesAtPath(entry.value, relation.sourceKey);
        if (!keys.length || keys.every((key) => key === null || key === undefined)) {
          if (relation.required) throw new Error(`Missing relationship key at ${entry.path}.`);
          continue;
        }
        for (const key of keys) {
          if (key === null && !relation.required) continue;
          if (key === null || typeof key === 'object') throw new Error(`Invalid relationship key at ${entry.path}${relation.sourceKey}.`);
          const target = targets.get(JSON.stringify(key));
          if (!target) throw new Error(`Unresolved relationship at ${entry.path}${relation.sourceKey}.`);
          await database.run('INSERT INTO json_relationships(document_id,source_id,target_id,definition_json) VALUES (?,?,?,?)', [documentId, entry.id, target, JSON.stringify(relation)]);
        }
      }
    }
    if (isQualiframe) {
      await persistQualiframeRelationalTables(database, runId, data);
    }
    await database.exec('COMMIT');
    if (isQualiframe) {
      await database.exec('PRAGMA foreign_keys = ON;');
    }
    return documentId;
  } catch (error) {
    await database.exec('ROLLBACK');
    if (isQualiframe) {
      await database.exec('PRAGMA foreign_keys = ON;').catch(() => undefined);
    }
    throw error;
  }
}
