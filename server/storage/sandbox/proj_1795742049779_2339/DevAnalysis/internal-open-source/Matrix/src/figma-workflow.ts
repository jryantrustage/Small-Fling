import { extractFigma, validateFigmaAnnotations, FigmaError } from './figma-service.js';
import { discoverFigmaUrls } from './workflow-values.js';
import { validateSupplemental, type SupplementalSchema } from './workflow-model.js';

export async function executeFigmaNode(databasePath: string, runId: number, nodeId: string, config: Record<string, unknown>, upstream: unknown) {
  const discovered = discoverFigmaUrls(upstream);
  const selected = config.selectedUrls ?? [];
  if (!Array.isArray(selected) || selected.some((value) => typeof value !== 'string')) throw new FigmaError('Selected URLs must be an array of strings.');
  if (config.batchAll !== undefined && typeof config.batchAll !== 'boolean') throw new FigmaError('Batch selection must be a boolean.');
  if (config.url !== undefined && typeof config.url !== 'string') throw new FigmaError('Figma URL must be a string.');
  if (!config.batchAll && selected.some((url) => !discovered.includes(url))) throw new FigmaError('A selected Figma URL is no longer present upstream. Refresh the queue.');
  const manual = typeof config.url === 'string' ? config.url.trim() : '';
  const urls = [...new Set<string>([...(config.batchAll ? discovered : selected), ...(manual ? [manual] : [])])];
  if (!urls.length) throw new FigmaError('Select a Figma URL or enter a file key.');
  const annotations = validateFigmaAnnotations(config.annotations);
  if (config.supplementalSchema !== undefined) validateSupplemental(config.supplementalSchema);
  const results = [];
  for (const url of urls) results.push(await extractFigma({
    ...(url.startsWith('https:') ? { url } : { fileKey: url }),
    databasePath, runId, workflowNodeId: nodeId,
    supplementalSchema: config.supplementalSchema as SupplementalSchema | undefined,
  }, annotations));
  return results;
}
