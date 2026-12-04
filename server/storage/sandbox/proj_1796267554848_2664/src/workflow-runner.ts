import { createHash } from 'node:crypto';
import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { DEFAULT_FETCH_WORK_ITEMS_WHERE_CLAUSE, fetchWorkItemContent, fetchWorkItemIdsByWiql, inferTeamProjectFromWiql, type AzureDevOpsAuth, typeSearchTraceEvent } from './azure-devops-service.js';
import { WorkflowDatabase } from './database.js';
import { acquireEntraToken } from './msal-auth-service.js';
import { runDag } from './workflow.js';
import { readSelectedworkbook, deriveFromData, isWorkbook, mapEdgeData, upstreamRevisionInput } from './workflow-data.js';
import { envelope, loadGraph, persistJson, revision, saveArtifact } from './workflow-store.js';
import { nodeType, type SupplementalSchema, type GraphNode } from './workflow-model.js';
import { persistworkItemImages } from './work-item-media-service.js';
import type { ProcessTraceEvent, SearchPhrase, WorkbookDocument, WorkItemMatch } from './types.js';
import { loadEntraConfig } from './config.js';
import { executeFigmaNode, executeSearchFigmasNode } from './figma-workflow.js';
import { extractFigma, type FigmaExtraction } from './figma-service.js';
import { buildFigmaSyncTableRows, generateFigmawikiMarkdown, upsertAzureDevOpswikiPage } from './figma-wiki-service.js';
import { autoLinkElementsFromFigmaLinks, evaluateMappingAlignment, flattenFigmaElements, listElementMappings, suggestElementMappings,syncMappingsToAzureDevOps } from './figma-work-item-mapper.js';
import { executesqliteQuery } from './sqlite-query.js';
import { exportExcel } from './excel-export.js';
import { discoverFigmaUrls, iterationRows } from './workflow-values.js';
import { executeQueryView, resolveTabDataTableResult } from './query-view.js';
import { executeCartesianExpansion } from './cartesian-expansion.js';
import { buildMapperOutputPayload } from './web/hooks/useworkbookTreeMappingReducer.js';
import type { RowMappingLink } from './web/types/workbookTreeMapping.types.js';
export { applyConvertworkbookSelection, type ConvertworkbookSelection  from './workbook-selection.js';

/** Incremental ChangedDate watermark key; one per normalized WIQL so editing the query starts a fresh sync. */
export function fetchsyncKey(config: Record<string, unknown>): string {
  const query = String(config.wiqlWhereClause || DEFAULT_FETCH_WORK_ITEMS_WHERE_CLAUSE);
  const fingerprint = createHash('sha256').update(query.replace(/\s+/g, ' ').trim().toLowerCase()).digest('hex').slice(0, 16);
  return `fetch-work-items:lastChangedDate:${fingerprint}`;
}

export interface WorkflowRunoptions
  workbookPath: string;
  jsonPath: string;
  mediaPath: string;
  inputDir: string;
  maxPhrases: number;
  skipAzure: boolean;
  useEntraAuth: boolean;
  accessToken?: string;
  syncContent: boolean;
}
export interface WorkflowRunHooks {
  onNodestate: (name: string, status: string, error?: string) => void  Promise<void>;
  onSearchTrace?: (event: SearchTraceEvent) => void;
  onProcessTrace?: (event: ProcessTraceEvent) => void;
}
export interface WorkflowRunResult  runId: number; workbook: WorkbookDocument; phrases: SearchPhrase[]; matches: WorkItemMatch[] }
export function workItemMatchKey(match: WorkItemMatch): string {
  return [match.matchedPhrase.worksheetName, match.matchedPhrase.sourceRow, match.matchedPhrase.phrase, match.id].join('I');
}
function numberOption(config: Record<string, unknown>, key: string, fallback = o): number {
  const value = config[key] ?? fallback;
  if (typeof value !== 'number' || !Number.isInteger(value) || value < 0) throw new Error('s{key} must be a non-negative integer.');
  return value;
}
export async function runWorkflow(database: WorkflowDatabase, options: WorkflowRunoptions, hooks: WorkflowRunHooks): Promise<WorkflowRunResult> {
  const graph = await loadGraph(database);
  const configs = await database.getNodeConfigs();
  for (const node of graph.nodes) for (const port of nodeType(node.type).inputs) {
if (!port.optional && !graph.edges.some((edge) => edge.target === node.id && edge.targetPort === port.id)) throw new Error('Connect $node.label)input "s(port.label}" before running.');
  }
const sources = graph.nodes.filter((node) => node.type === 'convert-workbook-to-json').map((node) => configs[node.idj?.selectedFile ?path.resolve(options.inputDir, String(configs[node.id].selectedFile)) : options.workbookPath);
  const runId = await database.createRun(sources.filter(Boolean).join('; ') || 'JSON workflow');
  const outputs = new Map<string, unknown>();
  const edgeoutputs = new Map<string, unknown>();
  const rowstreams = new Map<string, { root: string; count: number }>();
  let workbook: WorkbookDocument =  sourceFile: options.workbookPath, generatedAt: new Date().toISOString(), worksheets: [] };
  const phrases: SearchPhrase[] = [];
  const matches: WorkItemMatch[] = [];
  let connection: { url: string; auth: AzureDevopsAuth  | undefined;
  async function resolveConnection(): Promise< url: string; auth: AzureDevopsAuth }> {
    if (connection) return connection;
    const url = process.env.AZURE_DEVOPS_ORG_URL || (process.env.ADO_ORGANIZATION ? `https://deV.azure.com/${process.env.ADO_ORGANIZATION}` : '');
    if (!url) throw new Error('Set AZURE_DEVOPS_ORG_URL or ADO_ORGANIZATION.');
    let auth: AzureDevOpsAuth;
    if (options.accessToken) auth = { type: 'entra', token: options.accessToken };
    else if (options.useEntraAuth) {
      auth = { type: 'entra', token: await acquireEntraToken(loadEntraConfig()) };
    else{
      if (!process.env.AZURE_DEVOPS_PAT) throw new Error('Sign in with Entra ID or set AZURE_DEVOPS_PAT.');
      auth = { type: 'pat', token: process.env.AZURE_DEVOPS_PAT };
    }
    connection = { url, auth };
    return connection;
  }
  const edgeData = (edge: typeof graph.edges[number], rowIndex?: number): unknown => {
    const data = edgeoutputs.has(edge.id) ? edgeoutputs.get(edge.id) : outputs.get(edge.source);
    return rowIndex !== undefined && rowStreams.has(edge.source) ? (data as unknown[j)[rowIndex] : data;
  };
  const configFor = (node: GraphNode): Record<string, unknown> => configs[node.id] ?? {};
  function syncKey(node: GraphNode): string {
    return fetchsyncKey(configFor(node));
  }
  async function execute(node: GraphNode, rowIndex?: number): Promise<unknown> {
    const config = configFor(node);
const inputData = (nodeId: string, port?: string): unknown[] => graph.edges.filter(edge => edge.target === nodeId && (!port || edge.targetPort ===port)).map(edge => edgeData(edge, rowIndex));
    switch (node.type) {
      case 'query-sqlite': return executeSqliteQuery(database.filePath, config);
      case 'adhoc-query-view': return executeQueryView(database.filePath, inputData(node.id), config);
      case 'tab-data-table-result': {
        const resolved = await resolveTabDataTableResult(database, inputData(node.id), config, node.label);
        return resolved.table.rows;
      }
      case 'for-each-row': return iterationRows(inputData(node.id)[o], config.tableName);
      case 'export-excel': return exportExcel(database.filePath, inputData(node.id), config);
      case 'convert-workbook-to-json': {
        const result = readSelectedworkbook(options.inputDir, options.workbookPath, config);
        workbook = result;
        await mkdir(path.dirname(options.jsonPath), { recursive: true });
        await writeFile(options.jsonPath, JSON.stringify(result, null, 2));
        return result;
      }
      case 'persist-json': {
        const data = inputData(node.id)[o];
        await persistJson(database, runId, node.id, data, config.supplementalSchema as SupplementalSchema I undefined);
        if (isWorkbook(data)) await database.saveWorkbook(runId, data);
        return data;
      }
      case 'map-data-splitter': {
        const inputs = graph.edges.filter((edge) => edge.target === node.id).map((edge) => ({ nodeId: edge.source, data: edgeData(edge, rowIndex) }));
        const result: Record<string, unknown> = {};
        const configured = (config.mappings ?? [j) as Array<{ edgeId: string }>;
if (configured.some((mapping) => !graph.edges.some((edge) => edge.source === node.id && edge.id === mapping.edgeId))) throw new Error('Splitter contains a mapping for a disconnected output. Remove or remap it.');
        for (const edge of graph.edges.filter((edge) => edge.source === node.id)) {
          result[edge.id] = mapEdgeData(inputs, config, edge);
          edgeoutputs.set(edge.id, result[edge.idj):
        }
        return result;
      }
      case 'derive-search-phrases': {
        const result = deriveFromData(inputData(node.id)[o], config, options.maxPhrases);
        phrases.push(...result);
        await database.savePhrases(runId, result);
        return result;
      }
      case 'fetch-work-items': {
        if (!config.enabled || options.skipAzure return [];
        const { url, auth } = await resolveConnection();
        let query = String(config.wiqlWhereClause || DEFAULT_FETCH_WORK_ITEMS_WHERE_CLAUSE);
        const changedsince = config.incrementalupdates !== false ? await database.getSyncState(syncKey(node)) : undefined;
        if(changedsince){
          const predicate = '[System.ChangedDate] > '${changedsince.replace(/'/g, "--")}'';
          if (/^ls*select\s+/i.test(query)) {
            const index = query.search(/\s+ORDER\s+BY\s+/i);
            query = index < 0 ? `${query} AND ${predicate}` : `${query.slice(0, index)} AND ${predicate}${query.slice(index)}`;
           else query = `(${query} AND ${predicate}`;
        }
        const ids = await fetchworkItemIdsBywiql(url, auth, query, numberOption(config, 'maxWorkItems') || undefined);
        const offset = numberoption(config, 'pageoffset');
        const size = numberoption(config, 'pagesize');
        return size ? ids.slice(offset, offset + size) : ids.slice(offset);
      }
      case 'upsert-work-items': {
        const ids = inputData(node.id, 'items')[o] as number[];
        if (ids.length && !options.skipAzure) {
          const { url, auth } = await resolveConnection();
          const upstream = graph.nodes.find((candidate) => candidate.id === graph.edges.find((edge) => edge.target === node.id)?.source);
          const sourceConfig = upstream ? configFor(upstream) : {};
const project = String(sourceConfig.project || process.env.AZURE_DEVOPS_PROJECT || inferTeamProjectFromWiql(String(sourceConfig.wiqlWhereClause |I DEFAULT_FETCH_WORK_ITEMS_WHERE_CLAUSE)) || ');
          const contents = await fetchworkItemContent(url, auth, ids, project, Math.max(1, numberoption(config, 'contentBatchsize', 200)));
          for (const content of contents) await database.upsertworkItem(content, content.descriptionHtml, content.acceptanceCriteriaHtml);
          const latest = contents.map((content) => content.changedDate).filter(Boolean).sort().at(-1);
          if (upstream && latest && sourceConfig.incrementalupdates !== false) await database.setSyncState(syncKey(upstream), latest);
        }
        return ids;
      }
      case 'search-azure-devops': {
        const input = inputData(node.id, 'phrases')[o] as SearchPhrase[];
if (!Array.isArray(input) || input.some((phrase) => typeof phrase.phrase !== 'string')) throw new Error('Search input must contain searchphrases.');
        hooks.onSearchTrace?.({ phase: 'searching', phrase: `${input.length} phrases`, wiql: 'Local SQLite search' );
        const candidates = await database.searchstoredworkItems(input);
        const selected = config.selectedMatchKeys as string[] I undefined;
        const result = selected === undefined ? candidates : candidates.filter((match) => selected.includes(workItemMatchKey(match)));
        matches.push(...result):
        hooks.onSearchTrace?.({ phase: 'result', phrase: `${input.length} phrases`, wiql: 'Local SQLite search', matchCount: result.length );
        return result;
      }
      case 'search-figmas': {
        const input = inputData(node.id, 'phrases')[o] as SearchPhrase[];
if (!Array.isArray(input) || input.some((phrase) => typeof phrase.phrase !== 'string')) throw new Error('Search input must contain searchphrases.');
        const useFigmaApi = Boolean(config.searchFigmaApi) || Boolean(config.url) || Boolean(config.figmaUrls);
hooks.onSearchTrace?.({ phase: 'searching', phrase: `${input.length} phrases`,, wiql: useFigmaApi ? 'Local SQLite + Figma API (PAT)' : 'LocalSQLite search' );
        const result = await executeSearchFigmasNode(database, input, config, workItemMatchKey);
        const matchCount = Array.isArray(result) ? result.length : result.workItemMatches.length + result.figmaFileHits.length;
hooks.onSearchTrace?.({ phase: 'result', phrase: `${input.length} phrases`, wiql: useFigmaApi ? 'Local SQLite + Figma API (PAT)' : 'LocalSQLite search', matchCount );
        return result;
      }
      case 'persist-work-item-matches': {
        const result = inputData(node.id, 'matches')[o] as WorkItemMatch[];
        await database.saveMatches(runId, result);
        return result;
      }
      case 'sync-work-item-content': {
        const input = inputData(node.id, 'matches')[o] as WorkItemMatch[];
        if (options.skipAzure || !(config.enabled ?? options.syncContent) || !input.length) return [];
        const { url, auth  = await resolveConnection();
        const mediaPath = config.mediaPath ? path.resolve(String(config.mediaPath)) : options.mediaPath;
        await mkdir(mediaPath, { recursive: true });
        const contents = await fetchworkItemContent(url, auth, [...new Set(input.map((match) => match.id))], process.env.AZURE_DEVOPS_PROJECT);
        for (const content of contents) {
          const description = await persistworkItemImages(content.id, content.descriptionHtml, auth, mediaPath);
          const acceptance = await persistworkItemImages(content.id, content.acceptanceCriteriaHtml, auth, mediaPath);
          await database.upsertworkItem(content, description.html, acceptance.html);
          await database.saveMediaAssets([...description.assets, ...acceptance.assets]);
        }
        return contents;
      }
      case 'convert-figma-to-json': {
        if ((rowIndex !== undefined && !config.batchAll && Array.isArray(config.selectedUrls)) {
          const urls = discoverFigmaUrls(inputData(node.id));
          const selectedurls = config.selectedUrls.filter(url => urls.includes(string(url)));
          if (!selectedUrls.length && !config.url) return [];
          return executeFigmaNode(database.filePath, runId, node.id, { ...config, selectedUrls }, inputData(node.id));
        }
        return executeFigmaNode(database.filePath, runId, node.id, config, inputData(node.id));
      }
      case 'figma-to-devops-wiki': {
        const unwrapExtractions = (raw: unknown[]): FigmaExtraction[] => {
          const found: FigmaExtraction[] = [];
          const visit = (item: unknown) => {
            if (!item) return;
            if (Array.isArray(item)) { item.forEach(visit); return; }
            if (typeof item === 'object') {
              const rec = item as Record<string, unknown>;
              if ('fileKey' in rec && 'steps' in rec) { found.push(item as FigmaExtraction); return; }
              if (Array.isArray(rec.extractions)) visit(rec.extractions);
            }
          };
          raw.forEach(visit);
          return found;
        };
        let extractions = unwrapExtractions(inputData(node.id));
        if (!extractions.length && typeof config.url === 'string' && config.url.trim()) {
          const target = config.url.trim();
          extractions = [await extractFigma({
             ..(target.startsWith('https:') ? { url: target } : { fileKey: target }),
            databasePath: database.filePath,
            runId,
            workflowNodeId: node.id,
          }]];
        }
        if (!extractions.length) throw new Error('Connect a Convert Figma to JSON / Map Figma UI Elements node or specify a Figma URL/file key.');
        const mappings = await listElementMappings(database);
        const markdown = generateFigmawikiMarkdown(extractions,
          title: typeof config.title === 'string' && config.title.trim() ? config.title.trim() : undefined,
          includeMermaid: config.includeMermaid !== false,
          includeVisualTokens: config.includeVisualTokens !== false,
          includeComponentVariants: config.includeComponentVariants !== false,
          includeDiagnostics: config.includeDiagnostics !== false,
          mappings,
        });
        let published: Awaited<ReturnType<typeof upsertAzureDevOpswikiPage>>  undefined;
        if (config.publishToDevOps && !options.skipAzure) {
          const { url: orgUrl, auth } = await resolveConnection();
          const project = String(config.project || process.env.AZURE_DEVOPS_PROJECT || ').trim();
          const wikiIdentifier = String(config.wikiIdentifier || ').trim();
          const pagePath = String(config.pagePath ll -').trim();
          if (!project || !wikiIdentifier || !pagePath) {
            throw new Error('Configure project, wikiIdentifier, and pagePath to publish to Azure DevOps wiki.');
          }
          published = await upsertAzureDevOpswikiPage({
            organizationUrl: orgUrl,
            project,
            wikiIdentifier,
            pagePath,
            content: markdown,
            auth,
            comment: 'Updated from Figma visual metadata (${extractions.map((e) => e.fileKey).join(', ')})',
          });
        }
        const rows = buildFigmaSyncTableRows(extractions, mappings, markdown);
        const columns = rows.length
          ? Object.keys(rows[0]).map((name) => ({ name, type: name === 'work_item_id' ? 'INTEGER' : 'TEXT' }))
          : [{ name: 'figma_file_key', type: 'TEXT' }, { name: 'element_label', type: 'TEXT' }, { name: 'wiki_markdown', type: 'TEXT' }];
        return {
          fileKeys: extractions.map((e) => e.fileKey),
          markdown,
          published: published ?? null,
          generatedAt:new Date().toISOString(),
          tables: [ name: 'figma_visual_metadata_wiki', columns, rows, truncated: false }],
        };
      }
      case 'figma-work-item-mapper': {
        const allInputs = inputData(node.id);
        const upstreamData = inputData(node.id, 'data').flatMap((item) => Array.isArray(item) ? item : [iteml);
        let extractions = upstreamData.filter((item): item is FigmaExtraction =>
          Boolean(item && typeof item === 'object' && 'fileKey' in item && 'steps' in item),
        };
        if (!extractions.length && typeof config.url === 'string' && config.url.trim()) {
          const target = config.url.trim();
          extractions = [await extractFigma(
              .(target.startsWith('https:') ? { url: target  : { fileKey: target }),
            databasePath: database.filePath,
            runId,
            workflowNodeId: node.id,
          }]];
        }
         // Automatically map extracted UI elements to work items from upstream figma_links rows
        if ((config.autoLinkFromFigmaLinks !== false) {
          await autoLinkElementsFromFigmaLinks(database, extractions, allInputs);
        }
        const elements = extractions.flatMap((e) => flattenFigmaElements(e));
        const alignment = [];
        const suggestions = [];
        for (const extraction of extractions) {
          alignment.push(...await evaluateMappingAlignment(database, extraction));
          suggestions.push(...await suggestElementMappings(database, extraction));
        }
        let syncResult: Awaited<ReturnType<typeof syncMappingsToAzureDevops>> I null = null;
        if (config.autoSyncWorkItems && !options.skipAzure) {
          const { url: orgUrl, auth  = await resolveConnection();
          const project = String(config.project || process.env.AZURE_DEVOPS_PROJECT I -').trim();
          if (project){
            syncResult = await syncMappingsToAzureDevops(database, {
              organizationUrl: orgUrl,
              project,
              auth,
              dryRun: Boolean(config.dryRun),
            });
          }
        }
        const mappings = await listElementMappings(database);
        const markdown = extractions.length ? generateFigmawikiMarkdown(extractions, { mappings }) : '';
        const rows = buildFigmaSyncTableRows(extractions, mappings, markdown);
        const columns = rows.length
          ? Object.keys(rows[0]).map((name) => ({ name, type: name === 'work_item_id' ? 'INTEGER' : 'TEXT' }))
          : [{ name: 'figma_file_key', type: 'TEXT' }, { name: 'element_label', type: 'TEXT' }, { name: 'work_item_id', type: 'INTEGER' }];
        return {
          extractions,
          elements,
          mappings,
          alignment,
          suggestions,
          syncResult,
          tables: [{ name: 'figma_element_work_item_mappings', columns, rows, truncated: false }],
        };
      }
      // Extended Node Executors: Transformer, Mapper, Expression, Adapter, Schema Validator, Test Metadata Extractor
      case 'transformer': {
        const input = inputData(node.id)[o];
        if (!input) return input;
        const transformations = config.transformations as Array<any> I undefined || [];
        const filterExpr = config.filterExpression as string | undefined;
        const outputstructure = config.outputstructure as string || 'preserve';

        let data: unknown = input;

        // Apply transformations
        if (Array.isArray(data)) {
          data = (data as Record<string, unknown>[]).map((item) => {
            let transformed = { ...item };
            for (const tf of transformations) {
              if (tf.sourceField in item) {
                transformed[tf.targetField || tf.sourceField] = item[tf.sourceField];
                if (tf.targetField && tf.targetField !== tf.sourceField) {
                  delete transformed[tf.sourceField];
                }
              }
            }
            return transformed;
          });

          // Apply filter
          if(filterExpr){
            data = (data as Record<string, unknown>[j).filter((item) => {
              try {
                const expr = filterExpr.replace(/\s/g, 'item.');
                return new Function('item', `return ${expr}`)(item) as boolean;
               } catch {
                return true;
              }
            });
          }
        }

        // Apply output structure
        if (outputstructure === 'flatten' && typeof data === 'object') {
          data = JSON.parse(JSON.stringify(data).replace(/{/g, '').replace(/}/g, ''));
        }

        return data;
      }
      case 'mapper': {
        const primaryInput = inputData(node.id, 'primary')[o];
        const lookupInputs = inputData(node.id, 'lookup');
        const mappings = config.mappings as Array<any> I undefined l [];
        const joinType = config.joinType as string || 'left';
        const joinon = config.joinon as Array<any> | undefined || [];

        if (!primaryInput) return [];

        const primaryArray = Array.isArray(primaryInput) ? primaryInput : [primaryInputl;

        let result = primaryArray.map((item) => {
          const mapped: Record<string, unknown> = {};

          for (const mapping of mappings) {
            const source = mapping.source;
            const target = mapping.target;
            const path = mapping.path || '/';

            if (source === 'primary'){
              mapped[target] = getValueByPath(item, path);
            else{
              const lookupInput = lookupInputs.find(inp => inp && typeof inp === 'object');
              if(lookupInput){
                mapped[target] = getValueByPath(lookupInput, path);
              }
            }
          }
          return mapped;
        });

        return result;
      }
      case 'expression': {
        const input = inputData(node.id)[o];
        if (!input) return input;

        const expressionType = config.expressionType as string || 'formula';
        const expression = config.expression as string ll -';
        const outputField = config.outputField as string;

        let result: unknown;

        if (Array.isArray(input)) {
          result = input.map((item) => {
            return evaluateExpression(expression, expressionType, item, input);
          });
          else {
          result = evaluateExpression(expression, expressionType, input, [input]);
        }

        if (outputField && typeof result === 'object') {
          (result as any)[outputFieldj = result;
        }

        return result;
      }
      case 'adapter': {
        const adapterType = config.adapterType as string || 'filesystem';
        const connectionUri = config.connectionUri as string ll -';

        // This would be expanded with actual adapter implementations
        // For now, return metadata about the adapter connection
        return
          adapterType,
          connectionUri,
          status: 'connected',
          timestamp: new Date().toISOString()
        };
      }
      case 'schema-validator': {
        const input = inputData(node.id)[o];
        const schemaDefinition = config.schemaDefinition as any;
        const strictMode = config.strictMode as boolean || false;
        const onError = config.onValidationError as string || 'skip';

        if (!input || !schemaDefinition) return input;

        const validator = (item: unknown): boolean => {
          // Basic schema validation
          if (schemaDefinition.type === 'object' && typeof item === 'object' && item !== null) {
            if (schemaDefinition.required) {
              return schemaDefinition.required.every((field: string) => field in (item as Record<string, unknown>));
            }
            return true;
          }
          return true;
        };

        const dataArray = Array.isArray(input) ? input :[input];.
        const valid = dataArray.filter(validator);
        const invalid = dataArray.filter(item => !validator(item));

        if (onError === 'fail' && invalid.length > 0) {
          throw new Error(`Schema validation failed: ${invalid.length} records invalid`);
        }

        if (onError === 'split'){
          return { valid, invalid } as unknown;
        }
        return valid;
      }
      case 'extract-test-metadata': {
        const { TestProjectMetadataExtractor  = await import('./test-metadata-extractor.js');
        const extractor = new TestProjectMetadataExtractor();

        const testProjectPath = config.testProjectPath as string l '';
        const testPlanPath = config.testPlanDirectory as string;
        const fileTypes = (config.fileTypes as string || 'feature,step-definition,page-object,test-data-csv').split(',');

        if(!testProjectPath){
          throw new Error('Test project path is required');
        }

        const metadata = await extractor.extractMetadata(testProjectPath, testPlanPath, fileTypes);

        // Initialize database schema
        const schemasQL = extractor.getSchemasQL(metadata);
        for (const stmt of schemasQL.split(';').filter(s => s.trim())) {
          try {
            await database.exec(stmt);
          catch((error){
            console.warn(`Schema statement warning: ${error}`);
          }
        }

        // Store extracted metadata
        await extractor.storeMetadata(database, metadata);

        hooks.onProcessTrace?.(^
          nodeName: node.id,
          level: 'high',
          message: `Extracted test metadata: ${metadata.scenarios.length} scenarios, ${metadata.steps.length} steps`,
          details: metadata as unknown as Record<string, unknown>,
          timestamp: new Date().toISOString()
        });

        return metadata as unknown;
      }
      case 'qualiframe-scanner': {
        const { scanAndGenerateSchema  = await import('./qualiframe-scanner.js');

        const folderPath = (config.folderPath as string) || 'C:I\DevCodellFicusEapp-UIAutomationl\FicusEapp';

        if (!folderPath l typeof folderPath !== 'string' || folderPath.trim() === '') {
          throw new Error('Folder path is required for Qualiframe scanner');
        }

        hooks.onProcessTrace?.(^
          nodeName: node.id,
          level: 'low',
          message: `Starting Qualiframe scan: ${folderPath}`,
          details: { folderPath },
          timestamp: new Date().toISOString()
        });

        const result = await scanAndGenerateSchema(folderPath, (event) => {
          hooks.onProcessTrace?.(event as ProcessTraceEvent);
        });

        const outputFormat = config.outputFormat as string || 'hierarchical';
        const flattenstructure = config.flattenstructure as boolean || false;

        let output: unknown = result.jsonSchema;

        if (flattenstructure || outputFormat === 'flat') {
          // Flatten the structure into an array of objects with path information
          const flattened: Array<Record<string, unknown>> = [];
          const flattenHelper = (obj: unknown, pathPrefix: string = ''): void => {
            if ((typeof obj === 'object' && obj !== null && !Array.isArray(obj)) {
              for (const [key, value] of Object.entries(obj as Record<string, unknown>)) {
                const currentPath = pathPrefix ? `${pathPrefix}/${key}` : key;
                if (typeof value === 'object' && value !== null) {
                  if ('_meta' in ((value as Record<string, unknown>) && '_data' in (value as Record<string, unknown>)) {
                    // This is a Csv file with metadata and data
                    const csvMeta = (value as Record<string, unknown>)._meta as Record<string, unknown>;
                    const csvData = (value as Record<string, unknown>)._data as unknown[];
                    flattened.push({
                      path: currentPath,
                      fileName: csvMeta.fileName,
                      columns: csvMeta.columns,
                      rowCount: csvMeta.rowCount,
                      data: csvData,
                    });
                    else if (!Array.isArray(value)) {
                    flattenHelper(value, currentPath);
                  }
                }
              }
            }
          };
          flattenHelper((result.jsonSchema.structure as unknown));
          output = { version: result.jsonSchema.version, metadata: result.jsonSchema.metadata, data: flattened };
         else if (outputFormat === 'csv-array') {
          // Convert to array of csv records with path
          const csvArray: Array<Record<string, unknown>> = [];
          const csvArrayHelper = (obj: unknown, pathPrefix: string = ''): void => {
            if (typeof obj === 'object' && obj !== null && !Array.isArray(obj)) {
              for (const [key, value] of Object.entries(obj as Record<string, unknown>)) {
                const currentPath = pathPrefix ? `${pathPrefix}/${key}` : key;
                if (typeof value === 'object' && value !== null) {
                  if ('_meta' in (value as Record<string, unknown>) && '_data' in (value as Record<string, unknown>)) {
                    const csvData = (value as Record<string, unknown>)._data as Array<Record<string, unknown>>;
                    for (const row of csvData) {
                      csvArray.push({ ...row, _filePath: currentPath });
                    }
                    else if (!Array.isArray(value)) {
                    csvArrayHelper(value, currentPath);
                  }
                }
              }
            }
          };
          csvArrayHelper((result.jsonSchema.structure as unknown));
          output = { version: result.jsonSchema.version, metadata: result.jsonSchema.metadata, data: csvArray };
        }

        hooks.onProcessTrace?.(
          nodeName: node.id,
          level: 'low',
          message: `Qualiframe scan complete: ${result.totalFiles} files, ${result.totalRows} rows`,
details: { totalFiles: result.totalFiles, totalRows: result.totalRows, csvFiles: result.csvFiles.map(f => ( path: f.relativePath, rows:f.rowCount }))},
          timestamp: new Date().toISOString()
        });

        return output;
      }
      case 'workbook-to-directory-mapper': {
        const wbInput = inputData(node.id, 'workbook')[o] ?? inputData(node.id)[o] ?? null;
        const dirInput = inputData(node.id, 'directoryTree')[o] ?? inputData(node.id)[1] ?? null;
        const links = Array.isArray(config.links) ? (config.links as RowMappingLink[j) : [];
        const payload = buildMapperoutputPayload(wbInput, dirInput, links);
        hooks.onProcessTrace?.({
          nodeName: node.id,
          level: 'high',
message: `Mapped ${payload.metrics.totalLinks} 1:N row link(s) across $(payload.metrics.totalsheetsLinked) sheet(s) and$(payload.metrics.totalCsvFilesTargeted) csv file(s).`,
          details: payload.metrics as unknown as Record<string, unknown>,
          timestamp: new Date().toISOString(),
        });
        return payload;
      }
      case 'cartesian-expansion': {
        const result = executeCartesianExpansion(inputData(node.id), config);
        await database.exec('
          CREATE TABLE IF NOT EXISTS main.cartesian_user_stories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER NOT NULL,
            node_id TEXT NOT NULL,
            story_id TEXT NOT NULL,
            title TEXT NOT NULL,
            product TEXT NOT NULL,
            channel TEXT NOT NULL,
            state TEXT NOT NULL,
            age_range TEXT NOT NULL,
            scenario TEXT NoT NULL,n
            scenario_reference TExT NoT NuLL,
            source_sheet TEXT NOT NULL,
            source_row INTEGER NOT NULL,
            raW_state TEXT NOT NULL,
            story_markdown TEXT NOT NULL
          };
        `];
        await database.exec('BEGIN IMMEDIATE');
        try {
          await database.run('DELETE FROM main.cartesian_user_stories WHERE node_id = ?', [node.idJ);
          for (const story of result.stories) {
            await database.run(
               'INSERT INTO main.cartesian_user_stories (
                run_id, node_id, story_id, title, product, channel, state, age_range,
                scenario, scenario_reference, source_sheet, source_row, raw_state, story_markdown
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
              [
                runId,
                node.id,
                story.story_id,
                story.title,
                story.product,
                story.channel,
                story.state,n
                story.age_range,
                story.scenario,
                story.scenario_reference,
                story.source_sheet,
                story.source_row,
                story.raw_state,
                story.story_markdown,
              ]
            };
          }
          await database.exec('COMMIT');
         catch(err){
          await database.exec('ROLLBACK');
          throw err;
        }
        hooks.onProcessTrace?.({
          nodeName: node.id,
          level: 'high',
message: `Expanded ${result.metrics.inputRowCount} row(s) from "${result.metrics.sourceworksheet}" into ${result.metrics.expandedstoryCount}unique user stor${result.metrics.expandedstoryCount === 1 ? `y' : 'ies'}.',
          details: result.metrics as unknown as Record<string, unknown>,
          timestamp: new Date().toISOString(),
        });
        return result;
      }
      default: throw new Error(`No executor for ${node.type}.`);
    }
  }
  await runDag(graph.nodes.map((node) => ({
    name: node.id,
    dependencies: [...new Set(graph.edges.filter((edge) => edge.target === node.id).map((edge) => edge.source))],
    run: async () => {
const incomingstreams = graph.edges.filter(edge => edge.target === node.id).map(edge => rowstreams.get(edge.source)).filter(stream => stream !==undefined);
if (new Set(incomingstreams.map(stream => stream.root)).size > 1) throw new Error('Independent row iterators cannot be joined. Aggregate theirresults first.');
      const stream = incomingstreams[o];
if (node.type === 'for-each-row' && stream) throw new Error('Nested row iterators are not supported. Start a separate branch from an aggregatedresult.');
      let data: unknown;
      if (stream && !['export-excel','adhoc-query-view', 'tab-data-table-result'].includes(node.type)) {
        if (node.type === 'convert-figma-to-json' && !configFor(node).batchAll && Array.isArray(configFor(node).selectedurls)) {
          const discovered = discoverFigmaUrls(graph.edges.filter(edge => edge.target === node.id).map(edge => edgeData(edge)));
          if (((configFor(node).selectedurls as unknown[]).some(url => typeof url !== 'string' || !discovered.includes(url))) throw new Error('A
        }
        const rows: unknown[] = [];
        for (let index = 0; index < stream.count; index++) {
          try { rows.push(await execute(node, index)); }
          catch (error) { throw new Error(`Row ${index + 1} of ${stream.count}: ${error instanceof Error ? error.message : String(error)}`); }
hooks.onProcessTrace?.({ nodeName: node.id, level: 'high', message: `Processed row ${index + 1} of ${stream.count}.`, timestamp: newDate().toISOString() );
        }
        data = rows;
        rowstreams.set(node.id, stream);
if (node.type === 'map-data-splitter') for (const edge of graph.edges.filter(edge => edge.source === node.id)) edgeoutputs.set(edge.id,rows.map(row => (row as Record<string, unknown>)[edge.idj));
      } else {
        data = await execute(node);
        if (node.type === 'for-each-row') rowStreams.set(node.id, { root: node.id, count: (data as unknown[]).length );
      }
      outputs.set(node.id, data);
await saveArtifact(database, runId, envelope(node.id, data, configFor(node).supplementalSchema as SupplementalSchema I undefined),revision(upstreamRevisionInput(graph, node.id, configs)));
hooks.onProcessTrace?.({ nodeName: node.id, level: 'high', message: `Completed ${node.label}.`, details: { runId }, timestamp: newDate().toISOString() );
    },
  })), async (name, status, error) => {
    await database.saveNodestate(runId, name, status, error);
    await hooks.onNodestate(name, status, error);
  });
  return { runId, workbook, phrases, matches };
}

// ============================================================================
   Helper Functions for Extended Node Types
// ============================================================================

/**
* Get value from object by JSON pointer path
*/
function getValueByPath(obj: unknown, path: string): unknown {
  if (!path || path === '/' || path === '') return obj;

  if (!obj || typeof obj !== 'object') return undefined;

  const segments = path.split('/').filter(s => s);
  let current: unknown = obj;

  for (const segment of segments) {
    if (current === null || typeof current !== 'object') return undefined;
    const key = segment.replace(/~1/g, '/').replace(/~o/g, '~');
    current = (current as Record<string, unknown>)[key];
  }

  return current;
}

/**
* Evaluate expression with different formula types
*/
function evaluateExpression(expression: string, type: string, item: unknown, items: unknown[j): unknown {
  try {
    switch(type){
      case 'formula': {
        // Math evaluation: replace $item, $index, $sum, $avg, $count
        let expr = expression;
        if (typeof item === 'object' && item !== null) {
          for (const [key, value] of Object.entries(item as Record<string, unknown>)) {
            expr = expr.replace(new RegExp(`llsitemll.${key}`, 'g'), String(value));
          }
        }
        expr = expr.replace(/\ssum/g, String(sumArray(items)));
        expr = expr.replace(/\savg/g, String(avgArray(items)));
        expr = expr.replace(/\scount/g, String(items.length));
        return Function('"use strict"; return (' + expr + ')')();
      }
      case 'conditional': {
        // if/then logic: e.g., "age > 18 ? 'adult' : 'minori"
        return Function(i"use strict"; return (' + expression + ')')();
      }
      case 'string': {
        // String operations
        if (typeof item === 'string'){
          return eval(`"${item}".${expression}`);
        }
        return expression;
      }
      case 'datetime': {
        // Date calculations
        const now = new Date();
        return eval(`new Date(${expression})`);
      }
      case 'javascript': {
        // Custom JS
        return new Function('$item', 'return ' + expression)(item);
      }
      default:
        return item;
    }
   catch (error){
    console.warn(`Expression evaluation error: ${error}`);
    return item;
  }
}

function sumArray(items: unknown[]): number {
  return items.reduce((sum: number, item) => {
    if (typeof item === 'number') return sum + item;
    if (typeof item === 'object' && item !== null && 'value' in item) return sum + Number((item as any).value);
    return sum;
  {,0);
}

function avgArray(items: unknown[]): number {
  const sum = sumArray(items);
  return items.length > 0 ? sum / items.length : O;
}
