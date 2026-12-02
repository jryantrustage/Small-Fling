import fs from 'node:fs';
import path from 'node:path';
import XLSX from 'xlsx';
import { convertWorksheetToJson } from './workbook-service.js';
import type { WorkbookDocument } from './types.js';

export type WorkbookLoadStage = 'read' | 'parse' | 'convert';
export interface WorkbookLoadProgress { stage: WorkbookLoadStage; done: number; total: number; sheet?: string }
export interface LoadedWorkbook { document: WorkbookDocument; bytes: number; cached: boolean; parseMs: number }

const MAX_ENTRIES = 4;
const cache = new Map<string, { document: WorkbookDocument; bytes: number; parseMs: number }>();
const inFlight = new Map<string, { promise: Promise<LoadedWorkbook>; listeners: Set<(progress: WorkbookLoadProgress) => void> }>();

function cacheKey(fullPath: string, stat: fs.Stats): string {
  return `${path.resolve(fullPath)}|${stat.size}|${stat.mtimeMs}`;
}
function deepFreeze<T>(value: T): T {
  if (value && typeof value === 'object' && !Object.isFrozen(value) && !(value instanceof Date)) {
    Object.freeze(value);
    for (const child of Object.values(value)) deepFreeze(child);
  }
  return value;
}
function remember(key: string, entry: { document: WorkbookDocument; bytes: number; parseMs: number }): void {
  const prefix = key.slice(0, key.indexOf('|') + 1);
  for (const existing of cache.keys()) if (existing.startsWith(prefix)) cache.delete(existing);
  cache.set(key, entry);
  while (cache.size > MAX_ENTRIES) cache.delete(cache.keys().next().value!);
}
function newDocument(fullPath: string, worksheets: WorkbookDocument['worksheets']): WorkbookDocument {
  return { sourceFile: path.resolve(fullPath), generatedAt: new Date().toISOString(), worksheets };
}

/** Parses a workbook once per file revision. Concurrent callers share one parse and its progress. */
export async function loadWorkbook(fullPath: string, onProgress?: (progress: WorkbookLoadProgress) => void): Promise<LoadedWorkbook> {
  const stat = await fs.promises.stat(fullPath);
  const key = cacheKey(fullPath, stat);
  const hit = cache.get(key);
  if (hit) {
    cache.delete(key); cache.set(key, hit);
    const total = hit.document.worksheets.length;
    onProgress?.({ stage: 'read', done: hit.bytes, total: hit.bytes });
    onProgress?.({ stage: 'parse', done: 1, total: 1 });
    onProgress?.({ stage: 'convert', done: total, total });
    return { ...hit, cached: true };
  }
  const running = inFlight.get(key);
  if (running) {
    if (onProgress) running.listeners.add(onProgress);
    try { return await running.promise; } finally { if (onProgress) running.listeners.delete(onProgress); }
  }
  const listeners = new Set<(progress: WorkbookLoadProgress) => void>(onProgress ? [onProgress] : []);
  const emit = (progress: WorkbookLoadProgress) => { for (const listener of listeners) listener(progress); };
  const promise = (async (): Promise<LoadedWorkbook> => {
    const started = Date.now();
    emit({ stage: 'read', done: 0, total: stat.size });
    const buffer = await fs.promises.readFile(fullPath);
    emit({ stage: 'read', done: buffer.length, total: buffer.length });
    emit({ stage: 'parse', done: 0, total: 1 });
    await new Promise((resolve) => setImmediate(resolve));
    const workbook = XLSX.read(buffer, { cellDates: true });
    emit({ stage: 'parse', done: 1, total: 1 });
    const total = workbook.SheetNames.length;
    const worksheets: WorkbookDocument['worksheets'] = [];
    emit({ stage: 'convert', done: 0, total });
    for (const name of workbook.SheetNames) {
      // Yield between sheets so progress is flushed and other requests are served.
      await new Promise((resolve) => setImmediate(resolve));
      worksheets.push(convertWorksheetToJson(workbook, name));
      emit({ stage: 'convert', done: worksheets.length, total, sheet: name });
    }
    const entry = { document: deepFreeze(newDocument(fullPath, worksheets)), bytes: buffer.length, parseMs: Date.now() - started };
    remember(key, entry);
    return { ...entry, cached: false };
  })();
  inFlight.set(key, { promise, listeners });
  try { return await promise; } finally { inFlight.delete(key); }
}

/** Synchronous variant for callers that cannot await; reuses and populates the same cache. */
export function loadWorkbookSync(fullPath: string): WorkbookDocument {
  const stat = fs.statSync(fullPath);
  const key = cacheKey(fullPath, stat);
  const hit = cache.get(key);
  if (hit) return hit.document;
  const started = Date.now();
  const workbook = XLSX.readFile(fullPath, { cellDates: true });
  const document = deepFreeze(newDocument(fullPath, workbook.SheetNames.map((name) => convertWorksheetToJson(workbook, name))));
  remember(key, { document, bytes: stat.size, parseMs: Date.now() - started });
  return document;
}
