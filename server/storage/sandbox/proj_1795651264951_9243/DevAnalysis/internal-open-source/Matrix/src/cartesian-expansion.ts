import { availableColumns } from './workbook-selection.js';
import type { QueryTable } from './sqlite-query.js';
import type { WorkbookDocument, WorkbookSheet } from './types.js';

export type AllStateExpansionMode = 'nationwide' | 'us-jurisdictions' | 'product-jurisdictions';

export interface CartesianExpansionConfig extends Record<string, unknown> {
  sheetName?: string;
  productColumn?: string;
  channelColumn?: string;
  stateColumn?: string;
  ageColumn?: string;
  scenarioColumn?: string;
  allStateMode?: AllStateExpansionMode;
  nationwideLabel?: string;
  customJurisdictions?: string;
  storyIdPrefix?: string;
  expandMultiValueProduct?: boolean;
  expandMultiValueChannel?: boolean;
  expandMultiValueAge?: boolean;
}

export interface CartesianUserStory extends Record<string, unknown> {
  story_id: string;
  title: string;
  product: string;
  channel: string;
  state: string;
  age_range: string;
  scenario: string;
  scenario_reference: string;
  source_sheet: string;
  source_row: number;
  raw_state: string;
  story_markdown: string;
}

export interface CartesianExpansionMetrics {
  sourceWorksheet: string;
  inputRowCount: number;
  expandedStoryCount: number;
  duplicatesRemoved: number;
  uniqueProducts: number;
  uniqueChannels: number;
  uniqueStates: number;
  uniqueAgeRanges: number;
  allStateMode: AllStateExpansionMode;
}

export interface CartesianExpansionResult {
  tables: [QueryTable];
  stories: CartesianUserStory[];
  markdown: string;
  metrics: CartesianExpansionMetrics;
}

export const US_JURISDICTIONS: readonly string[] = [
  'AK', 'AL', 'AR', 'AZ', 'CA', 'CO', 'CT', 'DC', 'DE', 'FL',
  'GA', 'HI', 'IA', 'ID', 'IL', 'IN', 'KS', 'KY', 'LA', 'MA',
  'MD', 'ME', 'MI', 'MN', 'MO', 'MS', 'MT', 'NC', 'ND', 'NE',
  'NH', 'NJ', 'NM', 'NV', 'NY', 'OH', 'OK', 'OR', 'PA', 'RI',
  'SC', 'SD', 'TN', 'TX', 'UT', 'VA', 'VT', 'WA', 'WI', 'WV',
  'WY',
];

export const DEFAULT_NATIONWIDE_LABEL = 'All (Nationwide - Default)';

interface RawScenarioRecord {
  sourceSheet: string;
  sourceRow: number;
  product: string;
  channel: string;
  state: string;
  age: string;
  scenario: string;
}

const VALID_ALL_STATE_MODES: readonly AllStateExpansionMode[] = [
  'nationwide',
  'us-jurisdictions',
  'product-jurisdictions',
];

export function validateCartesianExpansionConfig(config: Record<string, unknown>): void {
  const stringFields = [
    'sheetName',
    'productColumn',
    'channelColumn',
    'stateColumn',
    'ageColumn',
    'scenarioColumn',
    'nationwideLabel',
    'customJurisdictions',
    'storyIdPrefix',
  ];
  for (const key of stringFields) {
    if (config[key] !== undefined && typeof config[key] !== 'string') {
      throw new Error(`Cartesian Expansion setting "${key}" must be a string.`);
    }
  }
  if (
    config.allStateMode !== undefined &&
    !VALID_ALL_STATE_MODES.includes(config.allStateMode as AllStateExpansionMode)
  ) {
    throw new Error(
      `Cartesian Expansion allStateMode must be one of: ${VALID_ALL_STATE_MODES.join(', ')}.`
    );
  }
  const booleanFields = [
    'expandMultiValueProduct',
    'expandMultiValueChannel',
    'expandMultiValueAge',
  ];
  for (const key of booleanFields) {
    if (config[key] !== undefined && typeof config[key] !== 'boolean') {
      throw new Error(`Cartesian Expansion setting "${key}" must be a boolean.`);
    }
  }
}

/** Pure isomorphic 64-bit dual-FNV-1a hex digest so browser and Node produce identical scenario hashes. */
export function deterministicScenarioHash(input: string): string {
  let h1 = 0x811c9dc5;
  let h2 = 0x01000193;
  for (let i = 0; i < input.length; i += 1) {
    const code = input.charCodeAt(i);
    h1 ^= code;
    h1 = Math.imul(h1, 0x01000193) >>> 0;
    h2 ^= code ^ ((i & 0xff) + 17);
    h2 = Math.imul(h2, 0x85ebca6b) >>> 0;
  }
  return ((h1 >>> 0).toString(16).padStart(8, '0') + (h2 >>> 0).toString(16).padStart(4, '0'))
    .slice(0, 8)
    .toUpperCase();
}

export function normalizeScenarioDescription(raw: string): string {
  return raw
    .replace(/\r?\n+/g, ' ')
    .replace(/\s{2,}/g, ' ')
    .trim();
}

function escapeInlineEmphasis(text: string): string {
  return normalizeScenarioDescription(text).replace(/\*/g, '\\*');
}

export function formatCartesianUserStoryBlock(story: {
  story_id: string;
  product: string;
  channel: string;
  state: string;
  age_range: string;
  scenario: string;
  scenario_reference: string;
}): string {
  const cleanScenario = normalizeScenarioDescription(story.scenario);
  const italicSafeScenario = escapeInlineEmphasis(story.scenario);
  return [
    '---',
    `## ${story.story_id}: ${story.product} - ${story.channel} - ${story.state} (${story.age_range})`,
    '',
    `* **Product:** ${story.product}`,
    `* **Channel:** ${story.channel}`,
    `* **Applicable State(s):** ${story.state}`,
    `* **Target Age Range:** ${story.age_range}`,
    `* **Scenario ID / Reference:** ${story.scenario_reference}`,
    '',
    '### User Story',
    `As an insurance agent utilizing the **${story.channel}** channel for **${story.product}**,`,
    `I want the system to enforce that **${cleanScenario}**,`,
    `So that applications complying with state regulations for **${story.state}** and age demographic **${story.age_range}** are processed accurately.`,
    '',
    '### Acceptance Criteria',
    `* **Given** an applicant residing in **${story.state}** within the age bracket of **${story.age_range}**,`,
    `* **When** processing an application under the **${story.product}** via **${story.channel}**,`,
    `* **Then** the system must apply the rule: *${italicSafeScenario}*.`,
  ].join('\n');
}

export function buildCartesianWikiMarkdown(
  rowsOrStories: Array<Record<string, unknown>>,
  sourceName = 'Test Scenarios'
): string {
  const padWidth = Math.max(3, String(rowsOrStories.length).length);
  const blocks: string[] = [];
  const products = new Set<string>();
  const channels = new Set<string>();
  const states = new Set<string>();

  rowsOrStories.forEach((row, index) => {
    const fallbackId = `US-${String(index + 1).padStart(padWidth, '0')}`;
    const storyId = String(row.story_id ?? fallbackId).trim() || fallbackId;
    const product = String(row.product ?? row.Product ?? 'Unspecified Product').trim();
    const channel = String(row.channel ?? row.Channel ?? 'Unspecified Channel').trim();
    const state = String(row.state ?? row.State ?? DEFAULT_NATIONWIDE_LABEL).trim();
    const ageRange = String(row.age_range ?? row.Age ?? row.age ?? 'All Ages').trim();
    const scenario = normalizeScenarioDescription(
      String(row.scenario ?? row.Scenario ?? row.scenerio ?? row.Scenerio ?? '')
    );
    const canonicalKey = [product, channel, state, ageRange, scenario]
      .map(s => s.toLowerCase())
      .join('||');
    const scenarioReference =
      String(
        row.scenario_reference ??
        `SCN-${String(index + 1).padStart(padWidth, '0')}-${deterministicScenarioHash(canonicalKey)}`
      ).trim();

    products.add(product);
    channels.add(channel);
    states.add(state);

    const prebuilt =
      typeof row.story_markdown === 'string' && row.story_markdown.trim().startsWith('---\n## ')
        ? row.story_markdown.trim()
        : formatCartesianUserStoryBlock({
            story_id: storyId,
            product,
            channel,
            state,
            age_range: ageRange,
            scenario,
            scenario_reference: scenarioReference,
          });
    blocks.push(prebuilt);
  });

  const yamlSafe = (val: string) => `"${val.replace(/\\/g, '\\\\').replace(/"/g, '\\"')}"`;
  const headerLines = [
    '---',
    'title: "Cartesian Expanded User Stories"',
    `source_sheet: ${yamlSafe(sourceName)}`,
    `story_count: ${blocks.length}`,
    `unique_products: ${products.size}`,
    `unique_channels: ${channels.size}`,
    `unique_jurisdictions: ${states.size}`,
    'format: "azure-devops-wiki"',
    '---',
    '',
    '# Cartesian Expanded User Stories',
    '',
    '[[_TOC_]]',
    '',
    `> Generated **${blocks.length.toLocaleString()}** distinct, non-overlapping Azure DevOps user stor${blocks.length === 1 ? 'y' : 'ies'} across **${products.size}** product(s), **${channels.size}** channel(s), and **${states.size}** applicable jurisdiction(s).`,
    '',
    '',
  ];

  return `${headerLines.join('\n')}${blocks.join('\n\n')}\n`;
}

export function isCartesianStoryRow(row: Record<string, unknown>): boolean {
  return (
    typeof row.story_id === 'string' &&
    typeof row.scenario_reference === 'string' &&
    ('age_range' in row || 'story_markdown' in row)
  );
}

export function isCartesianExpansionResult(value: unknown): value is CartesianExpansionResult {
  return Boolean(
    value &&
      typeof value === 'object' &&
      !Array.isArray(value) &&
      Array.isArray((value as CartesianExpansionResult).stories) &&
      Array.isArray((value as CartesianExpansionResult).tables) &&
      typeof (value as CartesianExpansionResult).markdown === 'string' &&
      (value as CartesianExpansionResult).metrics &&
      typeof (value as CartesianExpansionResult).metrics === 'object'
  );
}

function isWorkbookDoc(value: unknown): value is WorkbookDocument {
  return Boolean(
    value &&
      typeof value === 'object' &&
      !Array.isArray(value) &&
      Array.isArray((value as WorkbookDocument).worksheets)
  );
}

function findHeaderColumnNumber(
  columns: Array<{ column: number; label: string }>,
  preferredLabel: string,
  aliases: string[]
): number | undefined {
  const candidates = [preferredLabel, ...aliases]
    .map(c => c.trim().toLowerCase())
    .filter(Boolean);
  for (const candidate of candidates) {
    const exact = columns.find(col => col.label.trim().toLowerCase() === candidate);
    if (exact) return exact.column;
  }
  for (const candidate of candidates) {
    const partial = columns.find(col => col.label.trim().toLowerCase().includes(candidate));
    if (partial) return partial.column;
  }
  return undefined;
}

function selectTargetWorksheet(workbook: WorkbookDocument, targetSheetName: string): WorkbookSheet | undefined {
  if (workbook.worksheets.length === 0) return undefined;
  const normalizedTarget = targetSheetName.trim().toLowerCase();
  if (normalizedTarget) {
    const exact = workbook.worksheets.find(s => s.name.trim().toLowerCase() === normalizedTarget);
    if (exact) return exact;
    const partial = workbook.worksheets.find(s => s.name.trim().toLowerCase().includes(normalizedTarget));
    if (partial) return partial;
  }
  const byHeaders = workbook.worksheets.find(sheet => {
    const cols = availableColumns(sheet).map(c => c.label.trim().toLowerCase());
    return (
      cols.some(c => c.includes('product')) &&
      cols.some(c => c.includes('state')) &&
      cols.some(c => c.includes('scenario') || c.includes('scenerio'))
    );
  });
  return byHeaders ?? workbook.worksheets[0];
}

function findObjectValue(
  row: Record<string, unknown>,
  preferredKey: string,
  aliases: string[]
): string {
  const keys = Object.keys(row);
  const candidates = [preferredKey, ...aliases]
    .map(c => c.trim().toLowerCase())
    .filter(Boolean);
  for (const candidate of candidates) {
    const found = keys.find(k => k.trim().toLowerCase() === candidate);
    if (found && row[found] != null) return String(row[found]).trim();
  }
  for (const candidate of candidates) {
    const found = keys.find(k => k.trim().toLowerCase().includes(candidate));
    if (found && row[found] != null) return String(row[found]).trim();
  }
  return '';
}

function extractRawScenarioRecords(
  inputs: unknown[],
  config: CartesianExpansionConfig
): { sourceWorksheet: string; records: RawScenarioRecord[] } {
  const targetSheetName = (config.sheetName ?? 'Test Scenarios').trim() || 'Test Scenarios';
  const productHeader = (config.productColumn ?? 'Product').trim() || 'Product';
  const channelHeader = (config.channelColumn ?? 'Channel').trim() || 'Channel';
  const stateHeader = (config.stateColumn ?? 'State').trim() || 'State';
  const ageHeader = (config.ageColumn ?? 'Age').trim() || 'Age';
  const scenarioHeader = (config.scenarioColumn ?? 'Scenario').trim() || 'Scenario';

  const records: RawScenarioRecord[] = [];
  let detectedSheetName = targetSheetName;

  const visit = (input: unknown): void => {
    if (input == null) return;
    if (isWorkbookDoc(input)) {
      const sheet = selectTargetWorksheet(input, targetSheetName);
      if (!sheet) return;
      detectedSheetName = sheet.name;
      const cols = availableColumns(sheet);
      const headerRow = sheet.metadata?.headerRow ?? sheet.rows[0]?.row ?? 1;
      const productCol = findHeaderColumnNumber(cols, productHeader, ['product_code', 'product line']) ?? 1;
      const channelCol = findHeaderColumnNumber(cols, channelHeader, ['distribution channel', 'flow']) ?? 2;
      const stateCol = findHeaderColumnNumber(cols, stateHeader, ['states', 'jurisdiction']) ?? 3;
      const ageCol = findHeaderColumnNumber(cols, ageHeader, ['age range', 'age_range', 'ages']) ?? 4;
      const scenarioCol =
        findHeaderColumnNumber(cols, scenarioHeader, ['scenerio', 'scenario_text', 'business rule', 'rule']) ?? 5;

      for (const row of sheet.rows) {
        if (row.row === headerRow) continue;
        const cellText = (colNum: number): string => {
          const cell = row.cells.find(c => c.column === colNum);
          return cell?.value == null ? '' : String(cell.value).trim();
        };
        const product = cellText(productCol);
        const channel = cellText(channelCol);
        const state = cellText(stateCol);
        const age = cellText(ageCol);
        const scenario = cellText(scenarioCol);
        if (!product && !channel && !state && !age && !scenario) continue;
        records.push({
          sourceSheet: sheet.name,
          sourceRow: row.row,
          product,
          channel,
          state,
          age,
          scenario,
        });
      }
      return;
    }

    if (Array.isArray(input)) {
      if (
        input.length > 0 &&
        input.every(item => item && typeof item === 'object' && !Array.isArray(item) && !('worksheets' in item))
      ) {
        (input as Array<Record<string, unknown>>).forEach((row, idx) => {
          const product = findObjectValue(row, productHeader, ['product', 'product_code']);
          const channel = findObjectValue(row, channelHeader, ['channel', 'flow']);
          const state = findObjectValue(row, stateHeader, ['state', 'states', 'jurisdiction']);
          const age = findObjectValue(row, ageHeader, ['age', 'age_range', 'age range']);
          const scenario = findObjectValue(row, scenarioHeader, [
            'scenario',
            'scenerio',
            'scenario_text',
            'business_rule',
          ]);
          if (!product && !channel && !state && !age && !scenario) return;
          records.push({
            sourceSheet: String(row.source_sheet ?? row.worksheet_name ?? detectedSheetName),
            sourceRow: Number(row.source_row ?? row.row ?? idx + 1),
            product,
            channel,
            state,
            age,
            scenario,
          });
        });
      } else {
        input.forEach(visit);
      }
      return;
    }

    if (typeof input === 'object') {
      const obj = input as Record<string, unknown>;
      if (Array.isArray(obj.tables)) {
        const tables = obj.tables as QueryTable[];
        const preferred =
          tables.find(t => t.name.trim().toLowerCase() === targetSheetName.toLowerCase()) ??
          tables[0];
        if (preferred) {
          detectedSheetName = preferred.name;
          visit(preferred.rows);
        }
        return;
      }
      for (const child of Object.values(obj)) {
        if (isWorkbookDoc(child) || Array.isArray(child)) {
          visit(child);
        }
      }
    }
  };

  inputs.forEach(visit);
  return { sourceWorksheet: detectedSheetName, records };
}

function parseJurisdictionTokens(csv: string): string[] {
  return csv
    .split(',')
    .map(token => token.trim())
    .filter(Boolean);
}

function collectProductJurisdictions(records: RawScenarioRecord[]): Map<string, string[]> {
  const byProduct = new Map<string, Set<string>>();
  for (const record of records) {
    const raw = record.state.trim();
    if (!raw || /^all\b/i.test(raw)) continue;
    const key = (record.product || '*').toLowerCase();
    const set = byProduct.get(key) ?? new Set<string>();
    for (const token of parseJurisdictionTokens(raw)) {
      set.add(token);
    }
    byProduct.set(key, set);
  }
  return new Map(
    [...byProduct.entries()].map(([k, set]) => [
      k,
      [...set].sort((a, b) => a.localeCompare(b)),
    ])
  );
}

export function expandStateValues(
  rawState: string,
  mode: AllStateExpansionMode,
  applicableJurisdictions: readonly string[],
  nationwideLabel = DEFAULT_NATIONWIDE_LABEL
): string[] {
  const trimmed = rawState.trim();
  if (!trimmed) return ['Unspecified'];

  if (/^all$/i.test(trimmed)) {
    if (mode === 'nationwide') {
      return [nationwideLabel.trim() || DEFAULT_NATIONWIDE_LABEL];
    }
    return applicableJurisdictions.length > 0
      ? [...applicableJurisdictions]
      : [...US_JURISDICTIONS];
  }

  const exceptMatch = trimmed.match(/^all\s+(?:except|excluding|but)\s+(.+)$/i);
  if (exceptMatch) {
    const excluded = exceptMatch[1]
      .split(/\s*(?:,|\band\b|&)\s*/i)
      .map(token => token.trim())
      .filter(Boolean);
    const excludedUpper = new Set(excluded.map(e => e.toUpperCase()));
    if (mode === 'nationwide') {
      return [`All Except ${excluded.join(', ')} (Nationwide - Default)`];
    }
    const pool =
      applicableJurisdictions.length > 0 ? applicableJurisdictions : US_JURISDICTIONS;
    const remaining = pool.filter(code => !excludedUpper.has(code.toUpperCase()));
    return remaining.length > 0 ? remaining : [`All Except ${excluded.join(', ')}`];
  }

  const parts = parseJurisdictionTokens(trimmed);
  return parts.length > 0 ? parts : [trimmed];
}

function expandDimensionTokens(rawValue: string, allowSplit: boolean, fallback: string): string[] {
  const trimmed = rawValue.trim();
  if (!trimmed) return [fallback];
  if (!allowSplit || !trimmed.includes(',')) return [trimmed];
  const parts = trimmed
    .split(',')
    .map(p => p.trim())
    .filter(Boolean);
  return parts.length > 0 ? parts : [trimmed];
}

function expandAgeTokens(rawAge: string, allowSplit: boolean): string[] {
  const trimmed = rawAge.trim();
  if (!trimmed) return ['All Ages'];
  if (!allowSplit || !trimmed.includes(',')) return [trimmed];
  const parts = trimmed
    .split(',')
    .map(p => p.trim())
    .filter(Boolean);
  const looksLikeAgeRanges =
    parts.length > 1 &&
    parts.every(part => /^(?:\d+\s*(?:-\s*\d+|\+)?|all(?:\s+ages)?|under\s+\d+|over\s+\d+)$/i.test(part));
  return looksLikeAgeRanges ? parts : [trimmed];
}

export const CARTESIAN_TABLE_COLUMNS: Array<{ name: string; type: string }> = [
  { name: 'story_id', type: 'TEXT' },
  { name: 'product', type: 'TEXT' },
  { name: 'channel', type: 'TEXT' },
  { name: 'state', type: 'TEXT' },
  { name: 'age_range', type: 'TEXT' },
  { name: 'scenario', type: 'TEXT' },
  { name: 'scenario_reference', type: 'TEXT' },
  { name: 'source_sheet', type: 'TEXT' },
  { name: 'source_row', type: 'INTEGER' },
  { name: 'raw_state', type: 'TEXT' },
  { name: 'story_markdown', type: 'TEXT' },
];

export function executeCartesianExpansion(
  inputs: unknown[],
  rawConfig: Record<string, unknown> = {}
): CartesianExpansionResult {
  validateCartesianExpansionConfig(rawConfig);
  const config = rawConfig as CartesianExpansionConfig;
  const allStateMode: AllStateExpansionMode = config.allStateMode ?? 'nationwide';
  const nationwideLabel = (config.nationwideLabel ?? DEFAULT_NATIONWIDE_LABEL).trim() || DEFAULT_NATIONWIDE_LABEL;
  const storyIdPrefix = ((config.storyIdPrefix ?? 'US').trim() || 'US').replace(/-+$/, '');
  const splitProduct = config.expandMultiValueProduct !== false;
  const splitChannel = config.expandMultiValueChannel !== false;
  const splitAge = config.expandMultiValueAge !== false;

  const customPool = config.customJurisdictions?.trim()
    ? parseJurisdictionTokens(config.customJurisdictions)
    : [];

  const { sourceWorksheet, records } = extractRawScenarioRecords(inputs, config);
  const productJurisdictions = collectProductJurisdictions(records);

  interface PendingCombination {
    product: string;
    channel: string;
    state: string;
    ageRange: string;
    scenario: string;
    sourceSheet: string;
    sourceRow: number;
    rawState: string;
    canonicalKey: string;
  }

  const uniqueCombinations: PendingCombination[] = [];
  const seenKeys = new Set<string>();
  let duplicatesRemoved = 0;

  for (const record of records) {
    const products = expandDimensionTokens(record.product, splitProduct, 'Unspecified Product');
    const channels = expandDimensionTokens(record.channel, splitChannel, 'Unspecified Channel');
    const ages = expandAgeTokens(record.age, splitAge);
    const cleanScenario = normalizeScenarioDescription(record.scenario);
    if (!cleanScenario) continue;

    for (const product of products) {
      const applicablePool =
        customPool.length > 0
          ? customPool
          : allStateMode === 'product-jurisdictions'
            ? productJurisdictions.get(product.toLowerCase()) ?? US_JURISDICTIONS
            : US_JURISDICTIONS;

      const states = expandStateValues(record.state, allStateMode, applicablePool, nationwideLabel);

      for (const channel of channels) {
        for (const state of states) {
          for (const ageRange of ages) {
            const canonicalKey = [product, channel, state, ageRange, cleanScenario]
              .map(part => part.trim().toLowerCase())
              .join('||');
            if (seenKeys.has(canonicalKey)) {
              duplicatesRemoved += 1;
              continue;
            }
            seenKeys.add(canonicalKey);
            uniqueCombinations.push({
              product,
              channel,
              state,
              ageRange,
              scenario: cleanScenario,
              sourceSheet: record.sourceSheet,
              sourceRow: record.sourceRow,
              rawState: record.state,
              canonicalKey,
            });
          }
        }
      }
    }
  }

  const padWidth = Math.max(3, String(uniqueCombinations.length).length);
  const stories: CartesianUserStory[] = uniqueCombinations.map((item, idx) => {
    const paddedIdx = String(idx + 1).padStart(padWidth, '0');
    const storyId = `${storyIdPrefix}-${paddedIdx}`;
    const scenarioReference = `SCN-${paddedIdx}-${deterministicScenarioHash(item.canonicalKey)}`;
    const title = `${storyId}: ${item.product} - ${item.channel} - ${item.state} (${item.ageRange})`;
    const storyMarkdown = formatCartesianUserStoryBlock({
      story_id: storyId,
      product: item.product,
      channel: item.channel,
      state: item.state,
      age_range: item.ageRange,
      scenario: item.scenario,
      scenario_reference: scenarioReference,
    });
    return {
      story_id: storyId,
      title,
      product: item.product,
      channel: item.channel,
      state: item.state,
      age_range: item.ageRange,
      scenario: item.scenario,
      scenario_reference: scenarioReference,
      source_sheet: item.sourceSheet,
      source_row: item.sourceRow,
      raw_state: item.rawState,
      story_markdown: storyMarkdown,
    };
  });

  const markdown = buildCartesianWikiMarkdown(stories, sourceWorksheet);
  const metrics: CartesianExpansionMetrics = {
    sourceWorksheet,
    inputRowCount: records.length,
    expandedStoryCount: stories.length,
    duplicatesRemoved,
    uniqueProducts: new Set(stories.map(s => s.product)).size,
    uniqueChannels: new Set(stories.map(s => s.channel)).size,
    uniqueStates: new Set(stories.map(s => s.state)).size,
    uniqueAgeRanges: new Set(stories.map(s => s.age_range)).size,
    allStateMode,
  };

  const table: QueryTable = {
    name: 'cartesian_user_stories',
    columns: CARTESIAN_TABLE_COLUMNS,
    rows: stories,
    truncated: false,
  };

  return {
    tables: [table],
    stories,
    markdown,
    metrics,
  };
}
