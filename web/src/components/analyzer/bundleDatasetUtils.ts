import { normalizeRelPath } from '../../utils/formatters';
import type { CompilerDiagnostic, VfsFileEntry } from './analyzerHelpers';

export type CanonicalFileStatus = 'success' | 'failure' | 'ocr_parsed' | 'images' | 'pending';

export interface BundleDatasetPartMeta {
  part_number: number;
  total_parts: number;
  part_project_id: string;
  part_file_name: string;
  part_frames_count?: number;
}

export interface BundleDatasetFileRow {
  id: string;
  file_number: number;
  bundle_id: string;
  bundle_name: string;
  part_number: number;
  total_parts: number;
  part_project_id: string;
  part_file_name: string;
  path: string;
  normalized_path: string;
  short_name: string;
  dir_path: string;
  ext: string;
  expected_lines: number;
  actual_lines: number;
  lines_delta: number;
  lines_matches: boolean;
  expected_size: number;
  actual_size: number;
  size_delta: number;
  size_matches: boolean;
  expected_chars: number;
  actual_chars: number;
  chars_delta: number;
  chars_matches: boolean;
  markers_paired: boolean;
  images_count: number;
  has_images: boolean;
  ocr_parsed: boolean;
  has_vfs_content: boolean;
  ast_error_count: number;
  pre_compile_fixes_count: number;
  parsed_100pct: boolean;
  accuracy_pct: number;
  variance_pct: number;
  variance_kinds: string[];
  status: CanonicalFileStatus;
  start_md_line: number;
  end_md_line: number;
  source_frame_ids: string[];
  mismatch_reasons: string[];
}

export interface BundleDatasetResponse {
  status: string;
  project_id: string;
  bundle_id: string;
  bundle_name: string;
  total_parts: number;
  parts: BundleDatasetPartMeta[];
  rows: BundleDatasetFileRow[];
  total_rows: number;
}

export interface DatasetRollupSummary {
  filesCount: number;
  partsCount: number;
  uniqueDirsCount: number;
  fileTypes: Array<{ ext: string; count: number }>;
  expectedLines: number;
  actualLines: number;
  linesDelta: number;
  expectedSize: number;
  actualSize: number;
  sizeDelta: number;
  expectedChars: number;
  actualChars: number;
  charsDelta: number;
  totalImages: number;
  filesWithImages: number;
  ocrParsedCount: number;
  parsed100Count: number;
  successCount: number;
  failureCount: number;
  pendingCount: number;
  totalAstErrors: number;
  filesWithAstErrors: number;
  varianceFilesCount: number;
  avgAccuracyPct: number;
  avgVariancePct: number;
}

export type TableGroupByMode = 'part' | 'dir_path' | 'ext' | 'status' | 'variance' | 'none';

export type TableSortColumn =
  | 'path'
  | 'dir_path'
  | 'part_number'
  | 'ext'
  | 'accuracy_pct'
  | 'variance_pct'
  | 'expected_lines'
  | 'actual_lines'
  | 'expected_size'
  | 'actual_size'
  | 'expected_chars'
  | 'actual_chars'
  | 'images_count'
  | 'ast_error_count'
  | 'status';

export interface TableGroupBucket {
  groupKey: string;
  label: string;
  sublabel?: string;
  rows: BundleDatasetFileRow[];
  rollup: DatasetRollupSummary;
}

export interface VfsBranchFolderNode {
  name: string;
  fullPath: string;
  depth: number;
  folders: VfsBranchFolderNode[];
  files: VfsBranchFileLeaf[];
  totalFiles: number;
  parsed100Count: number;
  totalAstErrors: number;
  totalSearchMatches: number;
}

export interface VfsBranchFileLeaf {
  file: VfsFileEntry;
  normPath: string;
  shortName: string;
  dirPath: string;
  ext: string;
  parsed100Pct: boolean;
  astErrorCount: number;
  hasDiff: boolean;
  diffCount: number;
  searchMatchCount: number;
  accuracyPct: number;
  varianceKinds: string[];
  status: CanonicalFileStatus;
}

export function isVfsFileParsed100Pct(file: VfsFileEntry): boolean {
  if (file.tag_status === 'generated') return false;
  if (file.all_metrics_match === true) return true;
  const markersOk = file.markers_paired !== false;
  const expLines = Number(file.expected_lines || 0);
  const expSize = Number(file.expected_size ?? file.size ?? 0);
  const expChars = Number(file.expected_chars || 0);
  const actLines = Number(file.actual_lines || 0);
  const actSize = Number(file.actual_size ?? (file.content ? file.content.length : 0));
  const actChars = Number(file.actual_chars ?? (file.content ? file.content.length : 0));

  const linesOk = file.lines_matches ?? (expLines <= 0 || actLines === expLines);
  const sizeOk = file.size_matches ?? (expSize <= 0 || actSize === expSize);
  const charsOk = file.chars_matches ?? (expChars <= 0 || actChars === expChars);
  return Boolean(markersOk && linesOk && sizeOk && charsOk);
}

export function computeVfsFileMetrics(file: VfsFileEntry, astErrorCount: number): {
  parsed100Pct: boolean;
  accuracyPct: number;
  variancePct: number;
  varianceKinds: string[];
  status: CanonicalFileStatus;
} {
  const expLines = Number(file.expected_lines || 0);
  const actLines = Number(file.actual_lines || (file.content ? file.content.split('\n').length : 0));
  const expSize = Number(file.expected_size ?? file.size ?? 0);
  const actSize = Number(file.actual_size ?? (file.content ? new TextEncoder().encode(file.content).length : 0));
  const expChars = Number(file.expected_chars || 0);
  const actChars = Number(file.actual_chars ?? (file.content ? file.content.length : 0));
  const markersPaired = file.markers_paired !== false;
  const linesOk = file.lines_matches ?? (expLines <= 0 || actLines === expLines);
  const sizeOk = file.size_matches ?? (expSize <= 0 || actSize === expSize);
  const charsOk = file.chars_matches ?? (expChars <= 0 || actChars === expChars);

  const varianceKinds: string[] = [];
  if (!markersPaired) varianceKinds.push('markers');
  if (expLines > 0 && !linesOk) varianceKinds.push('lines');
  if (expSize > 0 && !sizeOk) varianceKinds.push('size');
  if (expChars > 0 && !charsOk) varianceKinds.push('chars');
  if (astErrorCount > 0) varianceKinds.push('ast');

  const parsed100Pct = isVfsFileParsed100Pct(file);
  const ratios: number[] = [];
  if (expLines > 0) ratios.push(Math.max(0, 1 - Math.abs(actLines - expLines) / expLines));
  if (expSize > 0) ratios.push(Math.max(0, 1 - Math.abs(actSize - expSize) / expSize));
  if (expChars > 0) ratios.push(Math.max(0, 1 - Math.abs(actChars - expChars) / expChars));

  let acc = ratios.length > 0 ? (ratios.reduce((a, b) => a + b, 0) / ratios.length) * 100 : (markersPaired ? 100 : 50);
  if (!markersPaired) acc *= 0.85;
  const accuracyPct = Math.round(Math.max(0, Math.min(100, acc)) * 100) / 100;
  const variancePct = Math.round(Math.max(0, 100 - accuracyPct) * 100) / 100;

  let status: CanonicalFileStatus = 'ocr_parsed';
  if (parsed100Pct && astErrorCount === 0) status = 'success';
  else if (varianceKinds.length > 0 || !parsed100Pct) status = 'failure';

  return { parsed100Pct, accuracyPct, variancePct, varianceKinds, status };
}

/** Synthesize unified dataset rows directly from in-memory VFS files when backend bundle-dataset hasn't loaded yet. */
export function synthesizeDatasetRowsFromVfs(
  vfsFiles: VfsFileEntry[],
  diagnosticsByFile: Map<string, CompilerDiagnostic[]>,
  fileDiagCounts: Record<string, number>,
  projectId: string
): BundleDatasetFileRow[] {
  return vfsFiles
    .filter((f) => f.tag_status !== 'generated')
    .map((f, idx) => {
      const normPath = normalizeRelPath(f.normalized_path || f.path);
      const shortName = normPath.split('/').pop() || normPath;
      const dirPath = normPath.includes('/') ? normPath.slice(0, normPath.lastIndexOf('/')) : '(root)';
      let ext = (f.ext || (shortName.includes('.') ? `.${shortName.split('.').pop()}` : '(none)')).toLowerCase();
      if (ext && !ext.startsWith('.') && ext !== '(none)') ext = `.${ext}`;

      const astErrs =
        fileDiagCounts[normPath] ??
        (diagnosticsByFile.get(normPath)?.length || 0);
      const metrics = computeVfsFileMetrics(f, astErrs);

      const expLines = Number(f.expected_lines || 0);
      const actLines = Number(f.actual_lines || (f.content ? f.content.split('\n').length : 0));
      const expSize = Number(f.expected_size ?? f.size ?? 0);
      const actSize = Number(f.actual_size ?? (f.content ? f.content.length : 0));
      const expChars = Number(f.expected_chars || expSize);
      const actChars = Number(f.actual_chars ?? (f.content ? f.content.length : 0));
      const pno = Number(f.part_number || 1);
      const totP = Number(f.total_parts || 1);

      return {
        id: `p${pno}:${normPath}`,
        file_number: Number(f.index || idx + 1),
        bundle_id: projectId,
        bundle_name: normPath.split('/')[0] || projectId,
        part_number: pno,
        total_parts: totP,
        part_project_id: projectId,
        part_file_name: `Part ${pno}`,
        path: normPath,
        normalized_path: normPath,
        short_name: shortName,
        dir_path: dirPath,
        ext,
        expected_lines: expLines,
        actual_lines: actLines,
        lines_delta: expLines > 0 ? actLines - expLines : 0,
        lines_matches: f.lines_matches ?? (expLines <= 0 || actLines === expLines),
        expected_size: expSize,
        actual_size: actSize,
        size_delta: expSize > 0 ? actSize - expSize : 0,
        size_matches: f.size_matches ?? (expSize <= 0 || actSize === expSize),
        expected_chars: expChars,
        actual_chars: actChars,
        chars_delta: expChars > 0 ? actChars - expChars : 0,
        chars_matches: f.chars_matches ?? (expChars <= 0 || actChars === expChars),
        markers_paired: f.markers_paired !== false,
        images_count: Array.isArray(f.source_frame_ids) ? f.source_frame_ids.length : 0,
        has_images: Array.isArray(f.source_frame_ids) && f.source_frame_ids.length > 0,
        ocr_parsed: true,
        has_vfs_content: true,
        ast_error_count: astErrs,
        pre_compile_fixes_count: Number(f.pre_compile_fixes_count || 0),
        parsed_100pct: metrics.parsed100Pct,
        accuracy_pct: metrics.accuracyPct,
        variance_pct: metrics.variancePct,
        variance_kinds: metrics.varianceKinds,
        status: metrics.status,
        start_md_line: Number(f.tag_start_md_line || f.start_md_line || 0),
        end_md_line: Number(f.end_md_line || 0),
        source_frame_ids: Array.isArray(f.source_frame_ids) ? f.source_frame_ids : [],
        mismatch_reasons: Array.isArray(f.mismatch_reasons) ? f.mismatch_reasons : [],
      };
    });
}

/**
 * Attribute-aware search query matcher supporting both free text and structured hydration attributes:
 *   ext:.tsx | type:ts | dir:atoms | part:1 | status:success|failure|ocr_parsed|images|pending
 *   variance:any|none|size|lines|chars|ast | parsed:100 | size>1000 | size<500 | chars>500
 *   lines>50 | ast>0 | ast:0 | images>0
 */
export function tokenizeSearchQuery(rawQuery: string): string[] {
  return (rawQuery || '')
    .trim()
    .split(/\s+/)
    .map((t) => t.trim())
    .filter(Boolean);
}

function compareNumericExpr(val: number, op: string, target: number): boolean {
  if (op === '>') return val > target;
  if (op === '>=') return val >= target;
  if (op === '<') return val < target;
  if (op === '<=') return val <= target;
  return val === target;
}

export function matchesAttributeTokens(
  row: BundleDatasetFileRow,
  tokens: string[],
  optionalContentText?: string
): boolean {
  if (!tokens.length) return true;
  for (const rawTok of tokens) {
    const tok = rawTok.toLowerCase();

    // Numeric comparisons: size>1000, chars>=500, lines<20, ast>0, images>=2, acc<100, var>0
    const numMatch = tok.match(/^(size|bytes|chars|lines|ast|errors|images|frames|part|acc|accuracy|var|variance)(>=|<=|>|<|=|:)(\d+(?:\.\d+)?)$/);
    if (numMatch) {
      const [, field, opRaw, numStr] = numMatch;
      const op = opRaw === ':' ? '=' : opRaw;
      const target = Number(numStr);
      let metricVal = 0;
      if (field === 'size' || field === 'bytes') metricVal = row.actual_size || row.expected_size;
      else if (field === 'chars') metricVal = row.actual_chars || row.expected_chars;
      else if (field === 'lines') metricVal = row.actual_lines || row.expected_lines;
      else if (field === 'ast' || field === 'errors') metricVal = row.ast_error_count;
      else if (field === 'images' || field === 'frames') metricVal = row.images_count;
      else if (field === 'part') metricVal = row.part_number;
      else if (field === 'acc' || field === 'accuracy') metricVal = row.accuracy_pct;
      else if (field === 'var' || field === 'variance') metricVal = row.variance_pct;
      if (!compareNumericExpr(metricVal, op, target)) return false;
      continue;
    }

    // Key:value hydration attributes
    const kvMatch = tok.match(/^([a-z_]+):(.+)$/);
    if (kvMatch) {
      const [, key, val] = kvMatch;
      if (key === 'ext' || key === 'type') {
        const cleanVal = val.startsWith('.') ? val : `.${val}`;
        if (row.ext.toLowerCase() !== cleanVal && !row.ext.toLowerCase().includes(val)) return false;
        continue;
      }
      if (key === 'dir' || key === 'folder' || key === 'path') {
        if (!row.dir_path.toLowerCase().includes(val) && !row.normalized_path.toLowerCase().includes(val)) return false;
        continue;
      }
      if (key === 'status') {
        if (val === 'images' && !row.has_images) return false;
        else if (val === 'ocr' || val === 'ocr_parsed') {
          if (!row.ocr_parsed) return false;
        } else if (val !== 'images' && row.status !== val) {
          return false;
        }
        continue;
      }
      if (key === 'variance' || key === 'var') {
        if (val === 'any' || val === 'yes') {
          if (row.variance_kinds.length === 0 && row.variance_pct === 0) return false;
        } else if (val === 'none' || val === 'exact' || val === '0') {
          if (row.variance_kinds.length > 0 || row.variance_pct > 0) return false;
        } else if (!row.variance_kinds.includes(val)) {
          return false;
        }
        continue;
      }
      if (key === 'parsed') {
        if ((val === '100' || val === '100%' || val === 'true') && !row.parsed_100pct) return false;
        if ((val === 'partial' || val === 'false') && row.parsed_100pct) return false;
        continue;
      }
    }

    // Free-text fallback across path, dir, ext, status, part, mismatch reasons, and optional file content
    const hay = `${row.normalized_path} ${row.dir_path} ${row.short_name} ${row.ext} part${row.part_number} ${row.part_file_name} ${row.status} ${row.variance_kinds.join(' ')} ${row.mismatch_reasons.join(' ')}`.toLowerCase();
    const contentHit = optionalContentText ? optionalContentText.toLowerCase().includes(tok) : false;
    if (!hay.includes(tok) && !contentHit) return false;
  }
  return true;
}

export function computeRollupSummary(rows: BundleDatasetFileRow[]): DatasetRollupSummary {
  const dirs = new Set<string>();
  const parts = new Set<number>();
  const extCounts = new Map<string, number>();

  let expectedLines = 0;
  let actualLines = 0;
  let linesDelta = 0;
  let expectedSize = 0;
  let actualSize = 0;
  let sizeDelta = 0;
  let expectedChars = 0;
  let actualChars = 0;
  let charsDelta = 0;
  let totalImages = 0;
  let filesWithImages = 0;
  let ocrParsedCount = 0;
  let parsed100Count = 0;
  let successCount = 0;
  let failureCount = 0;
  let pendingCount = 0;
  let totalAstErrors = 0;
  let filesWithAstErrors = 0;
  let varianceFilesCount = 0;
  let accuracySum = 0;
  let accuracyDenom = 0;

  for (const r of rows) {
    if (r.dir_path) dirs.add(r.dir_path);
    parts.add(r.part_number);
    const ex = r.ext || '(none)';
    extCounts.set(ex, (extCounts.get(ex) || 0) + 1);

    expectedLines += r.expected_lines;
    actualLines += r.actual_lines;
    expectedSize += r.expected_size;
    actualSize += r.actual_size;
    expectedChars += r.expected_chars;
    actualChars += r.actual_chars;
    totalImages += r.images_count;
    if (r.has_images) filesWithImages += 1;
    if (r.ocr_parsed) {
      ocrParsedCount += 1;
      accuracySum += r.accuracy_pct;
      accuracyDenom += 1;
      linesDelta += r.lines_delta;
      sizeDelta += r.size_delta;
      charsDelta += r.chars_delta;
    }
    if (r.parsed_100pct) parsed100Count += 1;
    if (r.status === 'success') successCount += 1;
    else if (r.status === 'failure') failureCount += 1;
    else if (r.status === 'pending' || r.status === 'images') pendingCount += 1;
    totalAstErrors += r.ast_error_count;
    if (r.ast_error_count > 0) filesWithAstErrors += 1;
    if (r.variance_kinds.length > 0 || r.variance_pct > 0) varianceFilesCount += 1;
  }

  const fileTypes = Array.from(extCounts.entries())
    .map(([ext, count]) => ({ ext, count }))
    .sort((a, b) => b.count - a.count || a.ext.localeCompare(b.ext));

  const avgAccuracyPct = accuracyDenom > 0 ? Math.round((accuracySum / accuracyDenom) * 10) / 10 : 0;
  const avgVariancePct = accuracyDenom > 0 ? Math.round(Math.max(0, 100 - avgAccuracyPct) * 10) / 10 : 0;

  return {
    filesCount: rows.length,
    partsCount: parts.size,
    uniqueDirsCount: dirs.size,
    fileTypes,
    expectedLines,
    actualLines,
    linesDelta,
    expectedSize,
    actualSize,
    sizeDelta,
    expectedChars,
    actualChars,
    charsDelta,
    totalImages,
    filesWithImages,
    ocrParsedCount,
    parsed100Count,
    successCount,
    failureCount,
    pendingCount,
    totalAstErrors,
    filesWithAstErrors,
    varianceFilesCount,
    avgAccuracyPct,
    avgVariancePct,
  };
}

export function classifyVarianceBucket(row: BundleDatasetFileRow): { key: string; label: string; order: number } {
  if (!row.ocr_parsed) {
    return { key: 'not_parsed', label: row.has_images ? 'Images Captured (Awaiting OCR)' : 'Pending Capture', order: 5 };
  }
  if (row.parsed_100pct && row.ast_error_count === 0) {
    return { key: 'exact_100', label: '100% Exact Reproduction (0 Variance)', order: 1 };
  }
  if (row.parsed_100pct && row.ast_error_count > 0) {
    return { key: 'parsed_100_ast', label: '100% Parsed — AST Parsing Errors Only', order: 2 };
  }
  if (row.variance_pct < 5) {
    return { key: 'minor_variance', label: 'Minor Reproduction Variance (< 5%)', order: 3 };
  }
  return { key: 'major_variance', label: 'Major Reproduction Variance (≥ 5%)', order: 4 };
}

export function sortDatasetRows(
  rows: BundleDatasetFileRow[],
  sortBy: TableSortColumn,
  sortDir: 'asc' | 'desc'
): BundleDatasetFileRow[] {
  const mult = sortDir === 'asc' ? 1 : -1;
  return [...rows].sort((a, b) => {
    let cmp = 0;
    switch (sortBy) {
      case 'path':
        cmp = a.normalized_path.localeCompare(b.normalized_path);
        break;
      case 'dir_path':
        cmp = a.dir_path.localeCompare(b.dir_path) || a.short_name.localeCompare(b.short_name);
        break;
      case 'part_number':
        cmp = a.part_number - b.part_number || a.file_number - b.file_number;
        break;
      case 'ext':
        cmp = a.ext.localeCompare(b.ext) || a.normalized_path.localeCompare(b.normalized_path);
        break;
      case 'accuracy_pct':
        cmp = a.accuracy_pct - b.accuracy_pct;
        break;
      case 'variance_pct':
        cmp = a.variance_pct - b.variance_pct;
        break;
      case 'expected_lines':
        cmp = a.expected_lines - b.expected_lines;
        break;
      case 'actual_lines':
        cmp = a.actual_lines - b.actual_lines;
        break;
      case 'expected_size':
        cmp = a.expected_size - b.expected_size;
        break;
      case 'actual_size':
        cmp = a.actual_size - b.actual_size;
        break;
      case 'expected_chars':
        cmp = a.expected_chars - b.expected_chars;
        break;
      case 'actual_chars':
        cmp = a.actual_chars - b.actual_chars;
        break;
      case 'images_count':
        cmp = a.images_count - b.images_count;
        break;
      case 'ast_error_count':
        cmp = a.ast_error_count - b.ast_error_count;
        break;
      case 'status':
        cmp = a.status.localeCompare(b.status) || a.variance_pct - b.variance_pct;
        break;
    }
    return cmp * mult;
  });
}

export function groupDatasetRows(rows: BundleDatasetFileRow[], groupBy: TableGroupByMode): TableGroupBucket[] {
  if (groupBy === 'none') {
    return [
      {
        groupKey: '__all__',
        label: 'All Bundle Files',
        rows,
        rollup: computeRollupSummary(rows),
      },
    ];
  }

  const buckets = new Map<string, { label: string; sublabel?: string; order: number; rows: BundleDatasetFileRow[] }>();

  for (const r of rows) {
    let key = '';
    let label = '';
    let sublabel: string | undefined;
    let order = 0;

    if (groupBy === 'part') {
      key = `part_${r.part_number}`;
      label = `Part ${r.part_number}/${r.total_parts} · ${r.part_file_name}`;
      order = r.part_number;
    } else if (groupBy === 'dir_path') {
      key = `dir_${r.dir_path}`;
      label = r.dir_path === '(root)' ? '(root)' : `${r.dir_path}/`;
      order = 0;
    } else if (groupBy === 'ext') {
      key = `ext_${r.ext}`;
      label = r.ext;
      order = 0;
    } else if (groupBy === 'status') {
      const statusLabels: Record<CanonicalFileStatus, [string, number]> = {
        success: ['Success (100% Exact & 0 AST Errors)', 1],
        failure: ['Failure / Variance Detected', 2],
        ocr_parsed: ['OCR Parsed', 3],
        images: ['Images Captured (Awaiting OCR)', 4],
        pending: ['Pending Capture', 5],
      };
      key = `status_${r.status}`;
      label = statusLabels[r.status]?.[0] || r.status;
      order = statusLabels[r.status]?.[1] || 9;
    } else if (groupBy === 'variance') {
      const vb = classifyVarianceBucket(r);
      key = `var_${vb.key}`;
      label = vb.label;
      order = vb.order;
    }

    let b = buckets.get(key);
    if (!b) {
      b = { label, sublabel, order, rows: [] };
      buckets.set(key, b);
    }
    b.rows.push(r);
  }

  return Array.from(buckets.entries())
    .sort(([, a], [, b]) => {
      if (groupBy === 'part' || groupBy === 'status' || groupBy === 'variance') {
        return a.order - b.order || a.label.localeCompare(b.label);
      }
      return b.rows.length - a.rows.length || a.label.localeCompare(b.label);
    })
    .map(([groupKey, b]) => ({
      groupKey,
      label: b.label,
      sublabel: b.sublabel,
      rows: b.rows,
      rollup: computeRollupSummary(b.rows),
    }));
}

export function buildVfsBranchTree(leaves: VfsBranchFileLeaf[]): {
  rootFolders: VfsBranchFolderNode[];
  rootFiles: VfsBranchFileLeaf[];
} {
  const rootFiles: VfsBranchFileLeaf[] = [];
  const rootFolders: VfsBranchFolderNode[] = [];
  const rootMap = new Map<string, VfsBranchFolderNode>();
  const childMap = new WeakMap<VfsBranchFolderNode, Map<string, VfsBranchFolderNode>>();

  const getOrCreate = (
    parent: VfsBranchFolderNode | null,
    seg: string,
    fullPath: string,
    depth: number
  ): VfsBranchFolderNode => {
    const map = parent ? childMap.get(parent)! : rootMap;
    const key = seg.toLowerCase();
    let node = map.get(key);
    if (!node) {
      node = {
        name: seg,
        fullPath,
        depth,
        folders: [],
        files: [],
        totalFiles: 0,
        parsed100Count: 0,
        totalAstErrors: 0,
        totalSearchMatches: 0,
      };
      map.set(key, node);
      childMap.set(node, new Map());
      if (parent) parent.folders.push(node);
      else rootFolders.push(node);
    }
    return node;
  };

  for (const leaf of leaves) {
    const segs =
      leaf.dirPath && leaf.dirPath !== '(root)'
        ? leaf.dirPath.split('/').filter(Boolean)
        : [];
    if (segs.length === 0) {
      rootFiles.push(leaf);
      continue;
    }
    let parent: VfsBranchFolderNode | null = null;
    let running = '';
    for (let d = 0; d < segs.length; d++) {
      const seg = segs[d];
      running = running ? `${running}/${seg}` : seg;
      const folder = getOrCreate(parent, seg, running, d);
      folder.totalFiles += 1;
      if (leaf.parsed100Pct) folder.parsed100Count += 1;
      folder.totalAstErrors += leaf.astErrorCount;
      folder.totalSearchMatches += leaf.searchMatchCount;
      parent = folder;
    }
    if (parent) parent.files.push(leaf);
  }

  return { rootFolders, rootFiles };
}
