import React, { useMemo, useState } from 'react';
import {
  Braces,
  Database,
  File,
  FileCode2,
  FileText,
  RefreshCw,
  Search,
  Settings,
  X,
} from 'lucide-react';
import type {
  CodescanIndexEntry,
  CodescanIndexSummary,
  DirectoryStructureData,
  P0PartVerificationData,
  P0VerificationStatus,
} from '../../types';

export interface PartHeaderStats {
  files_in_part?: number;
  total_project_files?: number;
  part_size_kb?: number;
  declared_lines?: number;
  declared_chars?: number;
  file_name?: string;
  header_verified?: boolean;
}

interface PartCodescanFilesListProps {
  entries: CodescanIndexEntry[];
  summary?: CodescanIndexSummary;
  partNumber: number;
  totalParts?: number;
  projectId?: string;
  isVerifying?: boolean;
  onVerifyNow?: (projectId: string, e: React.MouseEvent) => void;
  partHeader?: Record<string, any> | null;
  directoryStructure?: DirectoryStructureData | null;
  p0Verification?: P0PartVerificationData | null;
  frameCount?: number;
  partStats?: PartHeaderStats;
  selectedFileKey?: string | null;
  onSelectFile?: (entry: CodescanIndexEntry) => void;
}

export function formatBytesUltraCompact(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0B';
  if (bytes < 1024) return `${Math.round(bytes)}B`;
  const kb = bytes / 1024;
  if (kb < 1024) {
    return kb >= 10 ? `${Math.round(kb)}K` : `${Math.max(1, Math.round(kb))}K`;
  }
  const mb = kb / 1024;
  return `${mb.toFixed(1)}M`;
}

export function normalizeChipStatus(
  raw?: string | null
): 'pending' | 'undetermined' | 'matched' | 'partial' | 'mismatch' | 'error' {
  const s = String(raw || '').toLowerCase().trim();
  if (s === 'matched' || s === 'verified' || s === '100%') return 'matched';
  if (s === 'partial') return 'partial';
  if (s === 'mismatch') return 'mismatch';
  if (s === 'error' || s === 'failed' || s === 'wrong_part_mismatch') return 'error';
  if (s === 'undetermined') return 'undetermined';
  return 'pending';
}

export function resolveEntryChipStatus(
  entry: CodescanIndexEntry
): 'pending' | 'undetermined' | 'matched' | 'partial' | 'mismatch' | 'error' {
  const vs = String(entry.verification_status || '').toLowerCase();
  if (vs === 'matched' || vs === 'partial' || vs === 'mismatch' || vs === 'error') {
    return vs as 'matched' | 'partial' | 'mismatch' | 'error';
  }
  if (entry.p0_verification_status) {
    return normalizeChipStatus(entry.p0_verification_status);
  }
  return 'pending';
}

function extractDisplayDirPath(entry: CodescanIndexEntry): string {
  const explicitDir = String(entry.dir_path || '').trim();
  if (explicitDir && explicitDir !== '.' && explicitDir.toLowerCase() !== 'root') {
    return explicitDir.replace(/\\/g, '/').replace(/^\/+|\/+$/g, '');
  }
  const norm = String(entry.normalized_path || entry.path || '')
    .replace(/\\/g, '/')
    .replace(/^[a-zA-Z]:\//, '')
    .replace(/^\/+/, '');
  const lastSlash = norm.lastIndexOf('/');
  if (lastSlash > 0) {
    return norm.slice(0, lastSlash);
  }
  return '';
}

function renderFileTypeIcon(shortName: string, typeExt?: string) {
  const lowerName = (shortName || '').toLowerCase();
  const ext = (typeExt || (lowerName.includes('.') ? `.${lowerName.split('.').pop()}` : '')).toLowerCase();

  if (ext === '.json' || ext === '.jsonc') {
    return <Braces size={13} color="#34d399" style={{ flexShrink: 0 }} />;
  }
  if (ext === '.sql' || ext === '.ddl' || ext === '.db' || ext === '.sqlite' || ext === '.prisma') {
    return <Database size={13} color="#eab308" style={{ flexShrink: 0 }} />;
  }
  if (
    ext === '.yaml' ||
    ext === '.yml' ||
    ext === '.xml' ||
    ext === '.toml' ||
    ext === '.ini' ||
    ext === '.env' ||
    ext === '.config' ||
    ext === '.csproj' ||
    ext === '.sln' ||
    ext === '.properties' ||
    ext === '.gradle' ||
    lowerName.includes('config') ||
    lowerName.includes('service') ||
    lowerName.startsWith('dockerfile')
  ) {
    return <Settings size={13} color="#f59e0b" style={{ flexShrink: 0 }} />;
  }
  if (
    ext === '.ts' ||
    ext === '.tsx' ||
    ext === '.js' ||
    ext === '.jsx' ||
    ext === '.mjs' ||
    ext === '.cjs' ||
    ext === '.py' ||
    ext === '.java' ||
    ext === '.kt' ||
    ext === '.cs' ||
    ext === '.go' ||
    ext === '.rs' ||
    ext === '.css' ||
    ext === '.scss' ||
    ext === '.html' ||
    ext === '.sh' ||
    ext === '.ps1'
  ) {
    return <FileCode2 size={13} color="#38bdf8" style={{ flexShrink: 0 }} />;
  }
  if (ext === '.md' || ext === '.txt' || ext === '.rst' || ext === '.log') {
    return <FileText size={13} color="#a78bfa" style={{ flexShrink: 0 }} />;
  }
  return <File size={13} color="#94a3b8" style={{ flexShrink: 0 }} />;
}

function buildEntryTooltip(entry: CodescanIndexEntry, resolvedStatus: string): string {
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
    resolvedStatus === 'matched'
      ? 'MATCHED (100% verified)'
      : resolvedStatus === 'partial'
      ? `PARTIAL MATCH (${entry.p0_match_pct ?? '<100'}%)`
      : resolvedStatus === 'mismatch' || resolvedStatus === 'error'
      ? 'MISMATCH / ERROR during verification'
      : 'PENDING (Hydrated from _map.md)';
  lines.push(`Status: ${statusLabel}`);
  if (
    entry.verification_status !== 'pending' &&
    entry.verification_status !== 'undetermined' &&
    entry.actual_start_line
  ) {
    lines.push(
      `OCR Actual: L${entry.actual_start_line ?? 0}–L${entry.actual_end_line ?? 0} | ${entry.actual_lines ?? 0} ln | ${(entry.actual_size ?? 0).toLocaleString()} B`
    );
  }
  const allReasons = [
    ...(entry.mismatch_reasons || []),
    ...(entry.p0_mismatch_reasons || []),
  ];
  if (allReasons.length > 0) {
    lines.push(`Details: ${Array.from(new Set(allReasons)).join('; ')}`);
  }
  return lines.join('\n');
}

export const PartCodescanFilesList: React.FC<PartCodescanFilesListProps> = ({
  entries,
  summary,
  partNumber,
  projectId,
  isVerifying = false,
  onVerifyNow,
  directoryStructure,
  selectedFileKey,
  onSelectFile,
}) => {
  const [filterQuery, setFilterQuery] = useState('');
  const [localSelectedKey, setLocalSelectedKey] = useState<string | null>(null);

  // Synthesize entries from _map.md directoryStructure file_ranges if codescan_index hasn't populated yet
  const dirFileRanges = Array.isArray(directoryStructure?.file_ranges) ? directoryStructure!.file_ranges! : [];
  const effectiveEntries: CodescanIndexEntry[] = useMemo(() => {
    if (entries && entries.length > 0) return entries;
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
  }, [entries, dirFileRanges]);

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

  const activeSelection = selectedFileKey ?? localSelectedKey;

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

      {/* Scrollable sleek single-row file pills */}
      <div className="part-codescan-files-scroll">
        {filteredEntries.length === 0 ? (
          <div className="part-files-filter-empty">
            No files matching "{filterQuery}"
          </div>
        ) : (
          filteredEntries.map((entry, idx) => {
            const status = resolveEntryChipStatus(entry);
            const tooltip = buildEntryTooltip(entry, status);
            const stableNodeKey = `${partNumber}_${(
              entry.normalized_path ||
              entry.path ||
              entry.short_name ||
              `f_${idx}`
            ).toLowerCase()}`;
            const isSelected = activeSelection === stableNodeKey;
            const shortName = entry.short_name || entry.normalized_path || entry.path;
            const dirPath = extractDisplayDirPath(entry);
            const displayReason =
              (entry.mismatch_reasons && entry.mismatch_reasons[0]) ||
              (entry.p0_mismatch_reasons && entry.p0_mismatch_reasons[0]) ||
              '';

            return (
              <div
                key={stableNodeKey}
                className={`sidebar-map-file-row status-${status} ${isSelected ? 'selected' : ''}`}
                data-testid="codescan-file-chip"
                data-part-number={partNumber}
                data-file-number={entry.file_number}
                data-normalized-path={entry.normalized_path || entry.path}
                data-index-populated={entry.index_populated === false ? 'false' : 'true'}
                data-verification-status={status}
                data-full-path={entry.path}
                title={tooltip}
                onClick={() => {
                  setLocalSelectedKey(stableNodeKey);
                  onSelectFile?.(entry);
                }}
              >
                <div className="sidebar-map-file-row-main">
                  {renderFileTypeIcon(shortName, entry.type)}
                  <span
                    className="sidebar-map-file-name"
                    data-testid="codescan-file-name"
                    data-full-path={entry.path}
                    title={entry.path || entry.normalized_path || shortName}
                  >
                    {shortName}
                  </span>
                  {dirPath && (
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
                  </span>
                </div>

                {(status === 'mismatch' || status === 'error' || status === 'partial') && displayReason && (
                  <div className="codescan-file-mismatch-note" data-testid="codescan-file-mismatch-note">
                    {displayReason}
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
