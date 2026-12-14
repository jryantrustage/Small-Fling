import React from 'react';
import { CheckCircle2, AlertTriangle, Clock, RefreshCw } from 'lucide-react';
import type { CodescanIndexEntry, CodescanIndexSummary } from '../../types';

interface PartCodescanFilesListProps {
  entries: CodescanIndexEntry[];
  summary?: CodescanIndexSummary;
  partNumber: number;
  projectId?: string;
  isVerifying?: boolean;
  onVerifyNow?: (projectId: string, e: React.MouseEvent) => void;
}

function formatBytesCompact(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  return kb >= 100 ? `${kb.toFixed(0)} KB` : `${kb.toFixed(1)} KB`;
}

function buildEntryTooltip(entry: CodescanIndexEntry): string {
  const lines: string[] = [
    entry.path || entry.normalized_path || entry.short_name,
    `File #${entry.file_number} | Lines ${entry.start_line}–${entry.end_line} (${entry.lines.toLocaleString()} ln) | Size: ${entry.size.toLocaleString()} B`,
  ];
  if (entry.type || (entry.chars && entry.chars > 0)) {
    lines.push(
      `Marker: type=${entry.type || '—'} | chars=${entry.chars ? entry.chars.toLocaleString() : 'pending'}`
    );
  }
  const statusLabel =
    entry.verification_status === 'matched'
      ? 'MATCHED (VFS attributes verified)'
      : entry.verification_status === 'mismatch'
      ? 'MISMATCH (OCR differs from CODESCAN_INDEX / START marker)'
      : 'PENDING (Not yet scanned)';
  lines.push(`Status: ${statusLabel}`);
  if (entry.verification_status !== 'pending') {
    lines.push(
      `OCR Actual: L${entry.actual_start_line ?? 0}–${entry.actual_end_line ?? 0} | ${entry.actual_lines ?? 0} ln | ${(entry.actual_size ?? 0).toLocaleString()} B | ${(entry.actual_chars ?? 0).toLocaleString()} ch`
    );
  }
  if (entry.mismatch_reasons && entry.mismatch_reasons.length > 0) {
    lines.push(`Diffs: ${entry.mismatch_reasons.join('; ')}`);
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
}) => {
  const total = summary?.total ?? entries.length;
  const matched = summary?.matched ?? entries.filter(e => e.verification_status === 'matched').length;
  const mismatch = summary?.mismatch ?? entries.filter(e => e.verification_status === 'mismatch').length;
  const pending = summary?.pending ?? Math.max(0, total - matched - mismatch);

  if (!entries || entries.length === 0) {
    return (
      <div
        className="part-codescan-files-empty"
        data-testid={`part-codescan-files-empty-${partNumber}`}
        onClick={e => e.stopPropagation()}
      >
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
    );
  }

  return (
    <div
      className="part-codescan-files-drawer"
      data-testid={`part-codescan-files-list-${partNumber}`}
      onClick={e => e.stopPropagation()}
    >
      <div className="part-codescan-summary-bar">
        <div className="part-codescan-summary-counts">
          <span className="cs-sum-total">{total} files</span>
          <span className="cs-sum-matched" title="Matched VFS attributes">
            ✓ {matched}
          </span>
          {mismatch > 0 && (
            <span className="cs-sum-mismatch" title="Attribute mismatches">
              ✗ {mismatch}
            </span>
          )}
          <span className="cs-sum-pending" title="Not yet scanned">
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
        {entries.map(entry => {
          const status = entry.verification_status || 'pending';
          const tooltip = buildEntryTooltip(entry);
          const checks = entry.attribute_checks || {};
          const startBad = checks.start_line?.matched === false;
          const endBad = checks.end_line?.matched === false;
          const linesBad = checks.lines?.matched === false;
          const sizeBad = checks.size?.matched === false;
          const charsBad = checks.chars?.matched === false;
          const typeBad = checks.type?.matched === false;

          return (
            <div
              key={`${partNumber}_${entry.file_number}_${entry.normalized_path || entry.path}`}
              className={`codescan-file-chip status-${status}`}
              data-testid="codescan-file-chip"
              data-part-number={partNumber}
              data-file-number={entry.file_number}
              data-verification-status={status}
              data-full-path={entry.path}
              title={tooltip}
            >
              <div className="codescan-file-chip-header">
                <span
                  className="codescan-file-num-badge"
                  data-testid="codescan-attr-number"
                  title={`Page / File #${entry.file_number}`}
                >
                  #{entry.file_number}
                </span>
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
                  ) : status === 'mismatch' ? (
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
              </div>

              {status === 'mismatch' && entry.mismatch_reasons && entry.mismatch_reasons.length > 0 && (
                <div className="codescan-file-mismatch-note" data-testid="codescan-file-mismatch-note">
                  {entry.mismatch_reasons[0]}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};
