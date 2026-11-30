import path from 'node:path';
import XLSX from 'xlsx';
import type { SearchPhrase, WorkbookDocument, WorkbookRow, WorkbookSheet } from './types.js';

interface TermRule {
  term: string;
  category: string;
  score: number;
  synonyms?: string[];
  aliases?: string[];
  figmaTerms?: string[];
  secondary?: boolean;
}

export interface DerivedRequirementSearchProfile {
  requirementId: string;
  primaryConcepts: string[];
  secondaryConcepts: string[];
  searchAnchors: string[];
  keywordGroups: string[][];
  rankedTerms: Array<{ term: string; score: number }>;
  wiqlSearchTerms: string[];
  figmaSearchTerms: string[];
  confidence: number;
}

const NOISE_WORDS = new Set([
  'a', 'an', 'and', 'answer', 'answered', 'applicant', 'application', 'are', 'click', 'clicking', 'continue', 'displayed', 'error', 'for', 'in',
  'is', 'modal', 'no', 'of', 'on', 'or', 'page', 'presented', 'question', 'save', 'screen', 'selected', 'shown', 'that', 'the', 'these', 'this',
  'to', 'was', 'were', 'yes', 'when', 'with', 'without', 'then', 'than', 'from', 'by', 'be', 'been', 'being', 'agent', 'user', 'read', 'informed',
  'available', 'unavailable', 'fails', 'failed', 'failure', 'required', 'requires', 'should', 'must', 'will', 'can', 'cannot', 'not', 'field', 'value',
]);

const TERM_RULES: TermRule[] = [
  { term: 'voice signature', category: 'VOICE SIGNATURE', score: 9, synonyms: ['voice recording', 'telephone signature'], aliases: ['voice signature api'], figmaTerms: ['voice signature', 'voice recording'] },
  { term: 'authorization language', category: 'VOICE SIGNATURE', score: 9, synonyms: ['authorization'], figmaTerms: ['authorization language'] },
  { term: 'access code', category: 'VOICE SIGNATURE', score: 9, synonyms: ['security code'], secondary: true, figmaTerms: ['access code', 'security code'] },
  { term: 'access number', category: 'VOICE SIGNATURE', score: 9, secondary: true, figmaTerms: ['access number'] },
  { term: 'security code', category: 'VOICE SIGNATURE', score: 9, synonyms: ['access code'], secondary: true, figmaTerms: ['security code'] },
  { term: 'oxygen', category: 'HEALTH DECLINE', score: 10, synonyms: ['oxygen usage'], figmaTerms: ['oxygen usage'] },
  { term: 'wheelchair', category: 'HEALTH DECLINE', score: 10 },
  { term: 'dialysis', category: 'HEALTH DECLINE', score: 10, synonyms: ['renal dialysis'] },
  { term: 'hospice', category: 'HEALTH DECLINE', score: 10 },
  { term: 'daily living assistance', category: 'HEALTH DECLINE', score: 10, aliases: ['activities of daily living', 'adl assistance'] },
  { term: 'ALS', category: 'DECLINE CONDITIONS', score: 10, aliases: ['amyotrophic lateral sclerosis'] },
  { term: 'Alzheimer', category: 'DECLINE CONDITIONS', score: 10, aliases: ["alzheimer's", 'alzheimers'] },
  { term: 'dementia', category: 'DECLINE CONDITIONS', score: 10 },
  { term: 'cancer', category: 'DECLINE CONDITIONS', score: 10 },
  { term: 'cirrhosis', category: 'DECLINE CONDITIONS', score: 10 },
  { term: 'schizophrenia', category: 'DECLINE CONDITIONS', score: 10 },
  { term: 'suicide attempt', category: 'DECLINE CONDITIONS', score: 10, aliases: ['attempted suicide'] },
  { term: 'HIV', category: 'DECLINE CONDITIONS', score: 10, aliases: ['human immunodeficiency virus'] },
  { term: 'AIDS', category: 'DECLINE CONDITIONS', score: 10 },
  { term: 'ARC', category: 'DECLINE CONDITIONS', score: 10, aliases: ['aids related complex'] },
  { term: 'muscular dystrophy', category: 'DECLINE CONDITIONS', score: 10 },
  { term: 'multiple sclerosis', category: 'DECLINE CONDITIONS', score: 10, aliases: ['MS'] },
  { term: 'Parkinson', category: 'DECLINE CONDITIONS', score: 10, aliases: ["parkinson's", 'parkinsons'] },
  { term: 'stroke', category: 'DECLINE CONDITIONS', score: 10 },
  { term: 'sarcoidosis', category: 'DECLINE CONDITIONS', score: 10 },
  { term: 'fibrosis', category: 'DECLINE CONDITIONS', score: 10 },
  { term: 'hepatitis', category: 'DECLINE CONDITIONS', score: 10 },
  { term: 'hemochromatosis', category: 'DECLINE CONDITIONS', score: 10 },
  { term: 'chronic kidney disease', category: 'DECLINE CONDITIONS', score: 10, aliases: ['CKD'] },
  { term: 'heart attack', category: 'CARDIOVASCULAR', score: 10, aliases: ['myocardial infarction'] },
  { term: 'stent placement', category: 'CARDIOVASCULAR', score: 10, synonyms: ['stent'] },
  { term: 'bypass graft', category: 'CARDIOVASCULAR', score: 10, aliases: ['CABG', 'bypass surgery'] },
  { term: 'congestive heart failure', category: 'CARDIOVASCULAR', score: 10, synonyms: ['CHF'], aliases: ['CHF'] },
  { term: 'AFib', category: 'CARDIOVASCULAR', score: 10, synonyms: ['atrial fibrillation'], aliases: ['atrial fibrillation', 'a fib'] },
  { term: 'pulmonary hypertension', category: 'CARDIOVASCULAR', score: 10 },
  { term: 'diabetes', category: 'DECLINE CONDITIONS', score: 10 },
  { term: 'insulin', category: 'DECLINE CONDITIONS', score: 10 },
  { term: 'COPD', category: 'DECLINE CONDITIONS', score: 10, synonyms: ['chronic obstructive pulmonary disease'], aliases: ['chronic obstructive pulmonary disease'] },
  { term: 'emphysema', category: 'DECLINE CONDITIONS', score: 10 },
  { term: 'routing number', category: 'PAYMENT', score: 9, figmaTerms: ['routing number'] },
  { term: 'credit card', category: 'PAYMENT', score: 9, synonyms: ['payment card'], figmaTerms: ['credit card'] },
  { term: 'expiration date', category: 'PAYMENT', score: 9, secondary: true, figmaTerms: ['expiration date'] },
  { term: 'payment frequency', category: 'PAYMENT', score: 9, figmaTerms: ['payment frequency'] },
  { term: 'direct bill', category: 'PAYMENT', score: 9 },
  { term: 'first payment date', category: 'PAYMENT', score: 9, secondary: true },
  { term: 'replacement policy', category: 'REPLACEMENT', score: 8, synonyms: ['policy replacement'], figmaTerms: ['replacement insurance', 'replacement notice'] },
  { term: 'replacement type', category: 'REPLACEMENT', score: 8, figmaTerms: ['replacement type'] },
  { term: 'external replacement', category: 'REPLACEMENT', score: 8 },
  { term: 'internal replacement', category: 'REPLACEMENT', score: 8 },
  { term: 'existing coverage', category: 'REPLACEMENT', score: 8, figmaTerms: ['existing coverage'] },
  { term: "buyer's guide", category: 'REPLACEMENT', score: 8, aliases: ['buyers guide'] },
  { term: 'accelerated death benefit', category: 'RIDERS', score: 10, aliases: ['ADB'] },
  { term: 'accidental death rider', category: 'RIDERS', score: 10, aliases: ['AD rider'] },
  { term: 'underwriting decision', category: 'ENDING STATES', score: 10, aliases: ['underwriting outcome'] },
  { term: 'bad actor', category: 'ENDING STATES', score: 10 },
  { term: 'coverage maximum', category: 'ENDING STATES', score: 10, aliases: ['maximum coverage'] },
  { term: 'pending decision', category: 'ENDING STATES', score: 10 },
  { term: 'prior decline', category: 'ENDING STATES', score: 10, aliases: ['previous decline'] },
  { term: 'generic ending', category: 'ENDING STATES', score: 10 },
  { term: 'email delivery', category: 'DELIVERY', score: 7, secondary: true },
  { term: 'coverage amount', category: 'COVERAGE', score: 7 },
];

function normalizeWhitespace(value: string): string {
  return value.replace(/\s+/g, ' ').trim();
}

function normalizeKey(value: string): string {
  return value.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
}

function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function matchesConcept(text: string, concept: string): boolean {
  const escaped = escapeRegExp(concept).replace(/\s+/g, '\\s+');
  return new RegExp(`(^|[^a-z0-9])${escaped}([^a-z0-9]|$)`, 'i').test(text);
}

function addUnique(values: string[], value: string): void {
  const normalized = normalizeKey(value);
  if (!normalized || values.some((current) => normalizeKey(current) === normalized)) return;
  values.push(value);
}

function buildWiqlSearchTerm(term: string): string {
  const escaped = term.replace(/'/g, "''");
  const tag = normalizeKey(term).replace(/\s+/g, '-');
  return `([System.Title] CONTAINS WORDS '${escaped}' OR [System.Description] CONTAINS WORDS '${escaped}' OR [System.Tags] CONTAINS '${tag}' OR [Microsoft.VSTS.Common.AcceptanceCriteria] CONTAINS WORDS '${escaped}')`;
}

function fallbackCandidates(requirementText: string): Array<{ term: string; score: number }> {
  const candidates = new Map<string, { term: string; score: number }>();
  const chunks = requirementText.split(/[.;:!?()[\]{}\n\r]+/g);

  for (const chunk of chunks) {
    const tokens = chunk
      .split(/[^a-zA-Z0-9']+/g)
      .map((token) => token.replace(/^'+|'+$/g, ''))
      .filter((token) => token.length > 0);
    const meaningful = tokens.filter((token) => !NOISE_WORDS.has(token.toLowerCase()));
    for (let size = Math.min(4, meaningful.length); size >= 2; size -= 1) {
      for (let index = 0; index <= meaningful.length - size; index += 1) {
        const term = meaningful.slice(index, index + size).join(' ');
        const normalized = normalizeKey(term);
        if (normalized.length < 8 || /^[a-z]*\d+[a-z\d-]*$/i.test(normalized)) continue;
        const score = meaningful.some((token) => token.length >= 8 || /^[A-Z]{2,}$/.test(token)) ? 6 : 4;
        const current = candidates.get(normalized);
        if (!current || score > current.score) candidates.set(normalized, { term, score });
      }
    }
  }

  return [...candidates.values()].sort((left, right) => right.score - left.score || left.term.length - right.term.length).slice(0, 4);
}

function extractQuotedPhrases(requirementText: string): string[] {
  const phrases: string[] = [];
  const pattern = /["“”']([^"“”']{2,120})["“”']/g;
  let match: RegExpExecArray | null;
  while ((match = pattern.exec(requirementText)) !== null) {
    const phrase = normalizeWhitespace(match[1]);
    if (normalizeKey(phrase).length >= 2) addUnique(phrases, phrase);
  }
  return phrases;
}

export function deriveRequirementSearchProfile(requirementText: string, requirementId = ''): DerivedRequirementSearchProfile {
  const cleanedText = normalizeWhitespace(requirementText);
  const matchedRules = TERM_RULES.filter((rule) => [rule.term, ...(rule.aliases ?? [])].some((concept) => matchesConcept(cleanedText, concept)));
  const primaryConcepts: string[] = [];
  const secondaryConcepts: string[] = [];
  const searchAnchors: string[] = [];
  const keywordGroups: string[][] = [];
  const rankedTerms: Array<{ term: string; score: number }> = [];
  const figmaSearchTerms: string[] = [];

  for (const rule of matchedRules) {
    addUnique(rule.secondary ? secondaryConcepts : primaryConcepts, rule.term);
    addUnique(searchAnchors, rule.category);
    const group = [rule.term, ...(rule.synonyms ?? [])];
    keywordGroups.push(group);
    for (const term of group) rankedTerms.push({ term, score: rule.score });
    for (const term of rule.figmaTerms ?? group) addUnique(figmaSearchTerms, term);
  }

  if (rankedTerms.length === 0) {
    for (const candidate of fallbackCandidates(cleanedText)) {
      addUnique(primaryConcepts, candidate.term);
      addUnique(searchAnchors, 'DOMAIN CONCEPT');
      keywordGroups.push([candidate.term]);
      rankedTerms.push(candidate);
      addUnique(figmaSearchTerms, candidate.term);
    }
  }

  const dedupedRankedTerms = [...new Map(rankedTerms.map((item) => [normalizeKey(item.term), item])).values()]
    .sort((left, right) => right.score - left.score || left.term.localeCompare(right.term));
  const wiqlSearchTerms = dedupedRankedTerms.map((item) => buildWiqlSearchTerm(item.term));
  const confidence = dedupedRankedTerms.length === 0 ? 0 : Math.min(0.95, 0.45 + dedupedRankedTerms[0].score / 20 + dedupedRankedTerms.length / 25);

  return {
    requirementId,
    primaryConcepts,
    secondaryConcepts,
    searchAnchors,
    keywordGroups,
    rankedTerms: dedupedRankedTerms,
    wiqlSearchTerms,
    figmaSearchTerms,
    confidence: Number(confidence.toFixed(2)),
  };
}

export function convertWorksheetToJson(workbook: XLSX.WorkBook, name: string): WorkbookSheet {
  const sheet = workbook.Sheets[name];
  const range = XLSX.utils.decode_range(sheet['!ref'] ?? 'A1:A1');
  const rows: WorkbookRow[] = [];

  for (let rowIndex = range.s.r; rowIndex <= range.e.r; rowIndex += 1) {
    const cells = [];
    for (let columnIndex = range.s.c; columnIndex <= range.e.c; columnIndex += 1) {
      const address = XLSX.utils.encode_cell({ r: rowIndex, c: columnIndex });
      const cell = sheet[address];
      cells.push({
        column: columnIndex + 1,
        address,
        value: cell?.v ?? null,
        ...(cell?.l?.Target ? { hyperlink: cell.l.Target } : {}),
      });
    }
    rows.push({ row: rowIndex + 1, cells });
  }

  return { name, rows };
}

export function convertWorkbookToJson(workbookPath: string): WorkbookDocument {
  const workbook = XLSX.readFile(workbookPath, { cellDates: true });
  return {
    sourceFile: path.resolve(workbookPath),
    generatedAt: new Date().toISOString(),
    worksheets: workbook.SheetNames.map((name) => convertWorksheetToJson(workbook, name)),
  };
}

export function deriveSearchPhrases(workbook: WorkbookDocument, limit: number): SearchPhrase[] {
  const phrases: SearchPhrase[] = [];
  const seen = new Set<string>();

  for (const worksheet of workbook.worksheets) {
    for (const row of worksheet.rows) {
      for (const cell of row.cells) {
        if (typeof cell.value !== 'string') continue;
        const requirementText = normalizeWhitespace(cell.value);
        if (requirementText.length < 12) continue;
        const profile = deriveRequirementSearchProfile(requirementText, `${worksheet.name}!${cell.address}`);
        const searchTerms = [...extractQuotedPhrases(requirementText), ...profile.rankedTerms.map((term) => term.term)];
        for (const term of searchTerms) {
          const phrase = term.slice(0, 240);
          const normalized = normalizeKey(phrase);
          const sourceKey = `${worksheet.name}:${row.row}:${normalized}`;
          if (seen.has(sourceKey)) continue;
          seen.add(sourceKey);
          phrases.push({
            worksheetName: worksheet.name,
            sourceRow: row.row,
            sourceAddress: cell.address,
            sourceText: requirementText,
            phrase,
          });
          if (limit > 0 && phrases.length >= limit) return phrases;
        }
      }
    }
  }

  return phrases;
}
