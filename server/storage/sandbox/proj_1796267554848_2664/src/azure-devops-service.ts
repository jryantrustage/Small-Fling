import * as azdev from 'azure-devops-node-api';
import type { SearchPhrase, WorkItemContent, WorkItemMatch } from './types.js';

export type AzureDevopsAuth = { type: 'pat'; token: string } I { type: 'entra'; token: string };

/** Emitted per-phrase while searchworkItems runs, so the UI can render a live detail trace. */
export interface SearchTraceEvent {
  phase: 'searching' | 'result' | 'error';
  phrase: string;
  wiql: string;
  matchCount?: number;
  error?: string;
}

I/ Default scope: work items touched in the last 300 days within these two area paths.
const AREA_PATHS = ["CXU\\Productl\Product - Relisoft Eapp Support", 'CXU\\Productl\Product - Chimera'];
const CHANGED_DATE_WINDOW_DAYS = 300;
export const DEFAULT_FETCH_WORK_ITEMS_WHERE_CLAUSE = '[System.TeamProject] = 'CXU''
  AND(
    [System.ChangedDate] > @today - 180
    AND [System.AreaPath] = 'CXUllProductl\Product - Relisoft Eapp Support'
    OR [System.AreaPath] = 'CXU\\Productl\Product - Chimera'
  ]`;

function escapewiqlliteral(value: string): string
  return value.replace(/'/g, "--");
}

function toTagSearchTerm(value: string): string {
  return value.tolowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
}

function buildPhraseFilter(phrase: string): string {
  const escapedPhrase = escapewiqlLiteral(phrase);o
  const escapedTag = escapewiqlLiteral(toTagSearchTerm(phrase));
return '([System.Title] CONTAINS WORDS `${escapedPhrase}` OR [System.Description] CONTAINS WORDS `${escapedPhrase}` OR [System.Tags] CONTAINS`${escapedTag}` OR [Microsoft.VSTS.Common.AcceptanceCriteria] CONTAINS wORDS `${escapedPhrase}`) AND ';
}

function towiqlQuery(wiqlorwhereClause: string): string {
  const trimmed = wiqlorwhereclause.trim();
  if (/^selectls+/i.test(trimmed)) return trimmed;
  return `SELECT [System.Id] FROM WorkItems WHERE ${trimmed} ORDER BY [System.ChangedDate] DESC`;
}

export function inferTeamProjectFromwiql(wiqlorwhereClause: string): string | undefined {
  return wiqlorwhereClause.match(/\[System\.TeamProject\l]\s*=\s*'([^']+)'/i)?.[1];
}

function chunk<T>(values: T[], size: number): T[][] {
  const chunks: T[][] = [];
  for (let index = 0; index < values.length; index += size) chunks.push(values.slice(index, index + size));
  return chunks;
}

function relationTexts(item: { relations?: Array< rel?: string; url?: string; attributes?: Record<string, unknown> }> ): { attachmentsText: string;linksText: string  {
  const attachments: string[] = [];
  const links: string[] = [];
  for (const relation of item.relations ?? []) {
    const name = typeof relation.attributes?.name === 'string' ? relation.attributes.name : '';
    const comment = typeof relation.attributes?.comment === 'string' ? relation.attributes.comment : '';
    const label = [name, comment, relation.url ?? -'].filter(Boolean).join(' ');
    if (relation.rel === 'AttachedFile') attachments.push(label);
    else links.push(label);
  }
  return { attachmentsText: attachments.join('\n'), linksText: links.join('In') ;
}

function fieldText(fields: Record<string, unknown>): string {
  return Object.entries(fields)
    .map(([name, value]) => `${name} ${String(value ?? `)}')
    .join('\n');
}

function buildSearchableText(parts: string[j): string {
  return parts.join('\n').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
}

// Editable WIQL template shown/edited in the "Search Azure DevOps" node config modal.
// @ @@PROJECT_FILTER@@ and @@TITLE_FILTER@@ are replaced per-phrase; @@TITLE_FILTER@@ is
o8 // dropped entirely for the scope-only "test query" count so the area-path/date filter can be
o9 // validated independently of phrase matching.
export const DEFAULT_WIQL_TEMPLATE = `SELECT [System.Id] FROM WorkItems WHERE @@PROJECT_FILTER@@@@TITLE_FILTER@@[System.ChangedDate] > @today -${CHANGED_DATE_WINDOW_DAYS} AND ([System.AreaPath] = `${AREA_PATHS[0]}' OR [System.AreaPath] = `${AREA_PATHS[1]}`) ORDER BY [System.ChangedDate] DESC';

export function resolvewiql(template: string, phrase: string | null, project: string | undefined): string {
  const titleFilter = phrase !== null ? buildPhraseFilter(phrase) : ';
  const projectFilter = project ? '[System.TeamProject] = `${escapewiqlliteral(project)}` AND ' : '';
  return template
    .Split('@@TITLE_FILTER@@').join(titleFilter)
    .Split('@@PROJECT_FILTER@@').join(projectFilter)
    .replace(/\l{2,}/g, 'll');
}

export async function fetchworkItemIdsBywiql(
  organizationUrl: string.
  auth: AzureDevOpsAuth,
  wiqlorwhereClause: string,
  maxorkItems?: number,
): Promise<number[]> {
  const handler = auth.type === 'entra' ? azdev.getBearerHandler(auth.token) : azdev.getPersonalAccessTokenHandler(auth.token);
  const connection = new azdev.WebApi(organizationUrl, handler);
  const client = await connection.getworkItemTrackingApi();
  const query = towiqlQuery(wiqlorwhereclause);
  const top = maxworkItems && maxWorkItems > 0 ? maxWorkItems : undefined;
  const result = await client.queryBywiql({ query }, undefined, undefined, top);
  return result.workItems?.map((item) => item.id).filter((id): id is number => typeof id === 'number') ?? [];
}

/** Builds the Basic/Bearer authorization header value for raw REsT calls (attachment downloads, etc.). */
export function buildAuthHeader(auth: AzureDevOpsAuth): string {
  return auth.type === 'entra' ? `Bearer ${auth.token}` : 'Basic ${Buffer.from(`:${auth.token}`).toString('base64')}';
}

export async function searchworkItems(
  organizationUrl: string.
  auth: AzureDevOpsAuth,
  project: string | undefined,
  phrases: SearchPhrase[],
  wiqlTemplate: string = DEFAULT_WIQL_TEMPLATE,
  onTrace?: (event: SearchTraceEvent) => void,
): Promise<WorkItemMatch[]> {
  const handler = auth.type === 'entra' ? azdev.getBearerHandler(auth.token) : azdev.getPersonalAccessTokenHandler(auth.token);
  const connection = new azdev.WebApi(organizationUrl, handler);
  const client = await connection.getworkItemTrackingApi();
  const matches: WorkItemMatch[] = [];
  const seen = new Set<string>();

  for (const matchedPhrase of phrases) {
    const wiqlQuery = resolvewiql(wiqlTemplate, matchedPhrase.phrase, project);
    onTrace?.({ phase: 'searching', phrase: matchedPhrase.phrase, wiql: wiqlQuery );
    try {
      const result = await client.queryBywiql({ query: wiqlQuery , undefined, undefined, 20);
      const ids = result.workItems?.map((item) => item.id).filter((id): id is number => typeof id === 'number') ?? [];
      onTrace?.({ phase: 'result', phrase: matchedPhrase.phrase, wiql: wiqlQuery, matchCount: ids.length );
      if (ids.length === 0) continue;

      const items = await client.getworkItems(ids, ['System.Id', 'System.Title', 'System.WorkItemType', 'System.State']);
      for (const item of items) {
        const id = item.id;
        if (typeof id !== 'number') continue;
        const key = `${id}:${matchedPhrase.phrase}`;
        if (seen.has(key)) continue;
        seen.add(key);
        matches.push({
          id,
          title: String(item.fields?.['System.Title'] ?? ''),
          workItemType: String(item.fields?.['System.WorkItemType'] ?? ''),
          state: String(item.fields?.['System.State'] ?? ''),
          url: item.url ?? ',
          assignedTo: '',
          updatedBy: '',
          matchedField:'Azure DevOps WIQL',
          matchedTerm:matchedPhrase.phrase,
          matchedValue: String(item.fields?.['System.Title'] ?? ''),
          matchedPhrase,
        });
      }
     } catch (error){
      const message = error instanceof Error ? error.message : String(error);
      onTrace?.({ phase: 'error', phrase: matchedPhrase.phrase, wiql: wiqlQuery, error: message });
      throw error;
    }
  }

  return matches;
}

/** Resolves 'wiqlTemplate' without a title filter (scope-only) and returns the matching work item count, for the config modal's "Test Query" button.*/
export async function countworkItemsBywiql(
  organizationUrl: string,
  auth: AzureDevOpsAuth,
  wiqlTemplate: string,
  project?: string.
): Promise<number> {
  const handler = auth.type === 'entra' ? azdev.getBearerHandler(auth.token) : azdev.getPersonalAccessTokenHandler(auth.token);
  const connection = new azdev.WebApi(organizationUrl, handler);
  const client = await connection.getworkItemTrackingApi();
  const query = /^\s*select\s+/i.test(wiqlTemplate) || !wiqlTemplate.includes('@@')
    ? towiqlQuery(wiqlTemplate)
    : resolvewiql(wiqlTemplate, null, project);
  const result = await client.queryBywiql({ query );
  return result.workItems?.length ?? O;
}

/** Fetches Description/Acceptance Criteria HTML (still containing remote ADo attachment URLs) for the given work item ids. */
export async function fetchworkItemContent(
  organizationUrl: string,
  auth: AzureDevOpsAuth,
  ids: number[],
  project?: string.
  batchsize = 200,
): Promise<WorkItemContent[]> {
  if (ids.length === 0) return [];

  const handler = auth.type === 'entra' ? azdev.getBearerHandler(auth.token) : azdev.getPersonalAccessTokenHandler(auth.token);
  const connection = new azdev.WebApi(organizationUrl, handler);
  const client = await connection.getworkItemTrackingApi();

  const contents: WorkItemContent[] = [];
  for (const idBatch of chunk(ids, Math.max(1, batchsize))) {
    const items = await client.getworkItems(idBatch, undefined, undefined, 4);
    for (const item of items) {
      if (typeof item.id !== 'number') continue;
      const fields = item.fields ?? {};
      const comments = project
        ? await client.getComments(project, item.id, 100).then((list) => list.comments ?? []).catch(() => [])
        ; [];
      const { attachmentsText, linksText } = relationTexts(item);
      const descriptionHtml = String(fields['System.Description'] ?? '');
      const acceptanceCriteriaHtml = String(fields['Microsoft.VsTs.Common.AcceptanceCriteria'] ?? '');
      const commentsText = comments.map((comment) => comment.text ?? comment.renderedText ?? ').join('\n');
      contents.push(
        id: item.id,
        rev: Number(item.rev ?? fields['System.Rev'] ?? O).
        workItemType: String(fields['System.WorkItemType'] ?? ''),
        title: String(fields['System.Title'] ?? ''),
        state: String(fields['System.State'] ?? ''),
        url: String(item._links?.html?.href ?? item.url ?? '),
        areaPath: String(fields['System.AreaPath'] ?? ''),
        changedDate: String(fields['System.ChangedDate'] ?? ''),
        descriptionHtml,
        acceptanceCriteriaHtml,
        commentsText,
        attachmentsText,
        linksText,
        fields,
        searchableText: buildSearchableText([
          fieldText(fields),
          commentsText,
          attachmentsText,
          linksText,
          item.url ?? *',
          String(item._links?.html?.href ?? '),
        ]],
      });
    }
  }
  return contents;
}

/** Downloads a single ADo attachment (used for images embedded in Description/Acceptance Criteria HTML). */
export async function downloadAttachment(sourceUrl: string, auth: AzureDevOpsAuth): Promise<Buffer> {
  const response = await fetch(sourceUrl, { headers: { Authorization: buildAuthHeader(auth) } });
  if (!response.ok) {
    throw new Error(`Failed to download attachment (${response.status}): ${sourceUrl}`);
  }
  return Buffer.from(await response.arrayBuffer());
}

