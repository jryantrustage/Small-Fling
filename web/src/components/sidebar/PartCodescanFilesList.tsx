import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Braces,
  Database,
  File,
  FileCode2,
  FileText,
  RefreshCw,
  RotateCcw,
  Search,
  Settings,
  SkipForward,
  X,
} from 'lucide-react';
import type {
  CodescanAttributeCheck,
  CodescanIndexEntry,
  CodescanIndexSummary,
  DirectoryStructureData,
  P0PartVerificationData,
  P0VerificationStatus,
} from '../../types';
import { formatBytesCompact, normalizeRelPath } from '../../utils/formatters';

export interface PartHeaderStats {
  files_in_part?: number;
  total_project_files?: number;
  part_size_kb?: number;
  declared_lines?: number;
  declared_chars?: number;
  file_name?: string;
  header_verified?: boolean;
}

export type ValidationChipColorState = 'pass' | 'fail' | 'unverified' | 'warning';

export interface ValidationAttributeChip {
  key: string;
  label: string;
  expectedDisplay: string;
  determinedDisplay: string;
  compactText: string;
  state: ValidationChipColorState;
  tooltip: string;
}

interface PartCodescanFilesListProps {
  entries: CodescanIndexEntry[];
  summary?: CodescanIndexSummary;
  partNumber: number;
  totalParts?: number;
  projectId?: string;
  bundleId?: string;
  isActivePart?: boolean;
  isCapturingPart?: boolean;
  activeCaptureLine?: number;
  activeCaptureFilePath?: string;
  isVerifying?: boolean;
  isLoadingValidation?: boolean;
  onVerifyNow?: (projectId: string, e: React.MouseEvent) => void;
  onToggleSkipFile?: (opts: {
    projectId?: string;
    bundleId?: string;
    partNumber: number;
    entry: CodescanIndexEntry;
    skipped: boolean;
  }) => void;
  partHeader?: Record<string, any> | null;
  directoryStructure?: DirectoryStructureData | null;
  p0Verification?: P0PartVerificationData | null;
  frameCount?: number;
  partStats?: PartHeaderStats;
  selectedFileKey?: string | null;
  onSelectedFileKeyChange?: (nextKey: string | null) => void;
  onSelectFile?: (entry: CodescanIndexEntry, partProjectId?: string, partNumber?: number) => void;
  onOpenFileInAnalyzer?: (entry: CodescanIndexEntry, partProjectId?: string, partNumber?: number) => void;
}

export function formatBytesUltraCompact(bytes: number): string {
  return formatBytesCompact(bytes, { ultra: true });
}

function formatCompactCount(val: number): string {
  if (!Number.isFinite(val)) return '—';
  if (val >= 10000) return `${(val / 1000).toFixed(1)}k`;
  return val.toLocaleString();
}

export function normalizeChipStatus(
  raw?: string | null
): 'pending' | 'undetermined' | 'matched' | 'partial' | 'mismatch' | 'error' | 'skipped' {
  const s = String(raw || '').toLowerCase().trim();
  if (s === 'skipped') return 'skipped';
  if (s === 'matched' || s === 'verified' || s === '100%') return 'matched';
  if (s === 'partial') return 'partial';
  if (s === 'mismatch') return 'mismatch';
  if (s === 'error' || s === 'failed' || s === 'wrong_part_mismatch') return 'error';
  if (s === 'undetermined') return 'undetermined';
  return 'pending';
}

export function resolveEntryChipStatus(
  entry: CodescanIndexEntry
): 'pending' | 'undetermined' | 'matched' | 'partial' | 'mismatch' | 'error' | 'skipped' {
  if (entry.skipped || String(entry.verification_status || '').toLowerCase() === 'skipped') {
    return 'skipped';
  }
  const vs = String(entry.verification_status || '').toLowerCase();
  if (vs === 'matched' || vs === 'partial' || vs === 'mismatch' || vs === 'error') {
    return vs as 'matched' | 'partial' | 'mismatch' | 'error';
  }
  if (entry.p0_verification_status) {
    return normalizeChipStatus(entry.p0_verification_status);
  }
  return 'pending';
}

function statusStateLabel(state: ValidationChipColorState): string {
  if (state === 'pass') return 'PASS';
  if (state === 'fail') return 'FAIL (Mismatch)';
  if (state === 'warning') return 'OTHER ISSUE / WARNING';
  return 'UNVERIFIED';
}

function formatSignedDelta(delta: number, unit = ''): string {
  const sign = delta > 0 ? '+' : '';
  return `${sign}${delta.toLocaleString()}${unit}`;
}

export function buildValidationAttributeChips(
  entry: CodescanIndexEntry,
  resolvedStatus: string
): ValidationAttributeChip[] {
  const checks: Record<string, CodescanAttributeCheck> =
    entry.attribute_checks && typeof entry.attribute_checks === 'object'
      ? entry.attribute_checks
      : {};
  const hasChecks = Object.keys(checks).length > 0;
  const isVerifiedStatus =
    resolvedStatus === 'matched' ||
    resolvedStatus === 'mismatch' ||
    resolvedStatus === 'error' ||
    resolvedStatus === 'partial' ||
    Boolean(entry.scanned);
  const isInProgressScan = Boolean(
    !entry.scanned && entry.start_marker_detected && !entry.markers_paired
  );

  const chips: ValidationAttributeChip[] = [];

  // Helper for numeric attribute checks (start_line, end_line, lines, size, chars)
  const addNumericCheck = (opts: {
    key: string;
    label: string;
    fullName: string;
    expectedRaw: number;
    actualRaw?: number | null;
    isLine?: boolean;
    isBytes?: boolean;
    unit?: string;
    allowZeroExpectedWarning?: boolean;
  }) => {
    const chk = checks[opts.key];
    const expectedNum = Number(chk?.expected ?? opts.expectedRaw ?? 0);
    const hasActualFromCheck = chk !== undefined && chk.actual !== undefined && chk.actual !== null && chk.actual !== '';
    const rawActual = hasActualFromCheck ? Number(chk.actual) : (opts.actualRaw ?? null);
    const hasDetermined =
      hasActualFromCheck ||
      (rawActual !== null &&
        rawActual !== undefined &&
        Number.isFinite(rawActual) &&
        (rawActual > 0 || (isVerifiedStatus && entry.markers_paired)));

    const fmtVal = (v: number, compact: boolean) => {
      if (opts.isLine) return compact ? `${v}` : `L${v.toLocaleString()}`;
      if (opts.isBytes) return compact ? formatBytesUltraCompact(v) : `${v.toLocaleString()} B`;
      return compact ? formatCompactCount(v) : `${v.toLocaleString()}${opts.unit || ''}`;
    };

    const expCompact = expectedNum > 0 || !opts.allowZeroExpectedWarning ? fmtVal(expectedNum, true) : '0';
    const expFull = expectedNum > 0 || !opts.allowZeroExpectedWarning ? fmtVal(expectedNum, false) : '0 (not declared)';
    const detNum = hasDetermined && rawActual !== null && rawActual !== undefined ? Number(rawActual) : null;
    const detCompact = detNum !== null ? fmtVal(detNum, true) : (isInProgressScan && opts.key === 'end_line' ? '…' : '—');
    const detFull = detNum !== null ? fmtVal(detNum, false) : (isInProgressScan && opts.key === 'end_line' ? 'Awaiting END marker' : 'Not yet determined');

    let chipState: ValidationChipColorState = 'unverified';
    let note = '';

    if (chk) {
      if (chk.matched === false) {
        chipState = 'fail';
        const delta =
          typeof chk.delta === 'number'
            ? chk.delta
            : detNum !== null
            ? detNum - expectedNum
            : 0;
        note = `Mismatch delta: ${formatSignedDelta(delta, opts.isBytes ? ' B' : opts.unit || '')}`;
      } else if (opts.allowZeroExpectedWarning && expectedNum === 0 && detNum !== null && detNum > 0) {
        chipState = 'warning';
        note = 'Expected attribute was 0/undeclared in _map.md; determined value cannot be strictly cross-checked.';
      } else if (detNum !== null && expectedNum > 0 && detNum !== expectedNum) {
        chipState = 'warning';
        note = `Tolerant match with difference (${formatSignedDelta(detNum - expectedNum, opts.isBytes ? ' B' : opts.unit || '')})`;
      } else {
        chipState = 'pass';
      }
    } else if (isInProgressScan) {
      if (opts.key === 'start_line' && detNum !== null && detNum > 0) {
        chipState = detNum === expectedNum ? 'pass' : 'fail';
        if (chipState === 'fail') {
          note = `Start marker detected at L${detNum} vs expected L${expectedNum}`;
        }
      } else {
        chipState = 'warning';
        note =
          opts.key === 'end_line'
            ? 'Start marker detected; awaiting closing CODESCAN_FILE_END marker.'
            : 'Partial scan in progress; values reflect lines captured so far.';
      }
    } else if (isVerifiedStatus && detNum !== null) {
      if (opts.allowZeroExpectedWarning && expectedNum === 0 && detNum > 0) {
        chipState = 'warning';
        note = 'Expected attribute was 0/undeclared in _map.md; OCR determined a non-zero value.';
      } else if (expectedNum === 0 && detNum === 0) {
        chipState = 'unverified';
      } else if (detNum === expectedNum) {
        chipState = 'pass';
      } else {
        chipState = 'fail';
        note = `Mismatch delta: ${formatSignedDelta(detNum - expectedNum, opts.isBytes ? ' B' : opts.unit || '')}`;
      }
    } else {
      chipState = 'unverified';
      note = 'Pending OCR scan / verification.';
    }

    const sep = chipState === 'fail' ? '≠' : '/';
    const tooltipLines = [
      `${opts.fullName} — ${statusStateLabel(chipState)}`,
      `Expected: ${expFull}`,
      `Determined: ${detFull}`,
    ];
    if (detNum !== null && expectedNum > 0 && detNum !== expectedNum) {
      const deltaVal = detNum - expectedNum;
      tooltipLines.push(`Delta: ${formatSignedDelta(deltaVal, opts.isBytes ? ' B' : opts.unit || '')}`);
    }
    if (chk?.sandbox_actual !== undefined && chk.sandbox_actual !== null && chk.sandbox_actual !== '') {
      tooltipLines.push(`Sandbox: ${fmtVal(Number(chk.sandbox_actual), false)}`);
    }
    if (note) tooltipLines.push(`Note: ${note}`);

    chips.push({
      key: opts.key,
      label: opts.label,
      expectedDisplay: expCompact,
      determinedDisplay: detCompact,
      compactText: `${opts.label} ${expCompact}${sep}${detCompact}`,
      state: chipState,
      tooltip: tooltipLines.join('\n'),
    });
  };

  addNumericCheck({
    key: 'lines',
    label: 'Ln',
    fullName: 'Line Count',
    expectedRaw: Number(entry.lines || 0),
    actualRaw: entry.actual_lines,
    unit: ' ln',
  });

  addNumericCheck({
    key: 'size',
    label: 'Size',
    fullName: 'Byte Size',
    expectedRaw: Number(entry.size || 0),
    actualRaw: entry.actual_size,
    isBytes: true,
  });

  addNumericCheck({
    key: 'chars',
    label: 'Ch',
    fullName: 'Character Count',
    expectedRaw: Number(entry.chars || 0),
    actualRaw: entry.actual_chars,
    unit: ' chars',
    allowZeroExpectedWarning: true,
  });

  addNumericCheck({
    key: 'start_line',
    label: 'Start',
    fullName: 'Start MD Line',
    expectedRaw: Number(entry.start_line || 0),
    actualRaw: entry.actual_start_line,
    isLine: true,
  });

  addNumericCheck({
    key: 'end_line',
    label: 'End',
    fullName: 'End MD Line',
    expectedRaw: Number(entry.end_line || 0),
    actualRaw: entry.actual_end_line,
    isLine: true,
  });

  // Type check
  const typeChk = checks.type;
  const expType = String(typeChk?.expected ?? entry.type ?? '').trim();
  const detType = String(typeChk?.actual ?? entry.actual_type ?? '').trim();
  if (expType || detType || typeChk) {
    let typeState: ValidationChipColorState = 'unverified';
    let typeNote = '';
    if (typeChk) {
      if (typeChk.matched === false) {
        typeState = 'fail';
        typeNote = `Expected extension "${expType || '—'}" but determined "${detType || '—'}"`;
      } else if (expType && detType && expType !== detType) {
        typeState = 'warning';
        typeNote = `Normalized/case difference: expected "${expType}" vs determined "${detType}"`;
      } else if (!expType && detType) {
        typeState = 'warning';
        typeNote = `Expected type undeclared; determined "${detType}"`;
      } else {
        typeState = 'pass';
      }
    } else if (detType) {
      if (!expType) {
        typeState = 'warning';
        typeNote = `Expected type undeclared; determined "${detType}"`;
      } else if (detType === expType) {
        typeState = 'pass';
      } else if (detType.toLowerCase() === expType.toLowerCase()) {
        typeState = 'warning';
        typeNote = `Case difference: "${expType}" vs "${detType}"`;
      } else {
        typeState = 'fail';
      }
    } else {
      typeNote = 'Pending OCR verification.';
    }
    const sep = typeState === 'fail' ? '≠' : '/';
    const expDisp = expType || '—';
    const detDisp = detType || '—';
    const tt = [
      `File Type — ${statusStateLabel(typeState)}`,
      `Expected: ${expDisp}`,
      `Determined: ${detDisp}`,
    ];
    if (typeNote) tt.push(`Note: ${typeNote}`);
    chips.push({
      key: 'type',
      label: 'Type',
      expectedDisplay: expDisp,
      determinedDisplay: detDisp,
      compactText: `Type ${expDisp}${sep}${detDisp}`,
      state: typeState,
      tooltip: tt.join('\n'),
    });
  }

  // Path check
  const pathChk = checks.path;
  const expPath = String(pathChk?.expected ?? entry.path ?? entry.normalized_path ?? '').trim();
  const detPath = String(pathChk?.actual ?? '').trim();
  {
    let pathState: ValidationChipColorState = 'unverified';
    let pathCompactDet = '—';
    let pathNote = '';
    if (pathChk) {
      if (pathChk.matched === false) {
        pathState = 'fail';
        pathCompactDet = 'mismatch';
        pathNote = 'Determined OCR file path does not match expected path.';
      } else if (expPath && detPath && expPath !== detPath) {
        pathState = 'warning';
        pathCompactDet = 'case Δ';
        pathNote = 'Case or separator OCR drift detected (matched case-insensitively).';
      } else {
        pathState = 'pass';
        pathCompactDet = 'exact';
      }
    } else if (isInProgressScan) {
      pathState = 'unverified';
      pathCompactDet = '…';
      pathNote = 'Path check completes when file END marker is scanned.';
    } else {
      pathState = 'unverified';
      pathCompactDet = '—';
      pathNote = 'Pending OCR scan / verification.';
    }
    const tt = [
      `File Path — ${statusStateLabel(pathState)}`,
      `Expected: ${expPath || '—'}`,
      `Determined: ${detPath || 'Not yet determined'}`,
    ];
    if (pathNote) tt.push(`Note: ${pathNote}`);
    chips.push({
      key: 'path',
      label: 'Path',
      expectedDisplay: expPath || '—',
      determinedDisplay: detPath || '—',
      compactText: `Path ${pathCompactDet}`,
      state: pathState,
      tooltip: tt.join('\n'),
    });
  }

  // Markers pairing check
  {
    let mState: ValidationChipColorState = 'unverified';
    let mDet = '0/2';
    let mNote = 'Pending scan of CODESCAN_FILE_START / END markers.';
    if (entry.markers_paired) {
      mState = 'pass';
      mDet = '2/2';
      mNote = 'Both CODESCAN_FILE_START and CODESCAN_FILE_END markers verified & paired.';
    } else if (entry.start_marker_detected) {
      mState = 'warning';
      mDet = '1/2';
      mNote = 'CODESCAN_FILE_START detected; awaiting paired CODESCAN_FILE_END marker.';
    } else if (entry.scanned || hasChecks) {
      mState = 'fail';
      mDet = '0/2';
      mNote = 'Range scanned, but CODESCAN_FILE_START / END markers were missing or malformed.';
    }
    const frameCount = Array.isArray(entry.source_frame_ids) ? entry.source_frame_ids.length : 0;
    const tt = [
      `Boundary Markers — ${statusStateLabel(mState)}`,
      `Expected: 2/2 (START + END paired)`,
      `Determined: ${mDet}${frameCount > 0 ? ` across ${frameCount} frame(s)` : ''}`,
      `Note: ${mNote}`,
    ];
    if (frameCount > 0) {
      tt.push(`Source Frames: ${(entry.source_frame_ids || []).slice(0, 4).join(', ')}${frameCount > 4 ? ` (+${frameCount - 4} more)` : ''}`);
    }
    chips.push({
      key: 'markers',
      label: 'Tags',
      expectedDisplay: '2/2',
      determinedDisplay: mDet,
      compactText: `Tags ${mDet}`,
      state: mState,
      tooltip: tt.join('\n'),
    });
  }

  // Background Swarm Checks: File # (`code_scan_index.#`), Directory (`directoryStructure[].path`),
  // Name (`files[].name`), and Recreated Sandbox File verification (`sandbox`)
  const fnumChk = checks.file_number;
  if (fnumChk) {
    const fState: ValidationChipColorState = fnumChk.matched ? 'pass' : 'fail';
    chips.push({
      key: 'file_number',
      label: '#',
      expectedDisplay: `${fnumChk.expected}`,
      determinedDisplay: `${fnumChk.actual}`,
      compactText: `#${fnumChk.expected}${fnumChk.matched ? '/' : '≠'}${fnumChk.actual}`,
      state: fState,
      tooltip: `code_scan_index.# — ${statusStateLabel(fState)}\nExpected: #${fnumChk.expected}\nDetermined: #${fnumChk.actual}`,
    });
  }
  const dirChk = checks.dir_path;
  if (dirChk) {
    const dState: ValidationChipColorState = dirChk.matched ? 'pass' : 'fail';
    chips.push({
      key: 'dir_path',
      label: 'Dir',
      expectedDisplay: String(dirChk.expected || '—'),
      determinedDisplay: String(dirChk.actual || '—'),
      compactText: `Dir ${dState === 'pass' ? '✔' : '≠'}`,
      state: dState,
      tooltip: `directoryStructure.path — ${statusStateLabel(dState)}\nExpected: ${dirChk.expected}\nDetermined: ${dirChk.actual}`,
    });
  }
  const nameChk = checks.name;
  if (nameChk) {
    const nState: ValidationChipColorState = nameChk.matched ? 'pass' : 'fail';
    chips.push({
      key: 'name',
      label: 'Name',
      expectedDisplay: String(nameChk.expected || '—'),
      determinedDisplay: String(nameChk.actual || '—'),
      compactText: `Name ${nState === 'pass' ? '✔' : '≠'}`,
      state: nState,
      tooltip: `files[].name — ${statusStateLabel(nState)}\nExpected: ${nameChk.expected}\nDetermined: ${nameChk.actual}`,
    });
  }
  const sbxChk = checks.sandbox;
  if (sbxChk || entry.swarm_stats) {
    const sbxOk = sbxChk ? Boolean(sbxChk.matched) : Boolean(entry.swarm_stats?.sandbox_matched);
    const sState: ValidationChipColorState = sbxOk ? 'pass' : (entry.swarm_stats?.sandbox_exists ? 'fail' : 'unverified');
    const expStr = String(sbxChk?.expected ?? `${entry.lines || 0}L/${entry.size || 0}B`);
    const detStr = String(
      sbxChk?.actual ??
      (entry.swarm_stats?.sandbox_exists
        ? `${entry.swarm_stats.sandbox_lines}L/${entry.swarm_stats.sandbox_bytes}B`
        : 'missing')
    );
    chips.push({
      key: 'sandbox',
      label: 'SBX',
      expectedDisplay: expStr,
      determinedDisplay: detStr,
      compactText: `SBX ${sState === 'pass' ? '✔' : sState === 'fail' ? '≠' : '—'}`,
      state: sState,
      tooltip: [
        `Sandbox Recreated File — ${statusStateLabel(sState)}`,
        `Expected (_map.md): ${expStr}`,
        `Recreated Sandbox: ${detStr}`,
        entry.swarm_stats?.sandbox_path ? `Path: ${entry.swarm_stats.sandbox_path}` : '',
      ].filter(Boolean).join('\n'),
    });
  }

  // Other issue / P0 or directory range alignment warning chip (Orange) when present
  const p0Issues = [
    ...(entry.p0_mismatch_reasons || []),
    ...(entry.dir_range_aligned === false ? ['Directory structure line range misaligned with index'] : []),
    ...(entry.p0_verification_status === 'partial' ? [`P0 verification partial (${entry.p0_match_pct ?? '<100'}%)`] : []),
  ];
  if (p0Issues.length > 0) {
    const uniqueP0 = Array.from(new Set(p0Issues));
    chips.push({
      key: 'other_issue',
      label: 'Issue',
      expectedDisplay: '100% aligned',
      determinedDisplay: `${uniqueP0.length} warn`,
      compactText: `Warn ${uniqueP0.length}`,
      state: 'warning',
      tooltip: [
        `Other Validation Issue — ${statusStateLabel('warning')}`,
        `Expected: Aligned P0 map & directory structure`,
        `Determined: ${uniqueP0.join('; ')}`,
      ].join('\n'),
    });
  }

  return chips;
}

function extractDisplayDirPath(entry: CodescanIndexEntry): string {
  const explicitDir = String(entry.dir_path || '').trim();
  if (explicitDir && explicitDir !== '.' && explicitDir.toLowerCase() !== 'root') {
    return normalizeRelPath(explicitDir).replace(/\/+$/, '');
  }
  const norm = normalizeRelPath(entry.normalized_path || entry.path).replace(/^[a-zA-Z]:\//, '');
  const lastSlash = norm.lastIndexOf('/');
  return lastSlash > 0 ? norm.slice(0, lastSlash) : '';
}

const JSON_EXTS = new Set(['.json', '.jsonc']);
const DB_EXTS = new Set(['.sql', '.ddl', '.db', '.sqlite', '.prisma']);
const CONFIG_EXTS = new Set(['.yaml', '.yml', '.xml', '.toml', '.ini', '.env', '.config', '.csproj', '.sln', '.properties', '.gradle']);
const CODE_EXTS = new Set(['.ts', '.tsx', '.js', '.jsx', '.mjs', '.cjs', '.py', '.java', '.kt', '.cs', '.go', '.rs', '.css', '.scss', '.html', '.sh', '.ps1']);
const DOC_EXTS = new Set(['.md', '.txt', '.rst', '.log']);

function renderFileTypeIcon(shortName: string, typeExt?: string) {
  const lowerName = (shortName || '').toLowerCase();
  const ext = (typeExt || (lowerName.includes('.') ? `.${lowerName.split('.').pop()}` : '')).toLowerCase();

  if (JSON_EXTS.has(ext)) return <Braces size={13} color="#34d399" style={{ flexShrink: 0 }} />;
  if (DB_EXTS.has(ext)) return <Database size={13} color="#eab308" style={{ flexShrink: 0 }} />;
  if (CONFIG_EXTS.has(ext) || lowerName.includes('config') || lowerName.includes('service') || lowerName.startsWith('dockerfile')) {
    return <Settings size={13} color="#f59e0b" style={{ flexShrink: 0 }} />;
  }
  if (CODE_EXTS.has(ext)) return <FileCode2 size={13} color="#38bdf8" style={{ flexShrink: 0 }} />;
  if (DOC_EXTS.has(ext)) return <FileText size={13} color="#a78bfa" style={{ flexShrink: 0 }} />;
  return <File size={13} color="#94a3b8" style={{ flexShrink: 0 }} />;
}

function buildEntryTooltip(
  entry: CodescanIndexEntry,
  resolvedStatus: string,
  attrChips: ValidationAttributeChip[]
): string {
  const lines: string[] = [
    entry.path || entry.normalized_path || entry.short_name,
    `File #${entry.file_number} | Lines L${entry.start_line}–L${entry.end_line} (${Number(entry.lines || 0).toLocaleString()} ln) | Size: ${Number(entry.size || 0).toLocaleString()} B`,
  ];
  if (entry.type || (entry.chars && entry.chars > 0)) {
    lines.push(
      `Type: ${entry.type || '—'}${entry.chars ? ` | Chars: ${entry.chars.toLocaleString()}` : ''}`
    );
  }
  const statusLabel =
    resolvedStatus === 'skipped'
      ? `SKIPPED (${entry.skip_reason || 'Flagged to skip — capture jumps to next file start'})`
      : resolvedStatus === 'matched'
      ? 'MATCHED (100% verified)'
      : resolvedStatus === 'partial'
      ? `PARTIAL MATCH (${entry.p0_match_pct ?? '<100'}%)`
      : resolvedStatus === 'mismatch' || resolvedStatus === 'error'
      ? 'MISMATCH / ERROR during verification'
      : entry.start_marker_detected && !entry.markers_paired
      ? 'IN PROGRESS (Start marker detected, awaiting END)'
      : 'PENDING (Unverified — hydrated from _map.md)';
  lines.push(`Status: ${statusLabel}`);
  if (
    entry.verification_status !== 'pending' &&
    entry.verification_status !== 'undetermined' &&
    entry.actual_start_line
  ) {
    lines.push(
      `OCR Actual: L${entry.actual_start_line ?? 0}–L${entry.actual_end_line ?? 0} | ${entry.actual_lines ?? 0} ln | ${(entry.actual_size ?? 0).toLocaleString()} B${entry.actual_chars ? ` | ${entry.actual_chars.toLocaleString()} ch` : ''}`
    );
  }
  const passCnt = attrChips.filter(c => c.state === 'pass').length;
  const failCnt = attrChips.filter(c => c.state === 'fail').length;
  const warnCnt = attrChips.filter(c => c.state === 'warning').length;
  const unvCnt = attrChips.filter(c => c.state === 'unverified').length;
  lines.push(`Checks: ${passCnt} pass, ${failCnt} fail, ${warnCnt} other issue, ${unvCnt} unverified`);
  const allReasons = [
    ...(entry.mismatch_reasons || []),
    ...(entry.p0_mismatch_reasons || []),
  ];
  if (allReasons.length > 0) {
    lines.push(`Details: ${Array.from(new Set(allReasons)).join('; ')}`);
  }
  lines.push('Click: expand validation details • Double-click: open in Analyzer & Sandbox IDE');
  return lines.join('\n');
}

export const PartCodescanFilesList: React.FC<PartCodescanFilesListProps> = ({
  entries,
  summary,
  partNumber,
  projectId,
  bundleId,
  isActivePart = false,
  isCapturingPart = false,
  activeCaptureLine = 0,
  activeCaptureFilePath = '',
  isVerifying = false,
  isLoadingValidation = false,
  onVerifyNow,
  onToggleSkipFile,
  directoryStructure,
  selectedFileKey,
  onSelectedFileKeyChange,
  onSelectFile,
  onOpenFileInAnalyzer,
}) => {
  const [filterQuery, setFilterQuery] = useState('');
  const [localSelectedKey, setLocalSelectedKey] = useState<string | null>(null);
  const capturingRowRef = useRef<HTMLDivElement | null>(null);
  const lastScrolledCaptureKeyRef = useRef<string>('');

  const activeSelection = selectedFileKey !== undefined ? selectedFileKey : localSelectedKey;
  const updateSelection = (nextKey: string | null) => {
    if (onSelectedFileKeyChange) {
      onSelectedFileKeyChange(nextKey);
    } else {
      setLocalSelectedKey(nextKey);
    }
  };

  // Synthesize entries from _map.md directoryStructure file_ranges if codescan_index hasn't populated yet
  const effectiveEntries: CodescanIndexEntry[] = useMemo(() => {
    if (entries && entries.length > 0) return entries;
    const dirFileRanges = Array.isArray(directoryStructure?.file_ranges) ? directoryStructure.file_ranges : [];
    return dirFileRanges.map((fr, idx) => ({
      file_number: idx + 1,
      path: fr.path || fr.short_name,
      normalized_path: fr.normalized_path || fr.path || fr.short_name,
      short_name: fr.short_name || fr.path,
      start_line: Number(fr.start_line || 0),
      end_line: Number(fr.end_line || 0),
      lines:
        fr.start_line > 0 && fr.end_line >= fr.start_line
          ? Math.max(0, fr.end_line - fr.start_line - 3)
          : 0,
      size: 0,
      verification_status: 'pending',
      p0_verification_status: 'undetermined' as P0VerificationStatus,
      index_populated: false,
      dir_structure_matched: true,
      dir_start_line: Number(fr.start_line || 0),
      dir_end_line: Number(fr.end_line || 0),
      source: 'bundle_map',
    }));
  }, [entries, directoryStructure]);

  const total =
    summary?.total && effectiveEntries.length === entries.length
      ? summary.total
      : effectiveEntries.length;

  const filteredEntries = useMemo(() => {
    const q = filterQuery.trim().toLowerCase();
    if (!q) return effectiveEntries;
    return effectiveEntries.filter(entry => {
      const hay = `${entry.short_name || ''} ${entry.dir_path || ''} ${entry.normalized_path || ''} ${entry.path || ''}`.toLowerCase();
      return hay.includes(q);
    });
  }, [effectiveEntries, filterQuery]);

  const statusCounts = useMemo(() => {
    let matched = 0;
    let partial = 0;
    let mismatch = 0;
    for (const e of effectiveEntries) {
      const s = resolveEntryChipStatus(e);
      if (s === 'matched') matched += 1;
      else if (s === 'partial') partial += 1;
      else if (s === 'mismatch' || s === 'error') mismatch += 1;
    }
    return {
      matched,
      partial,
      mismatch,
      pending: Math.max(0, effectiveEntries.length - matched - partial - mismatch),
    };
  }, [effectiveEntries]);

  const activeCaptureMatchKey = useMemo(() => {
    if (!isActivePart || effectiveEntries.length === 0) return '';
    const normTarget = normalizeRelPath(activeCaptureFilePath || '').toLowerCase();
    const ln = Number(activeCaptureLine || 0);

    // 1. Exact path match from live `active_codescan_file` / `active_file_marker`
    if (normTarget) {
      for (let i = 0; i < effectiveEntries.length; i += 1) {
        const e = effectiveEntries[i];
        const eNorm = normalizeRelPath(e.normalized_path || e.path || e.short_name || '').toLowerCase();
        if (eNorm && (eNorm === normTarget || eNorm.endsWith(`/${normTarget}`) || normTarget.endsWith(`/${eNorm}`))) {
          return `${projectId || 'part'}_${partNumber}_${(e.normalized_path || e.path || e.short_name || `f_${i}`).toLowerCase()}`;
        }
      }
    }

    // 2. `_map.md` line range `[start_line .. end_line]` match against live capture line
    if (ln > 0) {
      let nearestKey = '';
      for (let i = 0; i < effectiveEntries.length; i += 1) {
        const e = effectiveEntries[i];
        const sLn = Number(e.start_line || 0);
        const eLn = Number(e.end_line || 0);
        if (sLn <= 0) continue;
        const key = `${projectId || 'part'}_${partNumber}_${(e.normalized_path || e.path || e.short_name || `f_${i}`).toLowerCase()}`;
        const effLo = Math.max(1, sLn - 2);
        const effHi = eLn >= sLn ? eLn : sLn + Math.max(Number(e.lines || 0), 1);
        if (effLo <= ln && ln <= effHi) {
          return key;
        }
        if (sLn <= ln) nearestKey = key;
      }
      if (nearestKey) return nearestKey;
    }

    // 3. Single-file part fallback while actively capturing (e.g. Part 7 Postman collection)
    if (isCapturingPart && effectiveEntries.length === 1) {
      const e0 = effectiveEntries[0];
      return `${projectId || 'part'}_${partNumber}_${(e0.normalized_path || e0.path || e0.short_name || 'f_0').toLowerCase()}`;
    }
    return '';
  }, [isActivePart, isCapturingPart, activeCaptureFilePath, activeCaptureLine, effectiveEntries, projectId, partNumber]);

  useEffect(() => {
    if (!isCapturingPart || !activeCaptureMatchKey) return;
    if (lastScrolledCaptureKeyRef.current === activeCaptureMatchKey) return;
    lastScrolledCaptureKeyRef.current = activeCaptureMatchKey;
    try {
      capturingRowRef.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    } catch {}
  }, [isCapturingPart, activeCaptureMatchKey]);

  if (effectiveEntries.length === 0) {
    return (
      <div
        className="part-codescan-files-empty"
        data-testid={`part-codescan-files-empty-${partNumber}`}
        onClick={e => e.stopPropagation()}
      >
        <span>No mapped files loaded yet for Part {partNumber}. Run Bundle &amp; Map Detect.</span>
        {projectId && onVerifyNow && (
          <button
            type="button"
            className="part-codescan-verify-btn"
            onClick={e => onVerifyNow(projectId, e)}
            disabled={isVerifying}
            title="Verify part file markers against _map.md code_scan_index"
          >
            <RefreshCw size={10} className={isVerifying ? 'spin' : ''} />
            <span>Verify</span>
          </button>
        )}
      </div>
    );
  }

  return (
    <div
      className="part-files-tree-branch"
      data-testid={`part-codescan-files-list-${partNumber}`}
      onClick={e => e.stopPropagation()}
    >
      {/* Sleek Filter Input matching reference UI */}
      <div className="part-files-filter-row">
        <div className="part-files-filter-input-wrap">
          <Search size={12} className="part-files-filter-icon" />
          <input
            type="text"
            className="part-files-filter-input"
            data-testid={`part-files-filter-input-${partNumber}`}
            value={filterQuery}
            onChange={e => setFilterQuery(e.target.value)}
            placeholder={`Filter ${total.toLocaleString()} files ...`}
            aria-label={`Filter Part ${partNumber} files`}
          />
          {filterQuery && (
            <button
              type="button"
              className="part-files-filter-clear"
              onClick={() => setFilterQuery('')}
              title="Clear filter"
            >
              <X size={11} />
            </button>
          )}
        </div>
        {projectId && onVerifyNow && (statusCounts.matched > 0 || statusCounts.mismatch > 0 || statusCounts.partial > 0) && (
          <button
            type="button"
            className="part-codescan-verify-btn"
            data-testid={`part-codescan-verify-btn-${partNumber}`}
            onClick={e => onVerifyNow(projectId, e)}
            disabled={isVerifying}
            title={`Verify files (${statusCounts.matched} matched, ${statusCounts.mismatch} mismatch, ${statusCounts.pending} pending)`}
          >
            <RefreshCw size={10} className={isVerifying ? 'spin' : ''} />
          </button>
        )}
      </div>

      {/* Scrollable sleek file pills; single click expands selected chip slightly to show color-coded validation attribute chips */}
      <div className="part-codescan-files-scroll">
        {filteredEntries.length === 0 ? (
          <div className="part-files-filter-empty">
            No files matching "{filterQuery}"
          </div>
        ) : (
          filteredEntries.map((entry, idx) => {
            const status = resolveEntryChipStatus(entry);
            const isSkipped = status === 'skipped';
            const attrChips = buildValidationAttributeChips(entry, status);
            const tooltip = buildEntryTooltip(entry, status, attrChips);
            const stableNodeKey = `${projectId || 'part'}_${partNumber}_${(
              entry.normalized_path ||
              entry.path ||
              entry.short_name ||
              `f_${idx}`
            ).toLowerCase()}`;
            const isSelected = activeSelection === stableNodeKey;
            const isMatchedCurrentFile = Boolean(activeCaptureMatchKey && activeCaptureMatchKey === stableNodeKey);
            const isCapturingThisFile = Boolean(isCapturingPart && isMatchedCurrentFile && !isSkipped);
            const isPausedCurrentFile = Boolean(!isCapturingPart && isMatchedCurrentFile && !isSkipped);
            const shortName = entry.short_name || entry.normalized_path || entry.path;
            const dirPath = extractDisplayDirPath(entry);
            const isLargeFile = Number(entry.size || 0) >= 200_000 || Number(entry.chars || 0) >= 200_000;
            const displayReason =
              (entry.mismatch_reasons && entry.mismatch_reasons[0]) ||
              (entry.p0_mismatch_reasons && entry.p0_mismatch_reasons[0]) ||
              '';

            const passCnt = attrChips.filter(c => c.state === 'pass').length;
            const failCnt = attrChips.filter(c => c.state === 'fail').length;
            const warnCnt = attrChips.filter(c => c.state === 'warning').length;
            const unvCnt = attrChips.filter(c => c.state === 'unverified').length;
            const swarmStats = entry.swarm_stats;
            const isSwarmVerifying = String(entry.swarm_status || swarmStats?.status || '').toLowerCase() === 'verifying';
            const hasSwarmStats = Boolean(swarmStats && Number(swarmStats.compared || 0) > 0);
            const swarmAllMatched = Boolean(hasSwarmStats && Number(swarmStats?.mismatched || 0) === 0 && swarmStats?.map_accurate);

            const canToggleSkip = Boolean(onToggleSkipFile && (projectId || (bundleId && partNumber > 0)));
            const triggerSkipToggle = (e: React.MouseEvent) => {
              e.stopPropagation();
              if (!canToggleSkip || !onToggleSkipFile) return;
              onToggleSkipFile({
                projectId,
                bundleId,
                partNumber,
                entry,
                skipped: !isSkipped,
              });
            };

            return (
              <div
                key={stableNodeKey}
                ref={isCapturingThisFile ? capturingRowRef : undefined}
                className={`sidebar-map-file-row status-${status} ${isSelected ? 'selected expanded' : ''} ${isCapturingThisFile ? 'is-capturing' : ''} ${isPausedCurrentFile ? 'is-current-file' : ''}`}
                data-testid="codescan-file-chip"
                data-part-number={partNumber}
                data-file-number={entry.file_number}
                data-normalized-path={entry.normalized_path || entry.path}
                data-index-populated={entry.index_populated === false ? 'false' : 'true'}
                data-verification-status={status}
                data-capturing={isCapturingThisFile ? 'true' : 'false'}
                data-skipped={isSkipped ? 'true' : 'false'}
                data-expanded={isSelected ? 'true' : 'false'}
                data-full-path={entry.path}
                title={tooltip}
                onClick={(e) => {
                  e.stopPropagation();
                  // On single click: select & expand this chip (automatically collapsing all other file chips).
                  // Ignore the 2nd click of a double-click so the chip stays expanded seamlessly.
                  if (e.detail >= 2) {
                    updateSelection(stableNodeKey);
                    return;
                  }
                  updateSelection(stableNodeKey);
                  onSelectFile?.(entry, projectId, partNumber);
                }}
                onDoubleClick={(e) => {
                  e.stopPropagation();
                  updateSelection(stableNodeKey);
                  onOpenFileInAnalyzer?.(entry, projectId, partNumber);
                }}
              >
                <div className="sidebar-map-file-row-main">
                  {isCapturingThisFile && (
                    <span className="codescan-capturing-dot" title="Currently being captured" />
                  )}
                  {renderFileTypeIcon(shortName, entry.type)}
                  <span
                    className={`sidebar-map-file-name ${isSkipped ? 'is-skipped-text' : ''}`}
                    data-testid="codescan-file-name"
                    data-full-path={entry.path}
                    title={entry.path || entry.normalized_path || shortName}
                  >
                    {shortName}
                  </span>
                  {isCapturingThisFile && (
                    <span className="codescan-capturing-pill" data-testid="codescan-file-capturing-badge" title={`Actively capturing ${shortName}${activeCaptureLine > 0 ? ` at Line ${activeCaptureLine.toLocaleString()}` : ''}`}>
                      CAPTURING{activeCaptureLine > 0 ? ` · L${activeCaptureLine.toLocaleString()}` : ''}
                    </span>
                  )}
                  {isSkipped && (
                    <span className="codescan-skipped-pill" data-testid="codescan-file-skipped-badge" title={entry.skip_reason || 'Flagged to skip during capture'}>
                      SKIPPED
                    </span>
                  )}
                  {!isSkipped && isSwarmVerifying && (
                    <span
                      className="codescan-swarm-stat-pill is-verifying"
                      data-testid="codescan-swarm-stat-pill"
                      title="Background agent swarm verifying OCR, recreating sandbox file, and comparing _map.md attributes..."
                    >
                      SWARM…
                    </span>
                  )}
                  {!isSkipped && !isSwarmVerifying && hasSwarmStats && swarmStats && (
                    <span
                      className={`codescan-swarm-stat-pill ${swarmAllMatched ? 'is-matched' : 'is-mismatch'}`}
                      data-testid="codescan-swarm-stat-pill"
                      data-swarm-compared={swarmStats.compared}
                      data-swarm-matched={swarmStats.matched}
                      data-sandbox-matched={swarmStats.sandbox_matched ? 'true' : 'false'}
                      title={[
                        `File Swarm Verification: ${swarmStats.matched}/${swarmStats.compared} attributes matched (${swarmStats.accuracy_pct}%)`,
                        `Sandbox File: ${swarmStats.sandbox_exists ? `${swarmStats.sandbox_lines}L · ${swarmStats.sandbox_bytes} B (${swarmStats.sandbox_matched ? 'EXACT ✔' : 'DELTA'})` : 'Not created'}`,
                        `_map.md JSON Accuracy: ${swarmStats.map_accurate ? 'ACCURATE ✔' : 'DISCREPANCY'}`,
                      ].join('\n')}
                    >
                      {swarmStats.matched}/{swarmStats.compared}{swarmAllMatched ? '✓' : 'Δ'}{swarmStats.sandbox_matched ? '·SBX' : ''}
                    </span>
                  )}
                  {dirPath && !isCapturingThisFile && !isSkipped && !hasSwarmStats && !isSwarmVerifying && (
                    <span className="sidebar-map-file-dir" title={dirPath}>
                      {dirPath}
                    </span>
                  )}
                  <span className="sidebar-map-file-metrics" data-testid="codescan-file-metrics">
                    <span data-testid="codescan-attr-lines">
                      {Number(entry.lines || 0).toLocaleString()}L
                    </span>
                    <span data-testid="codescan-attr-size">
                      {formatBytesUltraCompact(Number(entry.size || 0))}
                    </span>
                    {canToggleSkip && (
                      <button
                        type="button"
                        className={`codescan-file-skip-btn ${isSkipped ? 'is-unskip' : ''} ${isCapturingThisFile || isSelected || isLargeFile || isSkipped ? 'always-visible' : ''}`}
                        data-testid="codescan-file-skip-btn"
                        data-skipped={isSkipped ? 'true' : 'false'}
                        onClick={triggerSkipToggle}
                        title={
                          isSkipped
                            ? `Unskip ${shortName} (restore to capture pipeline)`
                            : `Flag ${shortName} (L${entry.start_line}–L${entry.end_line}) to SKIP and jump to next file start`
                        }
                        aria-label={isSkipped ? `Unskip ${shortName}` : `Skip ${shortName}`}
                      >
                        {isSkipped ? <RotateCcw size={10} /> : <SkipForward size={10} />}
                      </button>
                    )}
                  </span>
                </div>

                {(status === 'mismatch' || status === 'error' || status === 'partial') && displayReason && (
                  <div className="codescan-file-mismatch-note" data-testid="codescan-file-mismatch-note">
                    {displayReason}
                  </div>
                )}

                {isSelected && (
                  <div
                    className="codescan-validation-details"
                    data-testid="codescan-validation-details"
                    onClick={e => e.stopPropagation()}
                  >
                    <div className="codescan-validation-header">
                      <span
                        className="codescan-validation-summary"
                        title={`Validation attribute breakdown: ${passCnt} pass, ${failCnt} fail, ${warnCnt} other issue, ${unvCnt} unverified`}
                      >
                        {isSkipped
                          ? `Skipped · L${entry.start_line}–L${entry.end_line} (capture jumps to next file)`
                          : isLoadingValidation || isVerifying
                          ? 'Loading validation…'
                          : hasSwarmStats && swarmStats
                          ? `Swarm ${swarmStats.matched}/${swarmStats.compared} (${swarmStats.accuracy_pct}%) · SBX ${swarmStats.sandbox_exists ? `${swarmStats.sandbox_lines}L/${formatBytesUltraCompact(swarmStats.sandbox_bytes)}` : '—'}`
                          : `Exp / Det · ${passCnt}✓${failCnt > 0 ? ` ${failCnt}✕` : ''}${warnCnt > 0 ? ` ${warnCnt}!` : ''}${unvCnt > 0 ? ` ${unvCnt}?` : ''}`}
                      </span>
                      <div style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
                        {canToggleSkip && (
                          <button
                            type="button"
                            className={`codescan-validation-skip-pill ${isSkipped ? 'is-unskip' : ''}`}
                            onClick={triggerSkipToggle}
                            title={isSkipped ? 'Restore file to capture pipeline' : 'Flag file to skip & jump to next file start'}
                          >
                            {isSkipped ? <><RotateCcw size={9} /><span>Unskip</span></> : <><SkipForward size={9} /><span>Skip file</span></>}
                          </button>
                        )}
                        <span
                          className="codescan-validation-ide-hint"
                          title="Double-click this file chip to switch to Analyzer & Sandbox IDE"
                        >
                          2× → IDE
                        </span>
                      </div>
                    </div>
                    <div className="codescan-validation-chips-row">
                      {attrChips.map(chip => (
                        <span
                          key={chip.key}
                          className={`codescan-attr-tiny-chip attr-chip-${chip.state}`}
                          data-testid="codescan-validation-chip"
                          data-attr-key={chip.key}
                          data-chip-state={chip.state}
                          title={chip.tooltip}
                        >
                          {chip.compactText}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
