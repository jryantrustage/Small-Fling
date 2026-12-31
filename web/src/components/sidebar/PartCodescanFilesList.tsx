import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  Braces,
  Camera,
  ChevronDown,
  ChevronRight,
  Database,
  File,
  FileCode2,
  FileText,
  Folder,
  FolderOpen,
  Layers,
  RefreshCw,
  RotateCcw,
  RotateCw,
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
  FileValueTriageInfo,
  FrameData,
  P0PartVerificationData,
  P0VerificationStatus,
} from '../../types';
import { formatBytesCompact, normalizeRelPath } from '../../utils/formatters';
import { loadExplorerTreeState, saveExplorerTreeState } from '../../utils/workspaceStateStore';
import { FileCapturesTree } from './FileCapturesTree';
import type { PartFrameDrawerOpenPayload } from '../frames/PartFrameOcrSlideoutDrawer';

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
  partFileName?: string;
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
  // Consolidated nested Frames support (frames under each file + part-only frames under the part)
  apiBase?: string;
  partFrames?: FrameData[];
  isLoadingPartFrames?: boolean;
  onRequestPartFrames?: (projectId: string) => void;
  onOpenPartFrameDrawer?: (payload: PartFrameDrawerOpenPayload) => void;
  partFrameDrawerOpenProjectId?: string | null;
  partFrameDrawerOpenFrameId?: string | null;
  selectedFrameId?: string | null;
  reprocessingFrameId?: string | null;
  deletingFrameId?: string | null;
  sequentialRescanStatus?: {
    is_running: boolean;
    current_index: number;
    total_frames: number;
    status_message?: string;
  };
  onSelectFrame?: (frame: FrameData) => void;
  onDoubleClickFrame?: (frame: FrameData, e: React.MouseEvent) => void;
  onOpenFrameTrace?: (fid: string, e: React.MouseEvent) => void;
  onReprocessFrame?: (fid: string, e: React.MouseEvent) => void;
  onDeleteFrame?: (fid: string, e: React.MouseEvent) => void;
  onStartSequentialRescan?: () => void;
  onCancelSequentialRescan?: () => void;
  onOpenFramesReport?: () => void;
  onReprocessAllFailed?: () => void;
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

export function isEntryAutoSkippedMaster(entry: CodescanIndexEntry): boolean {
  const isSkipped = Boolean(entry.skipped || String(entry.verification_status || '').toLowerCase() === 'skipped');
  if (!isSkipped) return false;
  const cs = String(entry.change_status || '').toLowerCase();
  return Boolean(
    entry.auto_skipped_master ||
    cs === 'unchanged_master_match' ||
    cs === 'unchanged_skip' ||
    (entry.auto_skipped && Boolean(entry.master_file_id))
  );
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
    return normalizeRelPath(explicitDir).replace(/^\/+|\/+$/g, '');
  }
  const norm = normalizeRelPath(entry.normalized_path || entry.path).replace(/^[a-zA-Z]:\//, '').replace(/^\/+/, '');
  const lastSlash = norm.lastIndexOf('/');
  return lastSlash > 0 ? norm.slice(0, lastSlash) : '';
}

interface PartFolderTreeNode {
  name: string;
  fullPath: string;
  depth: number;
  folders: PartFolderTreeNode[];
  files: Array<{ entry: CodescanIndexEntry; idx: number }>;
  totalFiles: number;
  matchedCount: number;
  issueCount: number;
  hasCapturing: boolean;
}

function buildNestedPartFileTree(
  entries: CodescanIndexEntry[],
  opts: { projectId?: string; partNumber: number; activeCaptureMatchKey: string; isCapturingPart: boolean }
): { rootFiles: Array<{ entry: CodescanIndexEntry; idx: number }>; rootFolders: PartFolderTreeNode[] } {
  const rootFiles: Array<{ entry: CodescanIndexEntry; idx: number }> = [];
  const rootFolderMap = new Map<string, PartFolderTreeNode>();
  const rootFolders: PartFolderTreeNode[] = [];
  const folderChildrenMap = new WeakMap<PartFolderTreeNode, Map<string, PartFolderTreeNode>>();

  const getOrCreateFolder = (
    parentNode: PartFolderTreeNode | null,
    segment: string,
    fullPath: string,
    depth: number
  ): PartFolderTreeNode => {
    const bucket = parentNode ? folderChildrenMap.get(parentNode)! : rootFolderMap;
    const key = segment.toLowerCase();
    let existing = bucket.get(key);
    if (!existing) {
      existing = {
        name: segment,
        fullPath,
        depth,
        folders: [],
        files: [],
        totalFiles: 0,
        matchedCount: 0,
        issueCount: 0,
        hasCapturing: false,
      };
      bucket.set(key, existing);
      folderChildrenMap.set(existing, new Map());
      if (parentNode) parentNode.folders.push(existing);
      else rootFolders.push(existing);
    }
    return existing;
  };

  for (let idx = 0; idx < entries.length; idx += 1) {
    const entry = entries[idx];
    const dirPath = extractDisplayDirPath(entry);
    const segments = dirPath
      ? dirPath
          .split('/')
          .map((s) => s.trim())
          .filter((s) => Boolean(s) && s !== '.')
      : [];

    if (segments.length === 0) {
      rootFiles.push({ entry, idx });
      continue;
    }

    const status = resolveEntryChipStatus(entry);
    const stableKey = `${opts.projectId || 'part'}_${opts.partNumber}_${(
      entry.normalized_path ||
      entry.path ||
      entry.short_name ||
      `f_${idx}`
    ).toLowerCase()}`;
    const isCapturingThis = Boolean(
      opts.isCapturingPart && opts.activeCaptureMatchKey && opts.activeCaptureMatchKey === stableKey && status !== 'skipped'
    );

    let parent: PartFolderTreeNode | null = null;
    let runningPath = '';
    for (let d = 0; d < segments.length; d += 1) {
      const seg = segments[d];
      runningPath = runningPath ? `${runningPath}/${seg}` : seg;
      const folderNode = getOrCreateFolder(parent, seg, runningPath, d);
      folderNode.totalFiles += 1;
      if (status === 'matched') folderNode.matchedCount += 1;
      else if (status === 'mismatch' || status === 'error' || status === 'partial') folderNode.issueCount += 1;
      if (isCapturingThis) folderNode.hasCapturing = true;
      parent = folderNode;
    }
    if (parent) {
      parent.files.push({ entry, idx });
    }
  }

  return { rootFiles, rootFolders };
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
  const isAutoMaster = isEntryAutoSkippedMaster(entry);
  const statusLabel =
    resolvedStatus === 'skipped'
      ? isAutoMaster
        ? `MASTER ✔ AUTO-SKIPPED (${entry.skip_reason || 'Unchanged — reusing 100% verified master file'})`
        : `SKIPPED (${entry.skip_reason || 'Flagged to skip — capture jumps to next file start'})`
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

const BINARY_NON_TEXT_EXTS = new Set([
  '.png', '.jpg', '.jpeg', '.gif', '.webp', '.ico', '.bmp', '.woff', '.woff2', '.ttf', '.otf', '.eot',
  '.pdf', '.zip', '.gz', '.tar', '.7z', '.exe', '.dll', '.wasm', '.mp3', '.mp4', '.sqlite', '.db', '.jar',
]);
const LOCKFILE_NAMES = new Set([
  'package-lock.json', 'npm-shrinkwrap.json', 'yarn.lock', 'pnpm-lock.yaml', 'bun.lockb',
  'poetry.lock', 'pipfile.lock', 'uv.lock', 'cargo.lock', 'composer.lock', 'gemfile.lock', 'go.sum',
]);
const BUILD_DIR_SEGS = new Set([
  'dist', 'build', 'out', '.next', '.nuxt', 'coverage', '.cache', 'node_modules', 'storybook-static',
]);

function assessClientValueTriage(entry: CodescanIndexEntry, svgCountInPart: number): FileValueTriageInfo | null {
  if (entry.value_triage && entry.value_triage.should_alert) {
    return entry.value_triage;
  }
  if (entry.swarm_stats?.value_alert) {
    return {
      value_tier: (entry.swarm_stats.value_tier as FileValueTriageInfo['value_tier']) || 'low_value',
      should_alert: true,
      alert_category: entry.swarm_stats.value_alert_category || 'low_value',
      recommended_action: (entry.swarm_stats.value_recommended_action as FileValueTriageInfo['recommended_action']) || 'review',
      reason: entry.swarm_stats.value_alert_reason || 'Flagged by File Value Triage Agent',
      swarm_profile: entry.swarm_stats.swarm_profile,
      swarm_profile_label: entry.swarm_stats.swarm_profile_label,
    };
  }
  const normP = normalizeRelPath(entry.normalized_path || entry.path || entry.short_name || '');
  const pLow = normP.toLowerCase();
  const nameLow = (normP.split('/').pop() || entry.short_name || '').toLowerCase();
  const ext = (entry.type || (nameLow.includes('.') ? `.${nameLow.split('.').pop()}` : '')).toLowerCase();
  const bytes = Number(entry.size || 0);
  const lines = Number(entry.lines || 0);
  const avgCpl = lines > 0 ? bytes / lines : bytes;
  const dirSegs = pLow.split('/').slice(0, -1);

  if (BINARY_NON_TEXT_EXTS.has(ext)) {
    return { value_tier: 'non_reproducible', should_alert: true, alert_category: 'binary_asset', severity: 'high', recommended_action: 'skip_recommended', reason: `Binary/media asset (${ext}) cannot be faithfully reproduced from OCR.` };
  }
  if (ext === '.map' || nameLow.endsWith('.js.map') || nameLow.endsWith('.css.map')) {
    return { value_tier: 'low_value', should_alert: true, alert_category: 'source_map', severity: 'high', recommended_action: 'skip_recommended', reason: 'Generated source map — recreated automatically by build tooling.' };
  }
  if (LOCKFILE_NAMES.has(nameLow)) {
    return { value_tier: 'low_value', should_alert: true, alert_category: 'lockfile', severity: 'high', recommended_action: 'skip_recommended', reason: 'Auto-generated dependency lockfile — recreated by package manager.' };
  }
  if (dirSegs.some(seg => BUILD_DIR_SEGS.has(seg))) {
    return { value_tier: 'low_value', should_alert: true, alert_category: 'build_artifact', severity: 'high', recommended_action: 'skip_recommended', reason: 'Compiled/build output artifact — derived from source.' };
  }
  if (/\.(?:min|bundle|chunk)\.(?:js|mjs|cjs|css)$/i.test(nameLow) || (avgCpl >= 240 && bytes >= 3000)) {
    return { value_tier: 'low_value', should_alert: true, alert_category: 'minified_bundle', severity: 'high', recommended_action: 'skip_recommended', reason: `Minified/bundled file (avg ${Math.round(avgCpl)} chars/line) — heavy wrapping, low source value.` };
  }
  if (/(?:postman_collection|postman_environment|swagger|openapi)\.json$/i.test(pLow) || (ext === '.json' && bytes >= 80000 && dirSegs.some(s => s === 'docs' || s === 'postman'))) {
    return { value_tier: 'low_value', should_alert: true, alert_category: 'postman_or_api_dump', severity: 'high', recommended_action: 'skip_recommended', reason: 'Massive exported Postman/API JSON dump — high OCR cost, low code value.' };
  }
  if (ext === '.snap' || dirSegs.includes('__snapshots__')) {
    return { value_tier: 'low_value', should_alert: true, alert_category: 'test_snapshot', severity: 'medium', recommended_action: 'skip_recommended', reason: 'Auto-generated test snapshot — regenerated by test runner.' };
  }
  if (/(?:^|\/)(?:generated|__generated__|codegen)(?:\/|$)|\.(?:generated|gen|pb)\.[a-z0-9]+$/i.test(pLow)) {
    return { value_tier: 'low_value', should_alert: true, alert_category: 'generated_code', severity: bytes >= 20000 ? 'high' : 'medium', recommended_action: bytes >= 20000 ? 'skip_recommended' : 'review', reason: 'Auto-generated file — likely regenerable from source.' };
  }
  if (ext === '.svg' && (bytes >= 2048 || avgCpl >= 140 || svgCountInPart >= 10)) {
    return { value_tier: 'low_value', should_alert: true, alert_category: 'svg_icon_asset', severity: 'medium', recommended_action: bytes >= 4096 ? 'skip_recommended' : 'review', reason: 'SVG vector icon asset — path coordinate blobs have high wrap cost & low logic value.' };
  }
  if (ext === '.json' && (bytes >= 10000 || lines >= 200) && /(?:^|\/)(?:__mocks__|mocks?|fixtures?|responses|test[-_]?data)(?:\/|$)|(?:mock|fixture|stub|raw)[a-z0-9_.-]*\.json$/i.test(pLow)) {
    return { value_tier: 'low_value', should_alert: true, alert_category: 'large_mock_fixture', severity: bytes >= 50000 ? 'high' : 'medium', recommended_action: bytes >= 50000 ? 'skip_recommended' : 'review', reason: `Large static mock/fixture JSON (${formatBytesUltraCompact(bytes)}, ${lines}L) — review whether full reproduction is needed.` };
  }
  if (avgCpl >= 180 && bytes >= 2000) {
    return { value_tier: 'low_value', should_alert: true, alert_category: 'huge_single_line_wrap', severity: 'medium', recommended_action: 'review', reason: `Extreme line length (avg ${Math.round(avgCpl)} chars/line) causes multi-screen wrapping.` };
  }
  return null;
}

export const PartCodescanFilesList: React.FC<PartCodescanFilesListProps> = ({
  entries,
  summary,
  partNumber,
  projectId,
  bundleId,
  partFileName,
  isActivePart = false,
  isCapturingPart = false,
  activeCaptureLine = 0,
  activeCaptureFilePath = '',
  isVerifying = false,
  isLoadingValidation = false,
  onVerifyNow,
  onToggleSkipFile,
  directoryStructure,
  frameCount = 0,
  selectedFileKey,
  onSelectedFileKeyChange,
  onSelectFile,
  onOpenFileInAnalyzer,
  apiBase = '',
  partFrames = [],
  isLoadingPartFrames = false,
  onRequestPartFrames,
  onOpenPartFrameDrawer,
  partFrameDrawerOpenProjectId = null,
  partFrameDrawerOpenFrameId = null,
  selectedFrameId = null,
  reprocessingFrameId = null,
  deletingFrameId = null,
  sequentialRescanStatus,
  onSelectFrame,
  onDoubleClickFrame,
  onOpenFrameTrace,
  onReprocessFrame,
  onDeleteFrame,
  onStartSequentialRescan,
  onCancelSequentialRescan,
  onOpenFramesReport,
  onReprocessAllFailed,
}) => {
  const partScopeKey = `${projectId || bundleId || 'part'}_p${partNumber}`;
  const [filterQuery, setFilterQuery] = useState<string>(() => {
    try {
      return loadExplorerTreeState().partFileFilters[partScopeKey] || '';
    } catch {
      return '';
    }
  });
  const [localSelectedKey, setLocalSelectedKey] = useState<string | null>(null);
  const [triageExpanded, setTriageExpanded] = useState(false);
  const [partFramesExpanded, setPartFramesExpanded] = useState<boolean>(() => {
    try {
      return loadExplorerTreeState().expandedPartOnlyFramesKeys.includes(partScopeKey);
    } catch {
      return false;
    }
  });
  const [expandedFileFrameKeys, setExpandedFileFrameKeys] = useState<Set<string>>(() => {
    try {
      return new Set(loadExplorerTreeState().expandedFileFrameKeys);
    } catch {
      return new Set();
    }
  });
  const [collapsedFolderKeys, setCollapsedFolderKeys] = useState<Set<string>>(() => {
    try {
      return new Set(loadExplorerTreeState().collapsedPartFolderKeys);
    } catch {
      return new Set();
    }
  });
  const capturingRowRef = useRef<HTMLDivElement | null>(null);
  const lastScrolledCaptureKeyRef = useRef<string>('');

  // Re-sync per-part filter & part-only frames expansion if partScopeKey changes
  useEffect(() => {
    const saved = loadExplorerTreeState();
    setFilterQuery(saved.partFileFilters[partScopeKey] || '');
    setPartFramesExpanded(saved.expandedPartOnlyFramesKeys.includes(partScopeKey));
    setExpandedFileFrameKeys(new Set(saved.expandedFileFrameKeys));
    setCollapsedFolderKeys(new Set(saved.collapsedPartFolderKeys));
  }, [partScopeKey]);

  // Lazily load read-only frames for non-active expanded parts that have captured frames stored
  useEffect(() => {
    if (!projectId || isActivePart || !onRequestPartFrames) return;
    if (partFrames.length === 0 && Number(frameCount || 0) > 0) {
      onRequestPartFrames(projectId);
    }
  }, [projectId, isActivePart, frameCount, partFrames.length, onRequestPartFrames]);

  const toggleFolderCollapsed = (folderScopeKey: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setCollapsedFolderKeys((prev) => {
      const next = new Set(prev);
      const savedSet = new Set(loadExplorerTreeState().collapsedPartFolderKeys);
      if (next.has(folderScopeKey)) {
        next.delete(folderScopeKey);
        savedSet.delete(folderScopeKey);
      } else {
        next.add(folderScopeKey);
        savedSet.add(folderScopeKey);
      }
      saveExplorerTreeState({ collapsedPartFolderKeys: Array.from(savedSet) });
      return next;
    });
  };

  const updateFilterQuery = (nextQ: string) => {
    setFilterQuery(nextQ);
    const saved = loadExplorerTreeState();
    const nextFilters = { ...saved.partFileFilters };
    if (nextQ) nextFilters[partScopeKey] = nextQ;
    else delete nextFilters[partScopeKey];
    saveExplorerTreeState({ partFileFilters: nextFilters });
  };

  const togglePartFramesExpanded = () => {
    setPartFramesExpanded((prev) => {
      const nextVal = !prev;
      const saved = loadExplorerTreeState();
      const nextSet = new Set(saved.expandedPartOnlyFramesKeys);
      if (nextVal) nextSet.add(partScopeKey);
      else nextSet.delete(partScopeKey);
      saveExplorerTreeState({ expandedPartOnlyFramesKeys: Array.from(nextSet) });
      return nextVal;
    });
  };

  const toggleFileFramesExpanded = (key: string, e: React.MouseEvent) => {
    e.stopPropagation();
    const willOpen = !expandedFileFrameKeys.has(key);
    if (willOpen && projectId && !isActivePart && partFrames.length === 0 && onRequestPartFrames) {
      onRequestPartFrames(projectId);
    }
    setExpandedFileFrameKeys((prev) => {
      const next = new Set(prev);
      const savedSet = new Set(loadExplorerTreeState().expandedFileFrameKeys);
      if (next.has(key)) {
        next.delete(key);
        savedSet.delete(key);
      } else {
        next.add(key);
        savedSet.add(key);
      }
      saveExplorerTreeState({ expandedFileFrameKeys: Array.from(savedSet) });
      return next;
    });
  };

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

  const valueTriageAlerts = useMemo(() => {
    const svgCnt = effectiveEntries.filter(e =>
      String(e.type || e.short_name || '').toLowerCase().endsWith('.svg')
    ).length;
    const alerts: Array<{ entry: CodescanIndexEntry; triage: FileValueTriageInfo }> = [];
    for (const e of effectiveEntries) {
      const t = assessClientValueTriage(e, svgCnt);
      if (t && t.should_alert) {
        alerts.push({ entry: e, triage: t });
      }
    }
    const unskippedAlerts = alerts.filter(a => resolveEntryChipStatus(a.entry) !== 'skipped');
    const skipRec = unskippedAlerts.filter(a => a.triage.recommended_action === 'skip_recommended');
    const flaggedBytes = unskippedAlerts.reduce((acc, a) => acc + Number(a.entry.size || 0), 0);
    const flaggedLines = unskippedAlerts.reduce((acc, a) => acc + Number(a.entry.lines || 0), 0);
    return { all: alerts, unskipped: unskippedAlerts, skipRecommended: skipRec, flaggedBytes, flaggedLines };
  }, [effectiveEntries]);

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

  // Partition part frames into:
  //   1) frames covering each file's [start_line .. end_line] tags (nested under that file), and
  //   2) part-level frames NOT within any file begin..end tags (nested under the part like Low-Value Files).
  const { framesByFileKey, partOnlyFrames } = useMemo(() => {
    const byKey = new Map<string, FrameData[]>();
    const claimedIds = new Set<string>();
    const safeFrames = Array.isArray(partFrames) ? partFrames : [];
    if (safeFrames.length === 0) {
      return { framesByFileKey: byKey, partOnlyFrames: [] as FrameData[] };
    }

    for (let i = 0; i < effectiveEntries.length; i += 1) {
      const e = effectiveEntries[i];
      const key = `${projectId || 'part'}_${partNumber}_${(
        e.normalized_path ||
        e.path ||
        e.short_name ||
        `f_${i}`
      ).toLowerCase()}`;
      const explicitIds = new Set(Array.isArray(e.source_frame_ids) ? e.source_frame_ids : []);
      const sLn = Number(e.start_line || 0);
      const eLn = Number(e.end_line || 0);
      const matched: FrameData[] = [];
      for (const f of safeFrames) {
        const fTop = Number(f.top_line || 0);
        const fBot = Number(f.bottom_line || f.safe_bottom_line || 0);
        const overlapsFileTags =
          sLn > 0 && eLn >= sLn && fTop > 0 && fBot >= fTop && !(fBot < sLn || fTop > eLn);
        if (explicitIds.has(f.frame_id) || overlapsFileTags) {
          matched.push(f);
          claimedIds.add(f.frame_id);
        }
      }
      if (matched.length > 0) byKey.set(key, matched);
    }

    const partOnly = safeFrames.filter((f) => !claimedIds.has(f.frame_id));
    return { framesByFileKey: byKey, partOnlyFrames: partOnly };
  }, [effectiveEntries, partFrames, projectId, partNumber]);

  const handleSelectNestedFrame = (
    frame: FrameData,
    frameIndex: number,
    scopedFrames: FrameData[],
    fileEntry: CodescanIndexEntry | null
  ) => {
    if (onOpenPartFrameDrawer) {
      onOpenPartFrameDrawer({
        projectId,
        bundleId,
        partNumber,
        partFileName,
        fileEntry,
        frames: scopedFrames,
        frameIndex,
        frame,
      });
    }
    if (isActivePart) {
      onSelectFrame?.(frame);
    }
  };

  const activeHighlightFrameId =
    partFrameDrawerOpenProjectId && projectId && partFrameDrawerOpenProjectId === projectId
      ? partFrameDrawerOpenFrameId
      : isActivePart
      ? partFrameDrawerOpenFrameId || selectedFrameId
      : null;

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

  const nestedFileTree = useMemo(
    () =>
      buildNestedPartFileTree(filteredEntries, {
        projectId,
        partNumber,
        activeCaptureMatchKey,
        isCapturingPart,
      }),
    [filteredEntries, projectId, partNumber, activeCaptureMatchKey, isCapturingPart]
  );

  if (effectiveEntries.length === 0 && partOnlyFrames.length === 0) {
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

  const rescanPct = sequentialRescanStatus
    ? Math.round((sequentialRescanStatus.current_index / Math.max(1, sequentialRescanStatus.total_frames)) * 100)
    : 0;
  const hasFailedFrames = partFrames.some((f) => f.status && f.status.startsWith('error'));

  return (
    <div
      className="part-files-tree-branch"
      data-testid={`part-codescan-files-list-${partNumber}`}
      onClick={e => e.stopPropagation()}
    >
      {/* Compact Part-Level Frames Actions Bar when active part has captured frames */}
      {isActivePart && partFrames.length > 0 && (
        <div className="part-frames-mini-toolbar" data-testid={`part-frames-mini-toolbar-${partNumber}`}>
          <span className="part-frames-mini-count">
            <Camera size={10} color="#00ff9d" />
            <span>{partFrames.length} frames</span>
          </span>
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
            {onStartSequentialRescan && (
              <button
                type="button"
                className="part-frames-mini-btn emerald"
                disabled={Boolean(sequentialRescanStatus?.is_running)}
                onClick={onStartSequentialRescan}
                title="Sequentially rescan all captured frames with RapidOCR"
              >
                <Layers size={9} className={sequentialRescanStatus?.is_running ? 'spin' : ''} />
                <span>
                  {sequentialRescanStatus?.is_running
                    ? `${sequentialRescanStatus.current_index}/${sequentialRescanStatus.total_frames}`
                    : 'Rescan'}
                </span>
              </button>
            )}
            {sequentialRescanStatus?.is_running && onCancelSequentialRescan && (
              <button
                type="button"
                className="part-frames-mini-btn danger"
                onClick={onCancelSequentialRescan}
                title="Cancel sequential rescan"
              >
                <X size={9} />
              </button>
            )}
            {onOpenFramesReport && (
              <button
                type="button"
                className="part-frames-mini-btn"
                onClick={onOpenFramesReport}
                title="Open Captured Frames & Viewport Coverage Report"
              >
                <span>Report</span>
              </button>
            )}
            {hasFailedFrames && onReprocessAllFailed && (
              <button
                type="button"
                className="part-frames-mini-btn warn"
                onClick={onReprocessAllFailed}
                title="Retry failed OCR frames"
              >
                <RotateCw size={9} />
                <span>Retry</span>
              </button>
            )}
          </div>
        </div>
      )}

      {isActivePart && sequentialRescanStatus?.is_running && (
        <div className="part-rescan-progress-bar">
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '9.5px', color: '#00ff9d', fontWeight: 700 }}>
            <span>OCR {sequentialRescanStatus.current_index}/{sequentialRescanStatus.total_frames}</span>
            <span>{rescanPct}%</span>
          </div>
          <div style={{ width: '100%', height: '3px', background: '#21262d', borderRadius: '2px', overflow: 'hidden', marginTop: '3px' }}>
            <div style={{ width: `${rescanPct}%`, height: '100%', background: '#00ff9d', transition: 'width 0.25s ease' }} />
          </div>
        </div>
      )}

      {/* Sleek Filter Input matching reference UI */}
      {effectiveEntries.length > 0 && (
      <div className="part-files-filter-row">
        <div className="part-files-filter-input-wrap">
          <Search size={12} className="part-files-filter-icon" />
          <input
            type="text"
            className="part-files-filter-input"
            data-testid={`part-files-filter-input-${partNumber}`}
            value={filterQuery}
            onChange={e => updateFilterQuery(e.target.value)}
            placeholder={`Filter ${total.toLocaleString()} files ...`}
            aria-label={`Filter Part ${partNumber} files`}
          />
          {filterQuery && (
            <button
              type="button"
              className="part-files-filter-clear"
              onClick={() => updateFilterQuery('')}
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
      )}

      {/* Part-Level Frames (outside any file's begin/end tags) — nested under the part just like Low-Value Files */}
      {partOnlyFrames.length > 0 && (
        <div
          className="part-only-frames-banner"
          data-testid={`part-only-frames-banner-${partNumber}`}
        >
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6 }}>
            <button
              type="button"
              className="part-only-frames-toggle-btn"
              data-testid={`part-only-frames-toggle-${partNumber}`}
              onClick={togglePartFramesExpanded}
              title="Captured frames belonging to this part outside file begin/end markers (preamble, header, TOC, or unmapped ranges)"
            >
              {partFramesExpanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
              <Camera size={12} style={{ flexShrink: 0, color: '#38bdf8' }} />
              <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {partOnlyFrames.length} part frame{partOnlyFrames.length === 1 ? '' : 's'}
                {effectiveEntries.length > 0 ? ' (outside file tags)' : ''}
              </span>
            </button>
            <span className="part-only-frames-range-badge">
              L{partOnlyFrames[0].top_line || 0}–L{partOnlyFrames[partOnlyFrames.length - 1].bottom_line || 0}
            </span>
          </div>
          {partFramesExpanded && (
            <FileCapturesTree
              frames={partOnlyFrames}
              scopeKey={`part_${partNumber}`}
              fileNameLabel={partFileName || `Part ${partNumber}`}
              apiBase={apiBase}
              loading={isLoadingPartFrames}
              activeFrameId={activeHighlightFrameId}
              isDrawerOpenForScope={Boolean(partFrameDrawerOpenProjectId && partFrameDrawerOpenProjectId === projectId)}
              reprocessingFrameId={reprocessingFrameId}
              deletingFrameId={deletingFrameId}
              containerTestId={`part-only-frames-list-${partNumber}`}
              onSelectFrameForDrawer={(frame, idx, list) => handleSelectNestedFrame(frame, idx, list, null)}
              onDoubleClickFrame={onDoubleClickFrame}
              onOpenFrameTrace={onOpenFrameTrace}
              onReprocessFrame={onReprocessFrame}
              onDeleteFrame={onDeleteFrame}
            />
          )}
        </div>
      )}

      {/* Low-Value / Non-Reproducible Files Alert Banner (driven by `_map.md` Value Triage Agent) */}
      {valueTriageAlerts.unskipped.length > 0 && (
        <div
          data-testid={`part-value-triage-banner-${partNumber}`}
          style={{
            margin: '4px 6px 6px',
            padding: '6px 8px',
            borderRadius: 6,
            border: '1px solid rgba(245, 158, 11, 0.42)',
            background: 'rgba(245, 158, 11, 0.10)',
            fontSize: 11,
            color: '#fcd34d',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6 }}>
            <button
              type="button"
              onClick={() => setTriageExpanded(v => !v)}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 5,
                background: 'none',
                border: 'none',
                padding: 0,
                color: '#fcd34d',
                cursor: 'pointer',
                fontSize: 11,
                fontWeight: 600,
                textAlign: 'left',
                flex: 1,
                minWidth: 0,
              }}
              title="Click to inspect low-value or non-reproducible files detected from _map.md"
            >
              {triageExpanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
              <AlertTriangle size={12} style={{ flexShrink: 0, color: '#f59e0b' }} />
              <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {valueTriageAlerts.unskipped.length} low-value file{valueTriageAlerts.unskipped.length === 1 ? '' : 's'} ({formatBytesUltraCompact(valueTriageAlerts.flaggedBytes)} · {valueTriageAlerts.flaggedLines.toLocaleString()}L)
              </span>
            </button>
            {onToggleSkipFile && valueTriageAlerts.skipRecommended.length > 0 && (
              <button
                type="button"
                data-testid={`part-value-triage-skip-rec-${partNumber}`}
                onClick={() => {
                  for (const item of valueTriageAlerts.skipRecommended) {
                    onToggleSkipFile({
                      projectId,
                      bundleId,
                      partNumber,
                      entry: item.entry,
                      skipped: true,
                    });
                  }
                }}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 3,
                  background: 'rgba(245, 158, 11, 0.22)',
                  border: '1px solid rgba(245, 158, 11, 0.5)',
                  borderRadius: 4,
                  color: '#fef3c7',
                  fontSize: 10,
                  fontWeight: 600,
                  padding: '2px 6px',
                  cursor: 'pointer',
                  flexShrink: 0,
                }}
                title={`Skip ${valueTriageAlerts.skipRecommended.length} recommended low-value/non-reproducible file(s)`}
              >
                <SkipForward size={10} />
                <span>Skip {valueTriageAlerts.skipRecommended.length}</span>
              </button>
            )}
          </div>
          {triageExpanded && (
            <div style={{ marginTop: 6, display: 'flex', flexDirection: 'column', gap: 4 }}>
              {valueTriageAlerts.unskipped.slice(0, 12).map(({ entry: ae, triage: at }) => (
                <div
                  key={`triage_${ae.file_number}_${ae.path}`}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 6,
                    padding: '3px 5px',
                    borderRadius: 4,
                    background: 'rgba(15, 23, 42, 0.55)',
                    fontSize: 10,
                    color: '#e2e8f0',
                  }}
                  title={at.reason}
                >
                  <div style={{ minWidth: 0, flex: 1 }}>
                    <div style={{ fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', color: at.value_tier === 'non_reproducible' ? '#fca5a5' : '#fde68a' }}>
                      #{ae.file_number} {ae.short_name || ae.path} ({formatBytesUltraCompact(Number(ae.size || 0))})
                    </div>
                    <div style={{ fontSize: 9.5, color: '#94a3b8', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {(at.alert_category || 'low_value').replace(/_/g, ' ')} — {at.reason}
                    </div>
                  </div>
                  {onToggleSkipFile && (
                    <button
                      type="button"
                      onClick={() =>
                        onToggleSkipFile({
                          projectId,
                          bundleId,
                          partNumber,
                          entry: ae,
                          skipped: true,
                        })
                      }
                      style={{
                        background: 'rgba(245, 158, 11, 0.18)',
                        border: '1px solid rgba(245, 158, 11, 0.4)',
                        borderRadius: 4,
                        color: '#fde68a',
                        fontSize: 9.5,
                        padding: '1px 5px',
                        cursor: 'pointer',
                        flexShrink: 0,
                      }}
                      title="Skip this file during capture & OCR"
                    >
                      Skip
                    </button>
                  )}
                </div>
              ))}
              {valueTriageAlerts.unskipped.length > 12 && (
                <div style={{ fontSize: 9.5, color: '#94a3b8', textAlign: 'right' }}>
                  +{valueTriageAlerts.unskipped.length - 12} more flagged file(s)
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Scrollable hierarchical nested folder tree; single click expands selected file chip to show color-coded validation attribute chips */}
      <div className="part-codescan-files-scroll" data-testid={`part-folder-tree-${partNumber}`}>
        {filteredEntries.length === 0 ? (
          <div className="part-files-filter-empty">
            No files matching "{filterQuery}"
          </div>
        ) : (
          (() => {
            const renderFileRow = (entry: CodescanIndexEntry, idx: number) => {
              const status = resolveEntryChipStatus(entry);
              const isSkipped = status === 'skipped';
              const isAutoSkippedMaster = isEntryAutoSkippedMaster(entry);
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
              const shortName = entry.short_name || (entry.normalized_path || entry.path || '').split('/').pop() || entry.path;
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

              const fileFrames = framesByFileKey.get(stableNodeKey) || [];
              const fileFrameCount = fileFrames.length || (Array.isArray(entry.source_frame_ids) ? entry.source_frame_ids.length : 0);
              const isFileFramesOpen = expandedFileFrameKeys.has(stableNodeKey);
              const fileLineRangeLabel =
                Number(entry.start_line || 0) > 0 && Number(entry.end_line || 0) >= Number(entry.start_line || 0)
                  ? `L${entry.start_line}–L${entry.end_line}`
                  : undefined;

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
                  className={`sidebar-map-file-row status-${status} ${isAutoSkippedMaster ? 'is-master-skipped' : ''} ${isSelected ? 'selected expanded' : ''} ${isCapturingThisFile ? 'is-capturing' : ''} ${isPausedCurrentFile ? 'is-current-file' : ''}`}
                  data-testid="codescan-file-chip"
                  data-part-number={partNumber}
                  data-file-number={entry.file_number}
                  data-normalized-path={entry.normalized_path || entry.path}
                  data-index-populated={entry.index_populated === false ? 'false' : 'true'}
                  data-verification-status={status}
                  data-capturing={isCapturingThisFile ? 'true' : 'false'}
                  data-skipped={isSkipped ? 'true' : 'false'}
                  data-auto-skipped-master={isAutoSkippedMaster ? 'true' : 'false'}
                  data-expanded={isSelected ? 'true' : 'false'}
                  data-full-path={entry.path}
                  title={tooltip}
                  onClick={(e) => {
                    e.stopPropagation();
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
                      className={`sidebar-map-file-name ${isSkipped && !isAutoSkippedMaster ? 'is-skipped-text' : ''} ${isAutoSkippedMaster ? 'is-master-skipped-text' : ''}`}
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
                    {isSkipped && isAutoSkippedMaster && (
                      <span
                        className="codescan-master-skipped-pill"
                        data-testid="codescan-file-master-badge"
                        title={entry.skip_reason || 'Unchanged — reusing 100% verified master file'}
                      >
                        MASTER ✔
                      </span>
                    )}
                    {isSkipped && !isAutoSkippedMaster && (
                      <span className="codescan-skipped-pill" data-testid="codescan-file-skipped-badge" title={entry.skip_reason || 'Flagged to skip during capture'}>
                        SKIPPED
                      </span>
                    )}
                    <button
                      type="button"
                      className={`file-frames-nest-pill ${fileFrameCount > 0 ? 'has-frames' : 'empty'} ${isFileFramesOpen ? 'open' : ''}`}
                      data-testid="file-frames-toggle-btn"
                      data-file-number={entry.file_number}
                      data-frame-count={fileFrameCount}
                      aria-expanded={isFileFramesOpen}
                      style={{ marginLeft: 'auto' }}
                      onClick={(e) => toggleFileFramesExpanded(stableNodeKey, e)}
                      title={
                        isFileFramesOpen
                          ? `Collapse ${fileFrameCount} captured image(s) for ${shortName}`
                          : fileFrameCount > 0
                          ? `Expand ${fileFrameCount} captured image(s) covering ${shortName}${fileLineRangeLabel ? ` (${fileLineRangeLabel})` : ''}`
                          : `Inspect captured images for ${shortName}${fileLineRangeLabel ? ` (${fileLineRangeLabel})` : ''} (0 captured yet)`
                      }
                    >
                      {isFileFramesOpen ? <ChevronDown size={9} /> : <ChevronRight size={9} />}
                      <Camera size={9} />
                      <span>{fileFrameCount}</span>
                    </button>
                  </div>

                  <div className="sidebar-map-file-subrow">
                    <div className="sidebar-map-file-subrow-left">
                      <span className="sidebar-map-file-metrics" data-testid="codescan-file-metrics">
                        <span data-testid="codescan-attr-lines">
                          {Number(entry.lines || 0).toLocaleString()}L
                        </span>
                        <span data-testid="codescan-attr-size">
                          {formatBytesUltraCompact(Number(entry.size || 0))}
                        </span>
                      </span>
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
                    </div>
                    {canToggleSkip && (
                      <button
                        type="button"
                        className={`codescan-file-skip-btn ${isSkipped ? 'is-unskip' : ''} ${isCapturingThisFile || isSelected || isLargeFile || isSkipped ? 'always-visible' : ''}`}
                        data-testid="codescan-file-skip-btn"
                        data-skipped={isSkipped ? 'true' : 'false'}
                        onClick={triggerSkipToggle}
                        title={
                          isAutoSkippedMaster
                            ? `Force recapture ${shortName} (override Master ✔ auto-skip)`
                            : isSkipped
                            ? `Unskip ${shortName} (restore to capture pipeline)`
                            : `Flag ${shortName} (L${entry.start_line}–L${entry.end_line}) to SKIP and jump to next file start`
                        }
                        aria-label={isAutoSkippedMaster ? `Force recapture ${shortName}` : isSkipped ? `Unskip ${shortName}` : `Skip ${shortName}`}
                      >
                        {isSkipped ? <RotateCcw size={10} /> : <SkipForward size={10} />}
                      </button>
                    )}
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
                          {isAutoSkippedMaster
                            ? `Master ✔ Reused · L${entry.start_line}–L${entry.end_line} (auto-skipped; hydrated from master)`
                            : isSkipped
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
                              title={
                                isAutoSkippedMaster
                                  ? 'Force G3 to recapture this master-matched file'
                                  : isSkipped
                                  ? 'Restore file to capture pipeline'
                                  : 'Flag file to skip & jump to next file start'
                              }
                            >
                              {isAutoSkippedMaster ? (
                                <><RotateCcw size={9} /><span>Force Recapture</span></>
                              ) : isSkipped ? (
                                <><RotateCcw size={9} /><span>Unskip</span></>
                              ) : (
                                <><SkipForward size={9} /><span>Skip file</span></>
                              )}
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

                  {/* Nested Source Frames Navigator & List directly under this file (mirrors map.json) */}
                  {isFileFramesOpen && (
                    <FileCapturesTree
                      frames={fileFrames}
                      scopeKey={`file_${entry.file_number}`}
                      fileNameLabel={shortName}
                      lineRangeLabel={fileLineRangeLabel}
                      apiBase={apiBase}
                      loading={isLoadingPartFrames}
                      activeFrameId={activeHighlightFrameId}
                      isDrawerOpenForScope={Boolean(
                        partFrameDrawerOpenProjectId &&
                          projectId &&
                          partFrameDrawerOpenProjectId === projectId &&
                          fileFrames.some((ff) => ff.frame_id === partFrameDrawerOpenFrameId)
                      )}
                      reprocessingFrameId={reprocessingFrameId}
                      deletingFrameId={deletingFrameId}
                      containerTestId="file-nested-frames-list"
                      fileNumber={entry.file_number}
                      onSelectFrameForDrawer={(frame, fIdx, list) =>
                        handleSelectNestedFrame(frame, fIdx, list, entry)
                      }
                      onDoubleClickFrame={onDoubleClickFrame}
                      onOpenFrameTrace={onOpenFrameTrace}
                      onReprocessFrame={onReprocessFrame}
                      onDeleteFrame={onDeleteFrame}
                    />
                  )}
                </div>
              );
            };

            const renderFolderNode = (folder: PartFolderTreeNode): React.ReactNode => {
              const folderScopeKey = `${partScopeKey}::${folder.fullPath.toLowerCase()}`;
              const isExpanded = Boolean(filterQuery.trim()) || !collapsedFolderKeys.has(folderScopeKey);
              const healthState = folder.hasCapturing
                ? 'capturing'
                : folder.issueCount > 0
                ? 'issue'
                : folder.matchedCount > 0 && folder.matchedCount === folder.totalFiles
                ? 'matched'
                : 'pending';

              return (
                <div
                  key={folderScopeKey}
                  className={`part-folder-tree-group depth-${Math.min(folder.depth, 6)} ${isExpanded ? 'is-open' : 'is-collapsed'}`}
                  data-testid="codescan-folder-node"
                  data-folder-path={folder.fullPath}
                  data-depth={folder.depth}
                  data-expanded={isExpanded ? 'true' : 'false'}
                >
                  <button
                    type="button"
                    className={`part-folder-row health-${healthState}`}
                    data-testid="codescan-folder-toggle-btn"
                    data-folder-path={folder.fullPath}
                    aria-expanded={isExpanded}
                    onClick={(e) => toggleFolderCollapsed(folderScopeKey, e)}
                    title={`${folder.fullPath}/ (${folder.totalFiles} file${folder.totalFiles === 1 ? '' : 's'}${folder.matchedCount > 0 ? ` · ${folder.matchedCount} matched` : ''}${folder.issueCount > 0 ? ` · ${folder.issueCount} issue` : ''})`}
                  >
                    <span className="part-folder-chevron">
                      {isExpanded ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
                    </span>
                    {isExpanded ? (
                      <FolderOpen size={12} color="#f59e0b" style={{ flexShrink: 0 }} />
                    ) : (
                      <Folder size={12} color="#d97706" style={{ flexShrink: 0 }} />
                    )}
                    <span className="part-folder-name">{folder.name}</span>
                    <span className="part-folder-count">{folder.totalFiles}</span>
                    <span className={`part-folder-health-dot dot-${healthState}`} />
                  </button>

                  {isExpanded && (
                    <div className="part-folder-children" data-testid="codescan-folder-children">
                      {folder.folders.map((sub) => renderFolderNode(sub))}
                      {folder.files.map(({ entry, idx }) => renderFileRow(entry, idx))}
                    </div>
                  )}
                </div>
              );
            };

            return (
              <>
                {nestedFileTree.rootFolders.map((folder) => renderFolderNode(folder))}
                {nestedFileTree.rootFiles.map(({ entry, idx }) => renderFileRow(entry, idx))}
              </>
            );
          })()
        )}
      </div>
    </div>
  );
};
