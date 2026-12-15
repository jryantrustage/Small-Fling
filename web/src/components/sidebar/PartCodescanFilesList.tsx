import React, { useState } from 'react';
import { CheckCircle2, AlertTriangle, Clock, RefreshCw, FileText, FolderTree, ChevronDown, ChevronRight } from 'lucide-react';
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
}

function formatBytesCompact(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  return kb >= 100 ? `${kb.toFixed(0)} KB` : `${kb.toFixed(1)} KB`;
}

export function normalizeChipStatus(raw?: string | null): 'pending' | 'undetermined' | 'matched' | 'partial' | 'mismatch' | 'error' {
  const s = String(raw || '').toLowerCase().trim();
  if (s === 'matched' || s === 'verified' || s === '100%') return 'matched';
  if (s === 'partial') return 'partial';
  if (s === 'mismatch') return 'mismatch';
  if (s === 'error' || s === 'failed' || s === 'wrong_part_mismatch') return 'error';
  if (s === 'undetermined') return 'undetermined';
  return 'pending';
}

export function resolveEntryChipStatus(entry: CodescanIndexEntry): 'pending' | 'undetermined' | 'matched' | 'partial' | 'mismatch' | 'error' {
  const vs = String(entry.verification_status || '').toLowerCase();
  if (vs === 'matched' || vs === 'partial' || vs === 'mismatch' || vs === 'error') {
    return vs as any;
  }
  if (entry.p0_verification_status) {
    return normalizeChipStatus(entry.p0_verification_status);
  }
  return 'pending';
}

function formatP0StatusLabel(status: string, matchPct?: number): string {
  if (status === 'matched') return '100% MATCH';
  if (status === 'partial') {
    return typeof matchPct === 'number' && matchPct > 0 && matchPct < 100
      ? `${matchPct.toFixed(0)}% PARTIAL`
      : '<100% PARTIAL';
  }
  if (status === 'error' || status === 'mismatch') return 'ERROR';
  return 'UNDETERMINED';
}

function formatSectionTag(sec: string): string {
  if (sec === 'bundle_map') return '_map.md';
  if (sec === 'header') return 'Header';
  if (sec === 'directory_structure') return 'DirTree';
  if (sec === 'codescan_index') return 'Index';
  return sec;
}

function buildEntryTooltip(entry: CodescanIndexEntry, resolvedStatus: string): string {
  const isSeedOnly = entry.index_populated === false;
  const lines: string[] = [
    entry.path || entry.normalized_path || entry.short_name,
    isSeedOnly
      ? `Directory Structure [L${entry.start_line}–L${entry.end_line}] (awaiting CODESCAN_INDEX attributes)`
      : `File #${entry.file_number} | Lines ${entry.start_line}–${entry.end_line} (${entry.lines.toLocaleString()} ln) | Size: ${entry.size.toLocaleString()} B`,
  ];
  if (entry.type || (entry.chars && entry.chars > 0)) {
    lines.push(
      `Marker: type=${entry.type || '—'} | chars=${entry.chars ? entry.chars.toLocaleString() : 'pending'}`
    );
  }
  const statusLabel =
    resolvedStatus === 'matched'
      ? 'MATCHED (100% verified)'
      : resolvedStatus === 'partial'
      ? `PARTIAL MATCH (${entry.p0_match_pct ?? '<100'}%)`
      : resolvedStatus === 'mismatch' || resolvedStatus === 'error'
      ? 'ERROR / MISMATCH during verification'
      : 'UNDETERMINED (Pending verification)';
  lines.push(`Status: ${statusLabel}`);
  if (entry.dir_start_line && entry.dir_end_line) {
    lines.push(`DirTree Range: [L${entry.dir_start_line}-L${entry.dir_end_line}]`);
  }
  if (entry.verification_status !== 'pending' && entry.verification_status !== 'undetermined' && entry.actual_start_line) {
    lines.push(
      `OCR Actual: L${entry.actual_start_line ?? 0}–${entry.actual_end_line ?? 0} | ${entry.actual_lines ?? 0} ln | ${(entry.actual_size ?? 0).toLocaleString()} B | ${(entry.actual_chars ?? 0).toLocaleString()} ch`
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
  totalParts,
  projectId,
  isVerifying = false,
  onVerifyNow,
  partHeader,
  directoryStructure,
  p0Verification,
  frameCount,
  partStats,
}) => {
  const [treeExpanded, setTreeExpanded] = useState(false);

  // If DirTree completed before CODESCAN_INDEX populated `entries`, synthesize unified DirTree-seeded nodes
  const dirFileRanges = Array.isArray(directoryStructure?.file_ranges) ? directoryStructure!.file_ranges! : [];
  const effectiveEntries: CodescanIndexEntry[] =
    entries && entries.length > 0
      ? entries
      : dirFileRanges.map((fr, idx) => ({
          file_number: idx + 1,
          path: fr.path || fr.short_name,
          normalized_path: fr.normalized_path || fr.path || fr.short_name,
          short_name: fr.short_name || fr.path,
          start_line: Number(fr.start_line || 0),
          end_line: Number(fr.end_line || 0),
          lines: fr.start_line > 0 && fr.end_line >= fr.start_line ? fr.end_line - fr.start_line + 1 : 0,
          size: 0,
          verification_status: 'pending',
          p0_verification_status: 'undetermined' as P0VerificationStatus,
          index_populated: false,
          dir_structure_matched: true,
          dir_start_line: Number(fr.start_line || 0),
          dir_end_line: Number(fr.end_line || 0),
          source: 'directory_structure',
        }));

  // Resolve Header chip info & 4-color status
  const hdrFiles = Number(partHeader?.files_in_part ?? partStats?.files_in_part ?? 0);
  const hdrTotalProjFiles = Number(partHeader?.total_project_files ?? partStats?.total_project_files ?? 0);
  const hdrSizeKb = Number(partHeader?.part_size_kb ?? partStats?.part_size_kb ?? 0);
  const hdrLines = Number(partHeader?.declared_lines ?? partStats?.declared_lines ?? 0);
  const hdrChars = Number(partHeader?.declared_chars ?? partStats?.declared_chars ?? 0);
  const hdrFramesSaved = Number(p0Verification?.map_frames_captured ?? p0Verification?.preamble_frames_saved ?? frameCount ?? 0);
  const hdrMapName = String(p0Verification?.map_file_name || partHeader?.map_file_name || directoryStructure?.map_file_name || '');
  const isFromBundleMap = Boolean(
    p0Verification?.source === 'bundle_map' || partHeader?.source === 'bundle_map' || directoryStructure?.source === 'bundle_map' || hdrMapName
  );
  const hdrSections = Array.isArray(p0Verification?.preamble_sections_captured)
    ? p0Verification!.preamble_sections_captured!
    : [];
  const hasHeaderChip = Boolean(
    p0Verification?.header_status ||
      partHeader?.header_verified ||
      partStats?.header_verified ||
      hdrFiles > 0 ||
      hdrLines > 0 ||
      hdrSizeKb > 0
  );
  const headerChipStatus = normalizeChipStatus(
    p0Verification?.header_status ||
      (partHeader?.metadata_complete || (hdrFiles > 0 && hdrLines > 0 && hdrSizeKb > 0 && hdrChars > 0)
        ? 'matched'
        : partHeader?.header_verified || partStats?.header_verified
        ? 'partial'
        : 'undetermined')
  );

  // Resolve Directory Tree chip info & 4-color status
  const dirCount = Number(directoryStructure?.file_count ?? dirFileRanges.length ?? 0);
  const dirRangedCount = Number(
    directoryStructure?.ranged_file_count ?? dirFileRanges.filter(r => r.has_line_range || r.start_line > 0).length
  );
  const hasDirTreeChip = Boolean(
    directoryStructure?.has_directory_structure ||
      dirCount > 0 ||
      p0Verification?.dir_tree_status ||
      directoryStructure?.raw_tree
  );
  const dirTreeChipStatus = normalizeChipStatus(
    p0Verification?.dir_tree_status || directoryStructure?.verification_status || 'undetermined'
  );
  const dirTreePreviewText =
    (directoryStructure?.raw_tree && directoryStructure.raw_tree.trim()) ||
    dirFileRanges
      .map(r => `${r.path || r.short_name}${r.start_line > 0 ? ` [L${r.start_line}-L${r.end_line}]` : ''}`)
      .join('\n');

  const resolvedStatuses = effectiveEntries.map(e => resolveEntryChipStatus(e));
  const total = summary?.total && effectiveEntries.length === entries.length ? summary.total : effectiveEntries.length;
  const matched = resolvedStatuses.filter(s => s === 'matched').length;
  const partial = resolvedStatuses.filter(s => s === 'partial').length;
  const mismatch = resolvedStatuses.filter(s => s === 'mismatch' || s === 'error').length;
  const pending = Math.max(0, total - matched - partial - mismatch);

  const renderP0SectionChips = () => {
    if (!hasHeaderChip && !hasDirTreeChip) return null;
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', marginBottom: '4px' }}>
        {hasHeaderChip && (
          <div
            className={`p0-section-chip status-${headerChipStatus}`}
            data-testid={`part-header-chip-${partNumber}`}
            data-verification-status={headerChipStatus}
          >
            <div className="p0-section-chip-head">
              <span className="p0-section-chip-title">
                <FileText size={10} />
                <span>
                  Header Details (Part {partNumber}
                  {totalParts ? `/${totalParts}` : ''})
                </span>
              </span>
              <span className="p0-section-status-pill">
                {formatP0StatusLabel(headerChipStatus, p0Verification?.header_match_pct)}
              </span>
            </div>
            <div className="p0-section-attrs">
              {hdrFiles > 0 && <span className="codescan-attr-pill">Files: {hdrFiles}</span>}
              {hdrTotalProjFiles > 0 && <span className="codescan-attr-pill">Proj: {hdrTotalProjFiles}</span>}
              {hdrSizeKb > 0 && <span className="codescan-attr-pill">{hdrSizeKb.toFixed(1)} KB</span>}
              {hdrLines > 0 && <span className="codescan-attr-pill">{hdrLines.toLocaleString()} ln</span>}
              {hdrChars > 0 && <span className="codescan-attr-pill">{hdrChars.toLocaleString()} ch</span>}
              {(hdrFramesSaved > 0 || isFromBundleMap) && (
                <span
                  className="codescan-attr-pill"
                  title={isFromBundleMap ? `Hydrated in one pass from ${hdrMapName || '_map.md'}` : 'Saved unique P0 preamble frames'}
                >
                  {hdrFramesSaved > 0 ? `${hdrFramesSaved}F` : ''}
                  {hdrFramesSaved > 0 && hdrSections.length > 0 ? ' · ' : ''}
                  {hdrSections.length > 0 ? hdrSections.map(formatSectionTag).join('·') : (isFromBundleMap ? '_map.md' : '')}
                </span>
              )}
            </div>
          </div>
        )}

        {hasDirTreeChip && (
          <div
            className={`p0-section-chip status-${dirTreeChipStatus}`}
            data-testid={`part-dirtree-chip-${partNumber}`}
            data-verification-status={dirTreeChipStatus}
          >
            <div className="p0-section-chip-head">
              <span className="p0-section-chip-title">
                <FolderTree size={10} />
                <span>
                  Directory Tree ({dirCount}f{dirRangedCount > 0 ? ` · ${dirRangedCount} [L-L]` : ''})
                </span>
              </span>
              <div style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                {dirTreePreviewText && (
                  <button
                    type="button"
                    className="p0-dirtree-toggle-btn"
                    onClick={e => {
                      e.stopPropagation();
                      setTreeExpanded(prev => !prev);
                    }}
                    title={treeExpanded ? 'Hide Directory Tree' : 'Show Directory Tree'}
                  >
                    {treeExpanded ? <ChevronDown size={9} /> : <ChevronRight size={9} />}
                    <span>Tree</span>
                  </button>
                )}
                <span className="p0-section-status-pill">
                  {formatP0StatusLabel(dirTreeChipStatus, p0Verification?.dir_tree_match_pct ?? directoryStructure?.match_pct)}
                </span>
              </div>
            </div>
            {treeExpanded && dirTreePreviewText && (
              <pre className="p0-dirtree-preview" data-testid={`part-dirtree-preview-${partNumber}`}>
                {dirTreePreviewText}
              </pre>
            )}
          </div>
        )}
      </div>
    );
  };

  if (effectiveEntries.length === 0) {
    return (
      <div
        className="part-codescan-files-empty"
        data-testid={`part-codescan-files-empty-${partNumber}`}
        onClick={e => e.stopPropagation()}
        style={hasHeaderChip || hasDirTreeChip ? { flexDirection: 'column', alignItems: 'stretch', gap: '5px' } : undefined}
      >
        {renderP0SectionChips()}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px' }}>
          <span>No CODESCAN_INDEX entries scanned yet for Part {partNumber}.</span>
          {projectId && onVerifyNow && (
            <button
              type="button"
              className="part-codescan-verify-btn"
              onClick={e => onVerifyNow(projectId, e)}
              disabled={isVerifying}
              title="Scan document lines for CODESCAN_INDEX & verify VFS attributes"
            >
              <RefreshCw size={10} className={isVerifying ? 'spin' : ''} />
              <span>Scan</span>
            </button>
          )}
        </div>
      </div>
    );
  }

  return (
    <div
      className="part-codescan-files-drawer"
      data-testid={`part-codescan-files-list-${partNumber}`}
      onClick={e => e.stopPropagation()}
    >
      {renderP0SectionChips()}

      <div className="part-codescan-summary-bar">
        <div className="part-codescan-summary-counts">
          <span className="cs-sum-total">{total} files</span>
          <span className="cs-sum-matched" title="100% Matched">
            ✓ {matched}
          </span>
          {partial > 0 && (
            <span className="cs-sum-partial" title="Partial match (<100%)">
              ◐ {partial}
            </span>
          )}
          {mismatch > 0 && (
            <span className="cs-sum-mismatch" title="Verification error / mismatch">
              ✗ {mismatch}
            </span>
          )}
          <span className="cs-sum-pending" title="Undetermined / pending">
            ○ {pending}
          </span>
        </div>
        {projectId && onVerifyNow && (
          <button
            type="button"
            className="part-codescan-verify-btn"
            data-testid={`part-codescan-verify-btn-${partNumber}`}
            onClick={e => onVerifyNow(projectId, e)}
            disabled={isVerifying}
            title="Re-verify OCR'd VFS file attributes against CODESCAN_INDEX & CODESCAN_FILE_START markers"
          >
            <RefreshCw size={9} className={isVerifying ? 'spin' : ''} />
            <span>Verify</span>
          </button>
        )}
      </div>

      <div className="part-codescan-files-scroll">
        {effectiveEntries.map((entry, idx) => {
          const status = resolveEntryChipStatus(entry);
          const isSeedOnly = entry.index_populated === false;
          const tooltip = buildEntryTooltip(entry, status);
          const checks = entry.attribute_checks || {};
          const startBad = checks.start_line?.matched === false;
          const endBad = checks.end_line?.matched === false;
          const linesBad = checks.lines?.matched === false;
          const sizeBad = checks.size?.matched === false;
          const charsBad = checks.chars?.matched === false;
          const typeBad = checks.type?.matched === false;
          const stableNodeKey = `${partNumber}_${(entry.normalized_path || entry.path || entry.short_name || `f_${idx}`).toLowerCase()}`;
          const displayReason =
            (entry.mismatch_reasons && entry.mismatch_reasons[0]) ||
            (entry.p0_mismatch_reasons && entry.p0_mismatch_reasons[0]) ||
            '';

          return (
            <div
              key={stableNodeKey}
              className={`codescan-file-chip status-${status}`}
              data-testid="codescan-file-chip"
              data-part-number={partNumber}
              data-file-number={entry.file_number}
              data-normalized-path={entry.normalized_path || entry.path}
              data-index-populated={isSeedOnly ? 'false' : 'true'}
              data-verification-status={status}
              data-full-path={entry.path}
              title={tooltip}
            >
              <div className="codescan-file-chip-header">
                {!isSeedOnly ? (
                  <span
                    className="codescan-file-num-badge"
                    data-testid="codescan-attr-number"
                    title={`Page / File #${entry.file_number}`}
                  >
                    #{entry.file_number}
                  </span>
                ) : (
                  <span
                    className="codescan-attr-pill attr-dirtree-seed"
                    data-testid="codescan-dirtree-seed-badge"
                    title="Seeded from Directory Structure — awaiting CODESCAN_INDEX attributes"
                  >
                    DirTree
                  </span>
                )}
                <span
                  className="codescan-file-short-name"
                  data-testid="codescan-file-name"
                  data-full-path={entry.path}
                  title={entry.path || entry.normalized_path || entry.short_name}
                >
                  {entry.short_name || entry.normalized_path || entry.path}
                </span>
                <span className="codescan-file-status-icon" title={status.toUpperCase()}>
                  {status === 'matched' ? (
                    <CheckCircle2 size={11} />
                  ) : status === 'mismatch' || status === 'error' || status === 'partial' ? (
                    <AlertTriangle size={11} />
                  ) : (
                    <Clock size={10} />
                  )}
                </span>
              </div>

              <div className="codescan-file-attrs-row">
                <span
                  className={`codescan-attr-pill ${startBad ? 'attr-mismatch' : ''}`}
                  data-testid="codescan-attr-startline"
                  title={
                    startBad
                      ? `Start Line mismatch: expected L${entry.start_line}, actual L${entry.actual_start_line ?? 0}`
                      : `Start Line: ${entry.start_line}`
                  }
                >
                  S:{entry.start_line}
                </span>
                <span
                  className={`codescan-attr-pill ${endBad ? 'attr-mismatch' : ''}`}
                  data-testid="codescan-attr-endline"
                  title={
                    endBad
                      ? `End Line mismatch: expected L${entry.end_line}, actual L${entry.actual_end_line ?? 0}`
                      : `End Line: ${entry.end_line}`
                  }
                >
                  E:{entry.end_line}
                </span>
                {!isSeedOnly && (
                  <>
                    <span
                      className={`codescan-attr-pill ${linesBad ? 'attr-mismatch' : ''}`}
                      data-testid="codescan-attr-lines"
                      title={
                        linesBad
                          ? `Lines mismatch: expected ${entry.lines}, actual ${entry.actual_lines ?? 0}`
                          : `Lines: ${entry.lines.toLocaleString()}`
                      }
                    >
                      {entry.lines.toLocaleString()} ln
                    </span>
                    <span
                      className={`codescan-attr-pill ${sizeBad ? 'attr-mismatch' : ''}`}
                      data-testid="codescan-attr-size"
                      title={
                        sizeBad
                          ? `Size mismatch: expected ${entry.size.toLocaleString()} B, actual ${(entry.actual_size ?? 0).toLocaleString()} B`
                          : `Size: ${entry.size.toLocaleString()} bytes`
                      }
                    >
                      {formatBytesCompact(entry.size)}
                    </span>
                  </>
                )}
                {entry.type && (
                  <span
                    className={`codescan-attr-pill attr-type ${typeBad ? 'attr-mismatch' : ''}`}
                    data-testid="codescan-attr-type"
                    title={`File Type: ${entry.type}`}
                  >
                    {entry.type}
                  </span>
                )}
                {Boolean(entry.chars && entry.chars > 0) && (
                  <span
                    className={`codescan-attr-pill attr-chars ${charsBad ? 'attr-mismatch' : ''}`}
                    data-testid="codescan-attr-chars"
                    title={
                      charsBad
                        ? `Chars mismatch: expected ${(entry.chars ?? 0).toLocaleString()}, actual ${(entry.actual_chars ?? 0).toLocaleString()}`
                        : `Chars: ${(entry.chars ?? 0).toLocaleString()}`
                    }
                  >
                    {(entry.chars ?? 0).toLocaleString()} ch
                  </span>
                )}
                {status === 'partial' && typeof entry.p0_match_pct === 'number' && entry.p0_match_pct > 0 && entry.p0_match_pct < 100 && (
                  <span className="codescan-attr-pill attr-pct" data-testid="codescan-attr-match-pct">
                    {entry.p0_match_pct.toFixed(0)}%
                  </span>
                )}
              </div>

              {(status === 'mismatch' || status === 'error' || status === 'partial') && displayReason && (
                <div className="codescan-file-mismatch-note" data-testid="codescan-file-mismatch-note">
                  {displayReason}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};
