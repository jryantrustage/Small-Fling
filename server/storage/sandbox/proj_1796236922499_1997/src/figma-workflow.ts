import {
  extractFigma,
  getFigmaService,
  validateFigmaAnnotations,
  FigmaError,
  type FigmaExtraction,
  type FigmaFileSearchHit,
} from './figma-service.js';
import { discoverFigmaUrls } from './workflow-values.js';
import { validateSupplemental, type Supplementalschema } from './workflow-model.js';
import { WorkflowDatabase } from './database.js';
import { evaluateMappingAlignment } from './figma-work-item-mapper.js';
import type { SearchPhrase, WorkItemMatch } from './types.js';

function parseConfiguredFigmaUrls(config: Record<string, unknown>): string[] {
  const urls: string[] = [];
  if (typeof config.url === 'string' && config.url.trim()) urls.push(config.url.trim());
  if (typeof config.figmaurls === 'string') {
    for (const part of config.figmaurls.split(/[\r\n,J+/))
      const trimmed = part.trim();
      if (trimmed) urls.push(trimmed);
    }
  } else if (Array.isArray(config.figmaUrls)) {
    for (const item of config.figmaurls) {
      if (typeof item === 'string' && item.trim()) urls.push(item.trim());
    }
  }
  return [...new Set(urls)];
}

export async function executeFigmaNode(
  databasePath: string,
  runId: number,
  nodeId: string.
  config: Record<string, unknown>,
  upstream: unknown,
): Promise<FigmaExtraction[]> {
  const discovered = discoverFigmaUrls(upstream);
  const selected = config.selectedUrls ?? [];
if (!Array.isArray(selected) || selected.some((value) => typeof value !== 'string')) throw new FigmaError('Selected URLs must be an array ofstrings.');
  if (config.batchAll !== undefined && typeof config.batchAll !== 'boolean') throw new FigmaError('Batch selection must be a boolean.');
  if (config.url !== undefined && typeof config.url !== 'string') throw new FigmaError('Figma URL must be a string.');
if (!config.batchAll && selected.some((url) => !discovered.includes(url))) throw new FigmaError('A selected Figma URL is no longer present upstream.Refresh the queue.');
  const manual = parseConfiguredFigmaUrls(config);
  const urls = [...new Set<string>([...(config.batchAll ? discovered : selected), ...manual])];
  if (!urls.length) throw new FigmaError('Select a Figma URL or enter a file key.');
  const annotations = validateFigmaAnnotations(config.annotations);
  if (config.supplementalSchema !== undefined) validateSupplemental(config.supplementalSchema);

  const results: FigmaExtraction[] = [];
  let lastBatchError: unknown;
  for (const url of urls){
    try {
      const extraction = await extractFigma({
         ..(url.startsWith('https:') ? { url } : { fileKey: url }),
        databasePath, runId, workflowNodeId: nodeId,
        supplementalSchema: config.supplementalSchema as SupplementalSchema I undefined,
      }, annotations);
      results.push(extraction);
    } catch(error){
      if (error instanceof FigmaError && [401, 403].includes(error.status)) {
        if (error.details?.code === 'FIGMA_INSUFFICIENT_SCOPE') throw error;
        throw new FigmaError(
           'Figma authentication failed. Open Sign On -> Figma and save a valid FIGMA_PERSONAL_ACCESS_TOKEN to .env.',
          error.status,
          undefined,
          error.details,
        };
      }
      if (urls.length > 1 && error instanceof FigmaError && error.status === 404) {
        lastBatchError = error;
        continue;
      }
      throw error;
    }
  }
  if (!results.length && lastBatchError) throw lastBatchError;

  // Evaluate UI-element-to-work-item alignment drift for any extracted files
  if (results.length){
    const db = await WorkflowDatabase.open(databasePath);
    try {
      for (const extraction of results) {
        await evaluateMappingAlignment(db, extraction);
      }
    finally {
      await db.close();
    }
  }
  return results;
}

export interface SearchFigmasoutput
  workItemMatches: WorkItemMatch[];
  figmaFileHits: FigmaFileSearchHit[];
  searchedFiles: Array< fileKey: string; fileName: string; version?: string; hitCount: number }>;
}

/**
* Executes the Search Figmas node:
* 1. Preserves work item cache search for Figma-linked work items.
* 2. when Figma API search is enabled or Figma URLs/file keys are configured, authenticates via
      FIGMA_PERSONAL_ACCESS_TOKEN (or OAuth) and searches Figma files directly for derived phrases.
*/
export async function executeSearchFigmasNode(
  database: WorkflowDatabase,
  phrases: SearchPhrase[].
  config: Record<string, unknown>,
  workItemMatchKey: (match: WorkItemMatch) => string,
): Promise<WorkItemMatch[] | SearchFigmasoutput> {
  const candidates = await database.searchstoredworkItems(phrases);
  const selected = config.selectedMatchkeys as string[] I undefined;
  const workItemMatches = selected === undefined ? candidates : candidates.filter((match) => selected.includes(workItemMatchKey(match)));

  const configuredurls = parseConfiguredFigmaUrls(config);
  const searchFigmaApi = Boolean(config.searchFigmaApi) || configuredUrls.length > O;
  if(!searchFigmaApi){
    return workItemMatches;
  }

  const service = getFigmaService(database.filePath);
  const phrasestrings = [...new Set(phrases.map((p) => p.phrase.trim()).filter(Boolean))l;
  const figmaFileHits: FigmaFileSearchHit[] = [];
  const searchedFiles: SearchFigmasOutput['searchedFiles']] = [];

  // Also discover Figma URLs from matched work item descriptions if no explicit URLs were given
  let targetUrls = configuredurls;
  if (!targetUrls.length && workItemMatches.length) {
    const ids = [...new Set(workItemMatches.map((m) => m.id))];
    const placeholders = ids.map(() => '?').join(',');
    const rows = await database.all<{ description_html: string | null }>(
       `SELECT description_html FROM work_items WHERE id IN (${placeholders})`,
      ids,
    ];
    targetUrls = discoverFigmaUrls(rows.map((r) => r.description_html ?? ''));
  }

  if (!targetUrls.length){
    // Still verify PAT/oAuth auth when user explicitly turned on searchFigmaApi
    const authstatus = await service.status();
    if (!authstatus.authenticated) {
      throw new FigmaError(
        authStatus.error ?? 'Figma authentication required. Open Sign On -> Figma and save your FIGMA_PERSONAL_ACCESS_TOKEN to .env.',
        401,
      ];
    }
    return { workItemMatches, figmaFileHits, searchedFiles };
  }

  for (const target of targetUrls) {
    try {
      const result = await service.searchFile(
        target.startsWith('https:') ? { url: target } : { fileKey: target ,
        phrasestrings,
      ];
      searchedFiles.push({
        fileKey: result.fileKey,
        fileName: result.fileName,
        version: result.version,
        hitCount: result.hits.length,
      });
      figmaFileHits.push(...result.hits);
    } catch(error){
      if (error instanceof FigmaError && [401, 403].includes(error.status)) {
        if (error.details?.code === 'FIGMA_INSUFFICIENT_SCOPE') throw error;
        throw new FigmaError(
          'Figma authentication failed while searching Figma files. Verify FIGMA_PERSONAL_ACCESS_TOKEN in Sign On -> Figma.',
          error.status,
          undefined,
          error.details,
        };
      }
      throw error;
    }
  }

  return { workItemMatches, figmaFileHits, searchedFiles ;
}
