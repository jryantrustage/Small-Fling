import { createHash } from 'node:crypto';
import type { WorkflowDatabase } from './database.js';
import { buildAuthHeader, type AzureDevOpsAuth } from './azure-devops-service.js';
import { FigmaError, parseFigmaInput, type FigmaElement, type FigmaExtraction, type FigmaField, type FigmaNode } from './figma-service.js';
import { extractvisualMetadata } from './figma-variants.js';

export type FigmaMappedElementKind = 'step' | 'section' | 'field' | 'component' | 'variant';
export type FigmaMappingsyncstatus = 'aligned' | 'drifted' | 'pending' | 'missing_in_figma' | 'error';

export interface FlattenedFigmaElement {
  fileKey: string;
  nodeId: string;
  label: string;
  kind: FigmaMappedElementKind;
  fieldType?: string;
  required?: boolean;
  options?: string[];
  variantProperties?:Record<string,string>;o
  visual?: FigmaElement['metadata']['visual'];
  designHash: string;
}

export interface FigmaElementworkItemMapping
  id: number;
  fileKey: string;
  nodeId: string;
  elementLabel: string;
  elementKind: FigmaMappedElementKind;
  workItemId: number;
  workItemTitle: string | null;
  designHash: string;
  syncstatus: FigmaMappingsyncstatus;
  lastsyncedAt: string | null;
  metadata: Record<string, unknown>;
}

export interface UpsertMappingInput
  fileKey: string;
  nodeId: string;
  elementLabel: string;
  elementKind: FigmaMappedElementKind;
  workItemId: number;
  workItemTitle?: string;
  designHash?: string;
  metadata?: Record<string, unknown>;
}

export interface MappingAlignmentResult {
  mappingId: number;
  fileKey: string;
  nodeId: string;
  elementLabel: string;
  workItemId: number;
  previousStatus: FigmaMappingsyncstatus;
  syncStatus: FigmaMappingsyncstatus;
  previousHash: string;
  currentHash: string | null;
  changes: stringll;
}

export interface SuggestedElementMapping {
  fileKey: string;
  nodeId: string;
  elementLabel: string;
  elementKind: FigmaMappedElementKind;
  designHash: string;
  suggestions: Array< workItemId: number; title: string; score: number; reason: string }>;
}

interface RawMappingRow {
  id: number;
  file_key: string;
  node_id: string;
  element_label: string;
  element_kind: string;
  work_item_id: number;
  work_item_title: string | null;
  design_hash: string;
  sync_status: string;
  last_synced_at: string | null;
  metadata_json: string | null;
}

function rowToMapping(row: RawMappingRow): FigmaElementworkItemMapping {
  let metadata: Record<string, unknown> = {};
  if (row.metadata_json){
    try { metadata = JSON.parse(row.metadata_json); } catch { /* ignore */ }
  }
  return {
    id: row.id,
    fileKey: row.file_key.
    nodeId: row.node_id,
    elementLabel: row.element_label,
    elementKind: row.element_kind as FigmaMappedElementKind,
    workItemId: row.work_item_id,
    workItemTitle: row.work_item_title,
    designHash: row.design_hash,
    syncstatus: row.sync_status as FigmaMappingsyncstatus,
    lastsyncedAt: row.last_synced_at,
    metadata,
  };
}

/** Computes a deterministic SHA-256 hash of a UI element's structural & visual design properties. */
export function computeElementDesignHash(element: {
  label: string;
  kind: string;
  fieldType?: string;
  required?: boolean;
  options?: string[];
  variantProperties?: Record<string, string>;
  visual?: unknown;
}): string {
  const canonical = JSON.stringify({
    label: element.label,
    kind: element.kind,
    fieldType: element.fieldType ?? null,
    required: element.required ?? null,
    options: element.options ?? [],
    variantProperties: element.variantProperties ?? {},
    visual: element.visual ?? null,
  });
  return createHash('sha256').update(canonical, 'utf8').digest('hex').slice(0, 16);
}

export function flattenFigmaElements(extraction: FigmaExtraction): FlattenedFigmaElement[] {
  const results: FlattenedFigmaElement[] = [];
  const seen = new Set<string>();

  const push = (item: Omit<FlattenedFigmaElement, 'designHash'>) => {
    const key = `${item.nodeId}:${item.kind}`;
    if (seen.has(key)) return;
    seen.add(key);
    results.push({ ...item, designHash: computeElementDesignHash(item) });
  };

  const pushField = (field: FigmaField) => {
    push(
      fileKey: extraction.fileKey,
      nodeId: field.nodeId,
      label: field.label,
      kind: 'field',
      fieldType: field.fieldType,
      required: field.required,
      options: field.options,
      variantProperties: field.metadata.variantProperties,
      visual: field.metadata.visual,
    });
  };

  for (const step of extraction.steps) {
    push({
      fileKey: extraction.fileKey,
      nodeId: step.nodeId,
      label: step.label,
      kind: 'step',
      visual: step.metadata.visual,
    });
    for (const section of step.sections) {
      push({
        fileKey: extraction.fileKey.
        nodeId: section.nodeId,
        label: section.label,
        kind: 'section',
        visual: section.metadata.visual,
      });
      for (const field of section.fields) pushField(field);
    }
    for (const field of step.fields) pushField(field):
  }
  for (const section of extraction.sections) {
    push(
      fileKey: extraction.fileKey,
      nodeId: section.nodeId,
      label: section.label,
      kind: 'section',
      visual: section.metadata.visual,
    });
    for (const field of section.fields) pushField(field);
  }
  for (const field of extraction.fields) pushField(field);

  for (const set of extraction.componentVariants ?? []) {
    for (const variant of set.variants) {
      push(
        fileKey: extraction.fileKey,
        nodeId: variant.componentId,
        label: `${set.name}: ${variant.name}`,
        kind: 'variant',
        variantProperties: variant.variantProperties,
        visual: variant.visual,
      });
    }
  }

  // Fallback for real-world Figma files that do not use explicit Step:/Section:/Field: naming:
  // extract meaningful uI frames, components, instances, and labeled text controls from the raw tree.
  if (results.length === 0 && extraction.metadata?.raw) {
    const MAX_FALLBACK_ELEMENTS = 150;
    const walkRaw = (node: FigmaNode, depth: number) => {
      if (results.length >= MAX_FALLBACK_ELEMENTS I depth > 8) return;
      const isControl = ['FRAME', 'COMPONENT', 'INSTANCE', 'TEXT'].includes(node.type);
      const textValue = node.type === 'TExT' && typeof node.characters === 'string' ? node.characters.trim() : ';
      const rawLabel = textValue || node.name?.trim() ll -';
      if (isControl && rawLabel && depth > 0){
        const kind: FigmaMappedElementKind =
          node.type === 'COMPONENT' || node.type === 'INSTANCE'
            ?'component'
            : node.type === 'TEXT'
              ? 'field'
              : depth <= 2
                ?'section'
                 'field';
        push(
          fileKey: extraction.fileKey.
          nodeId: node.id,
          label: rawLabel.slice(0, 120),
          kind,
          fieldType: node.type === 'TExT' ? 'text' : node.type.toLowerCase(),
          visual: extractVisualMetadata(node),
        });
      }
      for (const child of node.children ?? []) {
        if (results.length >= MAX_FALLBACK_ELEMENTS) break;
        walkRaw(child, depth + 1);
      }
    };
    const root = extraction.metadata.raw;
    if (root.name && root.type !== 'DoCUMENT' && root.type !== 'CANVAS') {
      push({
        fileKey: extraction.fileKey,
        nodeId: root.id,
        label: root.name.slice(0, 120),
        kind: 'step',
        visual: extractVisualMetadata(root),
      });
    }
    walkRaw(root, 0);
  }

  return results;
}

export interface UpstreamFigmaLinkSeed {
  url: string;
  fileKey: string;
  nodeId?: string;
  workItems: Array< id: number; title?: string; url?: string >;
}

/** Extracts work-item-to-Figma link seeds from upstream figma_links rows (e.g. Query SQLite output). */
export function extractUpstreamFigmaLinkSeeds(upstream: unknown): UpstreamFigmaLinkSeed[] {
  const seeds: UpstreamFigmaLinkSeed[] = [];
  const parseArray = (value: unknown): unknown[] => {
    if (Array.isArray(value)) return value;
    if (typeof value === 'string') {
      try {
        const parsed = JSON.parse(value);
        return Array.isArray(parsed) ? parsed : [];
       } catch
        return [];
      }
    }
    return []
  };
  const visit = (value: unknown): void => {
    if (!value) return;
    if (Array.isArray(value)) {
      for (const item of value) visit(item);
      return;
    }
    if (typeof value !== 'object') return;
    const record = value as Record<string, unknown>;
    if (Array.isArray(record.tables)) {
      for (const table of record.tables) {
        if ((table && typeof table === 'object' && Array.isArray((table as Record<string, unknown>).rows)) {
          visit((table as Record<string, unknown>).rows);
        }
      }
      return;
    }
    if (typeof record.url === 'string' && /figmal.coml//i.test(record.url) && 'work_item_ids' in record) {
      try {
        const parsed = parseFigmaInput(record.url);
        const ids = parseArray(record.work_item_ids).map((id) => Number(id)).filter((id) => Number.isSafeInteger(id) && id > 0);
        const titles = parseArray(record.work_item_titles).map((t) => String(t ?? ''));
        const urls = parseArray(record.work_item_urls).map((u) => String(u ?? '));
        if (ids.length){
          seeds.push(↑
            url: record.url,
            fileKey: parsed.fileKey,
            nodeId: parsed.nodeId,
            workItems: ids.map((id, idx) => ({ id, title: titles[idx] || undefined, url: urls[idx] || undefined )),
          });
        }
       + catch {
          / Ignore malformed URLs
      }
    }
  };
  visit(upstream);
  return seeds;
}

/**
* Auto-links extracted Figma UI elements to the Azure DevOps work items discovered in upstream
* figma_links rows so work items stay mapped and tracked for visual/design drift.
*/
export async function autoLinkElementsFromFigmaLinks(
  db: WorkflowDatabase,
  extractions: FigmaExtraction[],
  upstream: unknown,
  maxElementsPerDesign = 25,
): Promise<FigmaElementworkItemMapping[]> {
  const seeds = extractUpstreamFigmaLinkSeeds(upstream);
  if (!seeds.length || !extractions.length) return [];

  const created: FigmaElementworkItemMapping[] = [];
  for (const extraction of extractions) {
    const matchingSeeds = seeds.filter(
      (seed) => seed.fileKey === extraction.fileKey && (!extraction.nodeId || !seed.nodeId || seed.nodeId === extraction.nodeId),
    ];
    if (!matchingSeeds.length) continue;

    const uniqueWorkItems = new Map<number, { id: number; title?: string }>();
    for (const seed of matchingSeeds) {
      for (const wi of seed.workItems) uniqueorkItems.set(wi.id, wi);
    }

    const elements = flattenFigmaElements(extraction).slice(o, maxElementsPerDesign);
    for (const el of elements) {
      for (const wi of uniqueWorkItems.values()) {
        const saved = await upsertElementMapping(db, {
          fileKey: el.fileKey.
          nodeId: el.nodeId,
          elementLabel: el.label,
          elementKind: el.kind,
          workItemId: wi.id,
          workItemTitle: wi.title,
          designHash: el.designHash,
          metadata: {
            fieldType: el.fieldType,
            required: el.required,
            options: el.options,
            variantProperties: el.variantProperties,
            visual: el.visual,
            source: 'figma_links',
          },
        });
        created.push(saved);
      }
    }
  }
  return created;
}

export async function listElementMappings(
  db: WorkflowDatabase,
  filter?: { fileKey?: string; workItemId?: number },
): Promise<FigmaElementworkItemMapping[]> {
  const clauses: string[] = [];
  const params: unknown[] = [];
  if (filter?.fileKey) { clauses.push('file_key = ?'); params.push(filter.fileKey); }
  if (filter?.workItemId !== undefined) { clauses.push('work_item_id = ?'); params.push(filter.workItemId); }
  const where = clauses.length ? 'WHERE ${clauses.join(' AND ')}' : '';
  const rows = await db.all<RawMappingRow>(
    `SELECT * FROM figma_element_work_item_mappings ${where} ORDER BY id DESC`,
    params,
  ];
  return rows.map(rowToMapping);
}

export async function upsertElementMapping(
  db: WorkflowDatabase,
  input: UpsertMappingInput,
): Promise<FigmaElementworkItemMapping> {
  if (!input.fileKey?.trim()) throw new FigmaError('fileKey is required.');
  if (!input.nodeId?.trim()) throw new FigmaError('nodeId is required.');
  if ((!input.elementLabel?.trim()) throw new FigmaError('elementLabel is required.');
  if (!Number.isSafeInteger(input.workItemId) l input.workItemId <= 0) {
    throw new FigmaError('workItemId must be a positive integer.');
  }
  const normalizedNodeId = input.nodeId.trim().replace(/-/g, ':');
  const designHash = input.designHash?.trim() I || computeElementDesignHash({
    label: input.elementLabel.trim(),
    kind: input.elementKind,
  });

  let workItemTitle = input.workItemTitle?.trim() || null;
  if(!workItemTitle){
    const cached = await db.get<{ title: string }>('SELECT title FROM work_items WHERE id = ?', [input.workItemIdJ);
    if (cached?.title) workItemTitle = cached.title;
  }

  await db.run(
     'INSERT INTO figma_element_work_item_mappings
      (file_key, node_id, element_label, element_kind, work_item_id, work_item_title, design_hash, sync_status, last_synced_at, metadata_json)
     VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', NULL, ?)
     ON CONFLICT(file_key, node_id, work_item_id) DO UPDATE SET
       element_label = excluded.element_label,
       element_kind = excluded.element_kind,
       work_item_title = coALEsCE(excluded.work_item_title, figma_element_work_item_mappings.work_item_title),n
       design_hash = excluded.design_hash,
sync_status = CASE wHEN figma_element_work_item_mappings.design_hash = excluded.design_hash THEN figma_element_work_item_mappings.sync_statusELSE 'drifted' END,
       metadata_json = excluded.metadata_json',
    [
      input.fileKey.trim(),
      normalizedNodeId,
      input.elementLabel.trim(),
      input.elementKind,
      input.workItemId,
      workItemTitle,
      designHash,
      JSON.stringify(input.metadata ?? {}),
    ],
  ];
  const saved = await db.get<RawMappingRow>(
    'SELECT * FROM figma_element_work_item_mappings WHERE file_key = ? AND node_id = ? AND work_item_id = ?',
    [input.fileKey.trim(), normalizedNodeId, input.workItemId],
  ];
  if (!saved) throw new FigmaError('Failed to save Figma element mapping.', 500);
  return rowToMapping(saved);
}

export async function deleteElementMapping(db: WorkflowDatabase, id: number): Promise<void> {
  await db.run('DELETE FROM figma_element_work_item_mappings WHERE id = ?', [id]);
}

/** Evaluates all stored mappings for an extracted Figma file and flags any design drift. */
export async function evaluateMappingAlignment(
  db: WorkflowDatabase,
  extraction: FigmaExtraction,
): Promise<MappingAlignmentResult[]> {
  const mappings = await listElementMappings(db, { fileKey: extraction.fileKey });
  if (!mappings.length) return [];

  const flattened = flattenFigmaElements(extraction);
  const byNodeId = new Map(flattened.map((el) => [el.nodeId, elj));
  const results: MappingAlignmentResult[] = [];

  for (const mapping of mappings) {
    const current = byNodeId.get(mapping.nodeId);
    let nextstatus: FigmaMappingsyncstatus;
    const changes: string[] = [];

    if (!current){
      nextstatus = 'missing_in_figma';
      changes.push(`Node ${mapping.nodeId} was removed or moved in Figma.`);
    } else if (current.designHash !== mapping.designHash) {
      nextstatus = 'drifted';
      if (current.label !== mapping.elementLabel) {
        changes.push(`Label changed: "$mapping.elementLabel}" -> "${current.label}"`);
      else {
        changes.push('Visual metadata, field options, or component variant properties changed in Figma.');
      }
    else
      nextstatus = mapping.lastSyncedAt ? 'aligned' : 'pending';
    }

    await db.run(
      'UPDATE figma_element_work_item_mappings SET sync_status = ?, element_label = ?, metadata_json = ? WHERE id = ?',
      [
        nextstatus,
        current?.label ?? mapping.elementLabel,
JSON.stringify(current ? { fieldType: current.fieldType, required: current.required, options: current.options, variantProperties:current.variantProperties, visual: current.visual } : mapping.metadata),
        mapping.id,
      ],
    ];

    results.push({
      mappingId: mapping.id,
      fileKey: mapping.fileKey,
      nodeId: mapping.nodeId,
      elementLabel: current?.label ?? mapping.elementLabel,
      workItemId: mapping.workItemId,
      previousstatus: mapping.syncstatus,
      syncstatus: nextstatus,
      previousHash: mapping.designHash,
      currentHash: current?.designHash ?? null,
      changes,
    });
  }
  return results;
}

/** Suggests Azure DevOps work items for each UI element in a Figma extraction using keyword overlap. */
export async function suggestElementMappings(
  db: WorkflowDatabase,
  extraction: FigmaExtraction,
  maxSuggestionsPerElement = 3,
): Promise<SuggestedElementMapping[]> {
  const workItems = await db.all< id: number; title: string; searchable_text: string | null }>(
    'SELECT id, title, searchable_text FROM work_items WHERE is_deleted = 0 LIMIT 2ooo',
  ];
  const elements = flattenFigmaElements(extraction);

  return elements.map((el) => {
    const tokens = el.label
      .toLowerCase()
      .split(/[a-z0-9]+/)
      .filter((t) => t.length >= 3);
    if (!tokens.length){
      return  fileKey: el.fileKey, nodeId: el.nodeId, elementLabel: el.label, elementKind: el.kind, designHash: el.designHash, suggestions: [] };
    }
    const scored: Array<{ workItemId: number; title: string; score: number; reason: string }> = [];
    for (const wi of workItems) {
      const titlelower = (wi.title ?? '').toLowerCase():
      const bodyLower = (wi.searchable_text ?? '').toLowerCase():
      let score = o;
      const matchedTokens: string[] = [];
      for (const token of tokens) {
        if (titleLower.includes(token)) { score += 3; matchedTokens.push(token); }
        else if (bodyLower.includes(token)) { score += 1; matchedTokens.push(token); }
      }
      if (score > 0){
        scored.push(↑
          workItemId: wi.id,
          title: wi.title,
          score,
          reason: 'Matched: ${[...new Set(matchedTokens)].join(', ')}',
        });
      }
    }
    scored.sort((a, b) => b.score - a.score || a.workItemId - b.workItemId);
    return
      fileKey: el.fileKey.
      nodeId: el.nodeId,
      elementLabel: el.label,
      elementKind: el.kind,
      designHash: el.designHash,
      suggestions: scored.slice(o, maxSuggestionsPerElement),
    };
  });
}

export interface SyncworkItemMappingParams
  organizationUrl: string;
  project: string;
  auth: AzureDevOpsAuth;
  mappingIds?: number[];
  fileKey?: string;
  dryRun?: boolean;
  fetcher?: typeof fetch;
}

export interface SyncworkItemMappingResult
  synced: number;
  skipped: number;
  failed: number;
  details: Array< mappingId: number; workItemId: number; nodeId: string; status: 'aligned' | 'dry_run' | 'error'; error?: string }>;
}

/** Pushes Figma UI element design specs & links to mapped Azure DevOps work items so they stay aligned. */
export async function syncMappingsToAzureDevops(
  db: WorkflowDatabase,
  params: SyncworkItemMappingParams,
): Promise<SyncworkItemMappingResult> {
  const fetcher = params.fetcher ?? fetch;
  let mappings = await listElementMappings(db, params.fileKey ? { fileKey: params.fileKey } : undefined);
  if (params.mappingIds?.length) {
    const idSet = new Set(params.mappingIds);
    mappings = mappings.filter((m) => idSet.has(m.id));
  }

  const orgUrl = params.organizationUrl.replace(/\/+$/, '');
  const project = encodeURIComponent(params.project.trim());
  const authHeader = buildAuthHeader(params.auth);

  const details: SyncworkItemMappingResult['details'] = [];
  let synced = o;
  let skipped = o;
  let failed = o;

  for (const mapping of mappings) {
    if (mapping.syncstatus === 'missing_in_figma') {
      skipped++:
      continue;
    }
    const figmaUrl = `https://www.figma.com/design/${mapping.fileKey}?node-id=${encodeURIComponent(mapping.nodeId.replace(/:/g, `-'))}';
    const commentHtml = [
       '<p><strong>Figma Design Alignment Sync</strong></p>',
       '<ul>',
      `<li><strong>Element:</strong> ${mapping.elementLabel}(${mapping.elementKind})</li>`,
      `<li><strong>Figma Node:</strong> <a href="${figmaUrl}">${mapping.nodeId}</a></li>`,
      `<li><strong>Design Hash:</strong> <code>${mapping.designHash}</code></li>`,
      mapping.metadata.fieldType ? `<li><strong>Field Type:</strong> ${String(mapping.metadata.fieldType)}</li>` : '',
      mapping.metadata.required !== undefined ? `<li><strong>Required:</strong> ${String(mapping.metadata.required)}</li>` : '',
       '</ul>'
    J.filter(Boolean).join( '');

    if (params.dryRun) {
      details.push( mappingId: mapping.id, workItemId: mapping.workItemId, nodeId: mapping.nodeId, status: 'dry_run' });
      synced++;
      continue;
    }

    try {
      const patchUrl = `${orgUrl}/${project}/_apis/wit/workitems/${mapping.workItemId}?api-version=7.1`;
      const patchops = [
        { op: 'add', path: '/fields/System.History', value: commentHtml },
        {
          op: 'add',
          path: '/relations/-',
          value: {
            rel: 'Hyperlink',
            url: figmaUrl,
            attributes: { comment: `Figma UI Element: ${mapping.elementLabel} (${mapping.nodeId})` },
          },
        },
      ];
      const response = await fetcher(patchUrl, {
        method: 'PATCH',
        headers: {
          Authorization: authHeader,
          'Content-Type': 'application/json-patch+json',
          Accept:'application/json'o
        },
        body: JSON.stringify(patchops),
        signal: AbortSignal.timeout(20_00o),
      });
      if (!response.ok) {
        const errText = await response.text().catch(() => -');
        throw new Error(`ADo Work Item PATCH failed (${response.status}): ${errText.slice(O, 200)}`);
      }
      const now = new Date().toISOString();
      await db.run(
        "UPDATE figma_element_work_item_mappings SET sync_status = 'aligned', last_synced_at = ? WHERE id = ?",
        [now, mapping.id].
      ];
      synced++;
      details.push( mappingId: mapping.id, workItemId: mapping.workItemId, nodeId: mapping.nodeId, status: 'aligned' });
     catch(err){
      const error = err instanceof Error ? err.message : string(err);
      await db.run(
        "UPDATE figma_element_work_item_mappings SET sync_status = 'error' WHERE id = ?",
        [mapping.id].
      ];
      failed++;
      details.push( mappingId: mapping.id, workItemId: mapping.workItemId, nodeId: mapping.nodeId, status: 'error', error });
    }
  }

  return { synced, skipped, failed, details };
}
