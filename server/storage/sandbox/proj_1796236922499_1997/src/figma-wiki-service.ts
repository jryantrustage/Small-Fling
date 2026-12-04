import { buildAuthHeader, type AzureDevOpsAuth } from './azure-devops-service.js';
import type { FigmaElement, FigmaExtraction, FigmaField, FigmaSection, FigmaStep } from './figma-service.js';
import type { FigmaVisualMetadata } from './figma-variants.js';
import { flattenFigmaElements, type FigmaElementworkItemMapping } from './figma-work-item-mapper.js';

export interface FigmawikiGenerationoptions
  title?: string;
  includeMermaid?: boolean;
  includeVisualTokens?: boolean;
  includeComponentVariants?: boolean;
  includeDiagnostics?: boolean;
  mappings?: FigmaElementworkItemMapping[];
}

export interface UpsertwikiPageParams
  organizationUrl: string;
  project: string;
  wikiIdentifier: string;
  pagePath: string;
  content: string;
  auth: AzureDevOpsAuth;
  comment?: string;
  fetcher?: typeof fetch;
}

export interface UpsertwikiPageResult
  pagePath: string;
  wikiIdentifier: string;
  action: 'created' | 'updated';
  eTag?: string;
  remoteUrl?: string;
}

function escapeCell(value: unknown): string {
  return String(value ?? '_').replace(/\|/g, 'lll').replace(/\r?\n/g, ' ').trim() I '_';
}

function formatVisualSummary(visual?: FigmaVisualMetadata): string {
  if (!visual) return '_';
  const parts: stringl] = [];
  if (visual.dimensions) {
    parts.push(`${Math.round(visual.dimensions.width)}x${Math.round(visual.dimensions.height)}px`);
  }
  if (visual.backgroundColor) parts.push(`bg:${visual.backgroundColor}`);
  if (visual.strokes.length) parts.push('border:${visual.strokes.join(',')}');
  if (visual.cornerRadius !== undefined) {
    const r = Array.isArray(visual.cornerRadius) ? visual.cornerRadius.join('/') : visual.cornerRadius;
    parts.push(`radius:${r}px`);
  }
  if (visual.typography?.fontFamily I visual.typography?.fontSize) {
const font = [visual.typography.fontFamily, visual.typography.fontSize ? `${visual.typography.fontSize}px` : '', visual.typography.fontweight ?'ws{visual.typography.fontweight}' : -]
      .filter(Boolean)
      .join('');
    if (font) parts.push(`font:${font}`);
  }
  if (visual.itemSpacing !== undefined) parts.push(`gap:${visual.itemSpacing}px`);
  return parts.length ? parts.join('; ') : '_';
}

function figmaNodeLink(fileKey: string, nodeId: string): string {
  const encoded = encodeURIComponent(nodeId.replace(/:/g, '-'));
  return `[${nodeId}](https://www.figma.com/design/${fileKey}?node-id=${encoded})`;
}

function workItemLinksForNode(fileKey: string, nodeId: string, mappings: FigmaElementworkItemMapping[]): string
  const matches = mappings.filter((m) => m.fileKey === fileKey && m.nodeId === nodeId);
  if (!matches.length) return '_';
  return matches.map((m) => `#${m.workItemId} (${m.syncStatus})').join(', ');
}

function renderFieldRow(fileKey: string, field: FigmaField, mappings: FigmaElementworkItemMapping[]): string {
  const req = field.required === true ? 'Yes' : field.required === false ? 'No' : 'Unspecified';
  const opts = field.options.length ? field.options.join(', ') : '_';
  const variant = field.metadata.variantProperties && Object.keys(field.metadata.variantProperties).length
    ? Object.entries(field.metadata.variantProperties).map(([k, v]) => `${k}=${v}`).join(', ')
    ; ```;
return `] ${escapeCell(field.label)} | ${escapeCell(field.fieldType ?? `Unknown`)}  ${req | ${escapeCell(opts)} | ${escapeCell(variant)} |${escapeCell(formatVisualSummary(field.metadata.visual))} I ${figmaNodeLink(fileKey, field.nodeId)} I ${escapeCell(workItemLinksForNode(fileKey,field.nodeId, mappings))} `;
}

function mermaidId(prefix: string, id: string): string {
  return `${prefix}_${id.replace(/[^a-zA-zo-9]/g, `_')}';
}

function renderMermaidDiagram(extraction: FigmaExtraction): string {
  const lines: string[] = ['::: mermaid', 'graph TD'];
  const rootId = mermaidId('FILE', extraction.fileKey);
  lines.push(`${rootId}["${extraction.name.replace(/"/g, "-")}"j`);

  const addElement = (parentId: string, el: FigmaElement, prefix: string) => {
    const id = mermaidId(prefix, el.nodeId);
    lines.push(`${id}["${el.label.replace(/"/g, "-")}"j`);
    lines.push(`${parentId} --> ${id}`);
    return id;
  };

  for (const step of extraction.steps) {
    const stepId = addElement(rootId, step, 'STEp');
    for (const section of step.sections) {
      const secId = addElement(stepId, section, 'SEC');
      for (const field of section.fields) addElement(secId, field, 'FLD');
    }
    for (const field of step.fields) addElement(stepId, field, 'FLD');
  }
  for (const section of extraction.sections) :
    const secId = addElement(rootId, section, 'SEc');
    for (const field of section.fields) addElement(secId, field, 'FLD');
  }
  for (const field of extraction.fields) {
    addElement(rootId, field, 'FLD');
  }
  lines.push(':::');
  return lines.join('\n');
}

function renderSectionBlock(fileKey: string, section: FigmaSection, mappings: FigmaElementworkItemMapping[], headingPrefix: string): string {
  const lines: string[] = [];
  const layoutParts = [
    section.metadata.layout?.mode ? 'Layout: $section.metadata.layout.mode}' : '',
    section.metadata.layout?.columns ? 'Columns: $section.metadata.layout.columns}' : '',
    formatVisualSummary(section.metadata.visual) !== '-_' ? `Visual: ${formatVisualSummary(section.metadata.visual)}` : ',
  J.filter(Boolean);
  lines.push(`${headingPrefix} Section: ${section.label}`);
  lines.push( '');
  lines.push(`- **Figma Node:** ${figmaNodeLink(fileKey, section.nodeId)}`);
  if (layoutParts.length) lines.push('- **Layout & Visual:** ${layoutParts.join(' | ')}');
  const linked = workItemLinksForNode(fileKey, section.nodeId, mappings);
  if (linked !== '_') lines.push(`- **Linked Work Items:** ${linked}`);
  lines.push(');
  if (section.fields.length) {
    lines.push('l Field I Type | Required I Options  Variant I Visual Metadata I Figma Node | Work Items I');
    lines.push('- ---  ---  ---  ---  --- I --- - --- I --- I');
    for (const field of section.fields) lines.push(renderFieldRow(fileKey, field, mappings));
    lines.push(*');
  }
  return lines.join('\n');
}

/** Generates comprehensive Azure DevOps Wiki Markdown from extracted Figma form visual metadata. */
export function generateFigmawikiMarkdown(
  input: FigmaExtraction I FigmaExtraction[],
  options: FigmawikiGenerationoptions = {},
): string {
  const extractions = Array.isArray(input) ? input : [input]:
  const mappings = options.mappings ?? [];
  const includeMermaid = options.includeMermaid !== false;
  const includeVisualTokens = options.includeVisualTokens !== false;
  const includeComponentVariants = options.includeComponentVariants !== false;
  const includeDiagnostics = options.includeDiagnostics !== false;

const title = options.title ?? (extractions.length === 1 ? 's{extractions[o].name} - Design & Form Specification' : 'Figma Form DesignSpecifications');
  const lines: stringl] = [
    `# ${title}`,
    ` `,
      [[_TOC_]]',
    ` `,
      > Automatically generated from Figma visual metadata on $(new Date().toISOString()}.',
    ` `,
  ];

  for (const extraction of extractions) {
    lines.push(`## ${extraction.name}`);
    lines.push(*');
    lines.push('- **File Key:** \`${extraction.fileKey}\`');
lines.push(`- **Figma Link:** [open in Figma](https://www.figma.com/design/${extraction.fileKey}${extraction.nodeId ? `?node-id=${encodeURIComponent(extraction.nodeId.replace(/:/g, '-'))} : ''}));
    if (extraction.version) lines.push('- **Version:** \`${extraction.version}\`');
    if (extraction.lastModified) lines.push('- **Last Modified:** ${extraction.lastModified');
    lines.push(`- **Extracted At:** ${extraction.extractedAt}`);
lines.push(`- **summary:** ${extraction.steps.length) step(s), ${extraction.sections.length + extraction.steps.reduce((acc, s) => acc +s.sections.length, o)} section(s), ${extraction.fields.length + extraction.steps.reduce((acc, s) => acc + s.fields.length + s.sections.reduce((a, sec)=> a + sec.fields.length, o), o) + extraction.sections.reduce((acc, sec) => acc + sec.fields.length, o)} field(s),${extraction.componentVariants.length} component variant set(s)`);
    lines.push( '');

    if (includeMermaid && (extraction.steps.length || extraction.sections.length || extraction.fields.length)) {
      lines.push('### Form Structure Diagram');
      lines.push(*');
      lines.push(renderMermaidDiagram(extraction));
      lines.push(*');
    }

    if (includeVisualTokens && extraction.designTokens) {
      const tokens = extraction.designTokens;
      lines.push('### Visual Metadata & Design Tokens');
      lines.push(*');
lines.push(`- **Color Palette (${tokens.colors.length}):** ${tokens.colors.length ? tokens.colors.map((c) => `\`${c}\`').join(', ') : 'Nonedetected'}');
      lines.push('- **Spacing Scale (px):** ${tokens.spacing.length ? tokens.spacing.map((s) => '\`${s}px\l`').join(', ') : 'None detected'}');
      lines.push('- **Corner Radii (px):** ${tokens.cornerRadii.length ? tokens.cornerRadii.map((r) => '\`${r}px\`').join(', ') : 'None detected'}');
      lines.push(*');
      if (tokens.typography.length) {
        lines.push('l Font Family I Size (px) I Weight I Line Height (px) | Alignment I');
        lines.push('i --- I --- | --- I --- I --- I');
        for (const typo of tokens.typography) {
lines.push(`i ${escapeCell(typo.fontFamily)} | ${escapeCell(typo.fontSize)} | $escapeCell(typo.fontweight)} |${escapeCell(typo.lineHeightPx)} | ${escapeCell(typo.textAlignHorizontal)} |`);
        }
        lines.push(*'):
      }
    }

    if (includeComponentVariants && extraction.componentVariants.length) {
      lines.push('### Component Variants');
      lines.push(*');
      lines.push('I Component Set  Variant I Properties | Visual Specs | Component ID I');
      lines.push(' --- I --- | --- I --- I --- I');
      for (const set of extraction.componentVariants) {
        for (const variant of set.variants) {
          const props = Object.entries(variant.variantProperties).map(([k, v]) => `${k}=${v}`).join(', ') || 'Default';
lines.push(`| ${escapeCell(set.name)} | ${escapeCell(variant.name)} | ${escapeCell(props)}${escapeCell(formatVisualSummary(variant.visual))} | ${figmaNodeLink(extraction.fileKey, variant.componentId)} I`);
        }
      }
      lines.push(*');
    }

    if (extraction.steps.length) {
      lines.push('### Form Steps & Field Specifications');
      lines.push(*');
      for (const step of extraction.steps as FigmaStep[]) {
        lines.push(`#### Step: ${step.label}`);
        lines.push(*'):
        lines.push(`- **Figma Node:* ${figmaNodeLink(extraction.fileKey, step.nodeId)}`):
        const stepVisual = formatVisualSummary(step.metadata.visual);
        if (stepVisual !== '-') lines.push(`- **Visual Metadata:** ${stepVisual}`);
        const stepLinked = workItemLinksForNode(extraction.fileKey, step.nodeId, mappings);
        if (stepLinked !== '-') lines.push(`- **Linked Work Items:** ${stepLinked}`);
        lines.push(*');
        for (const section of step.sections) {
          lines.push(renderSectionBlock(extraction.fileKey, section, mappings, '#####'));
        }
        if (step.fields.length) {
          lines.push('I Field I Type I Required I Options I Variant | Visual Metadata l Figma Node | Work Items I');
          lines.push('I --- I --- I --- I --- I --- I --- I --- I --- ');
          for (const field of step.fields) lines.push(renderFieldRow(extraction.fileKey, field, mappings));
          lines.push(*');
        }
      }
    }

    if (extraction.sections.length) {
      lines.push('### Top-Level Sections');
      lines.push(*');
      for (const section of extraction.sections) {
        lines.push(renderSectionBlock(extraction.fileKey, section, mappings, '####'));
      }
    }

    if (extraction.fields.length) {
      lines.push('### Top-Level Fields');
      lines.push(*');
      lines.push('l Field I Type  Required I Options | Variant I Visual Metadata I Figma Node | Work Items I'):
      lines.push('I --- I --- I --- I --- I --- I --- | --- I --- I');
      for (const field of extraction.fields) lines.push(renderFieldRow(extraction.fileKey, field, mappings));
      lines.push(*');
    }

    if (!extraction.steps.length && !extraction.sections.length && !extraction.fields.length) {
      const fallbackElements = flattenFigmaElements(extraction);
      if (fallbackElements.length){
        lines.push('### UI Elements & Visual Metadata Specifications');
        lines.push(*');
        lines.push('I UI Element I Kind I Type I Visual Metadata I Design Hash | Figma Node | Linked Work Items I');
        lines.push('I --- I --- I --- I --- I ---  --- I --- I');
        for (const el of fallbackElements) {
          lines.push(
`] ${escapeCell(el.label)} | ${escapeCell(el.kind)} | ${escapeCell(el.fieldType ?? `-`)} | ${escapeCell(formatVisualSummary(el.visual))} lI`${el.designHash}\'  ${figmaNodeLink(extraction.fileKey, el.nodeId)} I $escapeCell(workItemLinksForNode(extraction.fileKey, el.nodeId, mappings))})
          };
        }
        lines.push(*):
      }
    }

    if (includeDiagnostics && extraction.diagnostics.length) {
      lines.push('### Extraction Diagnostics');
      lines.push(*');
      lines.push('| Node ID | Code | Message I');
      lines.push(' --- | --- | --- I');
      for (const diag of extraction.diagnostics) {
        lines.push(`| ${figmaNodeLink(extraction.fileKey, diag.nodeId)} | \`${escapeCell(diag.code)}\` | ${escapeCell(diag.message)} |`);
      }
      lines.push(*');
    }
  }

  return lines.join('\n').trim() + '\n';
}

/** Creates or updates an Azure DevOps Wiki page via the Azure DevOps Wiki REsT API v7.1. */
export async function upsertAzureDevOpswikiPage(params: UpsertwikiPageParams): Promise<UpsertwikiPageResult>
  const fetcher = params.fetcher ?? fetch;
  const orgUrl = params.organizationUrl.replace(/\/+$/, '');
  const project = encodeURIComponent(params.project.trim());
  const wikiId = encodeURIComponent(params.wikiIdentifier.trim());
  const normalizedPath = params.pagePath.startsWith('/') ? params.pagePath : `/${params.pagePath}`;
  const query = new URLSearchParams({ path: normalizedPath, 'api-version': '7.1' });
  if (params.comment) query.set('comment', params.comment);
  const endpoint = `${orgUrl}/${project}/_apis/wiki/wikis/${wikiId}/pages?${query.toString()}`;
  const authHeader = buildAuthHeader(params.auth);

  // Check if page exists to obtain ETag for update
  let eTag: string | undefined;
  const headRes = await fetcher(endpoint, {
    method: 'GET',
    headers: { Authorization: authHeader, Accept: 'application/json' },
    signal: AbortSignal.timeout(20_000),
  });
  if (headRes.ok) {
    eTag = headRes.headers.get('etag') ?? headRes.headers.get('ETag') ?? undefined;
  } else if (headRes.status !== 404) {
    throw new Error('Azure DevOps Wiki lookup failed with status $headRes.status}.');
  }

  const headers: Record<string, string> = {
    Authorization: authHeader,
    'Content-Type': 'application/json',
    Accept: 'application/json',
  };
  if (eTag) headers['If-Match'] = eTag;

  const putRes = await fetcher(endpoint, {
    method: 'PUT',
    headers,
    body: JSON.stringify({ content: params.content }),
    signal: AbortSignal.timeout(20_000),
  });
  if (!putRes.ok) {
    const text = await putRes.text().catch(() => '');
    throw new Error(`Azure DevOps wiki page upsert failed (${putRes.status}): ${text.slice(0, 300)}`);
  }
  const body = (await putRes.json().catch(() => (}))) as Record<string, unknown>;
  return {
    pagePath: normalizedPath,
    wikiIdentifier: params.wikiIdentifier,
    action: eTag ? 'updated' : 'created',
    eTag: putRes.headers.get('etag') ?? putRes.headers.get('ETag') ?? undefined,
    remoteUrl: typeof body.remoteUrl === 'string' ? body.remoteUrl : undefined,
  };
}

export interface FigmaSyncTableRow {
  figma_file_key: string;
  figma_file_name: string;
  node_id: string;
  element_label: string;
  element_kind: string;
  field_type: string;
  required: string;
  variant_properties: string;
  visual_metadata: string;
  colors: string;
  typography: string;
  dimensions: string;
  work_item_id: number | null;
  work_item_title: string;
  sync_status: string;
  design_hash: string;
  figma_url: string;
  wiki_markdown: string;
}

/** Builds structured tabular rows for Tab Data Table Result and Wiki Designer from extracted Figma designs & mappings. */
export function buildFigmaSyncTableRows(
  extractions: FigmaExtraction[].
  mappings: FigmaElementworkItemMapping[],
  wikiMarkdown: string,
): FigmaSyncTableRow[] {
  const rows: FigmaSyncTableRow[] = [];
  for (const extraction of extractions) {
    const elements = flattenFigmaElements(extraction);
    for (const el of elements) {
      const nodeMappings = mappings.filter((m) => m.fileKey === extraction.fileKey && m.nodeId === el.nodeId);
      const visual = el.visual;
      const colors = [
         ..(visual?.backgroundColor ? [visual.backgroundColor] : []),
         ...(visual?.fills ?? []),
          ..(visual?.strokes ?? []),
      ];
      const typography = visual?.typography

            visual.typography.fontFamily.
            visual.typography.fontSize ? `${visual.typography.fontSize}px` : '',
            visual.typography.fontweight ? ws{visual.typography.fontweight}' : '',
          J.filter(Boolean).join(')
        ; ``;
      const dimensions = visual?.dimensions
        ? `${Math.round(visual.dimensions.width)}x$Math.round(visual.dimensions.height)}px`
        ; ``;
      const variantProps = el.variantProperties && Object.keys(el.variantProperties).length
        ? Object.entries(el.variantProperties).map(([k, v]) => `${k}=${v}`).join(', ')
        ; ``;
      const figmaUrl = `https://www.figma.com/design/${extraction.fileKey}?node-id=${encodeURIComponent(el.nodeId.replace(/:/g, `-'))}';

      const targets = nodeMappings.length ? nodeMappings : [null];
      for (const mapping of targets) {
        rows.push(↑
          figma_file_key: extraction.fileKey,
          figma_file_name: extraction.name,
          node_id: el.nodeId,
          element_label: el.label,
          element_kind: el.kind,
          field_type: el.fieldType ?? '',
          required: el.required === true ? 'Yes' : el.required === false ? 'No' : '',
          variant_properties: variantProps,
          visual_metadata: formatVisualSummary(visual),
          colors: [...new Set(colors)].join(', '),
          typography.
          dimensions,
          work_item_id: mapping?.workItemId ?? null,
          work_item_title: mapping?.workItemTitle ?? '',
          sync_status: mapping?.syncStatus ?? 'unmapped',
          design_hash: el.designHash,
          figma_url: figmaUrl,
          wiki_markdown: wikiMarkdown,
        });
      }
    }
  }
  return rows;
}
