import React from 'react';
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Code2,
  ExternalLink,
  FileCode,
  ScanLine,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import type { CodescanIndexEntry, FrameData } from '../../types';
import { buildFrameThumbnailUrl } from '../frames/LazyFrameCard';

export interface FileAuditSideSheetContentProps {
  apiBase: string;
  entry: CodescanIndexEntry;
  projectId?: string;
  partNumber?: number;
  frames: FrameData[];
  onOpenInAnalyzer: () => void;
  onInspectFrame: (frameId: string, lineNumber: number) => void;
}

export const FileAuditSideSheetContent: React.FC<FileAuditSideSheetContentProps> = ({
  apiBase,
  entry,
  partNumber,
  frames,
  onOpenInAnalyzer,
  onInspectFrame,
}) => {
  const swarm = (entry as any).swarm_stats || {};
  const attrChecks = entry.attribute_checks || {};
  const isMatched = entry.verification_status === 'matched';
  const filePath = entry.normalized_path || entry.path || entry.short_name || 'file';

  const coveringFrames = frames.filter((f) => {
    if (Array.isArray(entry.source_frame_ids) && entry.source_frame_ids.includes(f.frame_id)) return true;
    if (entry.start_line > 0 && entry.end_line >= entry.start_line) {
      return !(f.bottom_line < entry.start_line || f.top_line > entry.end_line);
    }
    return false;
  });

  const metricRows: Array<{ label: string; expected: string; actual: string; ok: boolean; delta?: string }> = [
    {
      label: 'Lines',
      expected: String(entry.lines || attrChecks.lines?.expected || 0),
      actual: String(entry.actual_lines ?? attrChecks.lines?.actual ?? 0),
      ok: Boolean(attrChecks.lines?.matched ?? (entry.lines > 0 && entry.actual_lines === entry.lines)),
      delta: attrChecks.lines?.delta ? `${attrChecks.lines.delta > 0 ? '+' : ''}${attrChecks.lines.delta}` : '0',
    },
    {
      label: 'Bytes',
      expected: `${(entry.size || attrChecks.size?.expected || 0).toLocaleString()} B`,
      actual: `${(entry.actual_size ?? attrChecks.size?.actual ?? 0).toLocaleString()} B`,
      ok: Boolean(attrChecks.size?.matched ?? isMatched),
      delta: attrChecks.size?.delta ? `${attrChecks.size.delta > 0 ? '+' : ''}${attrChecks.size.delta}B` : '0B',
    },
    {
      label: 'Chars',
      expected: `${(entry.chars || attrChecks.chars?.expected || 0).toLocaleString()}`,
      actual: `${(entry.actual_chars ?? attrChecks.chars?.actual ?? 0).toLocaleString()}`,
      ok: Boolean(attrChecks.chars?.matched ?? isMatched),
      delta: attrChecks.chars?.delta ? `${attrChecks.chars.delta > 0 ? '+' : ''}${attrChecks.chars.delta}` : '0',
    },
    {
      label: 'MD Span',
      expected: `L${entry.start_line || 0} → L${entry.end_line || 0}`,
      actual: `L${entry.actual_start_line || entry.start_line || 0} → L${entry.actual_end_line || entry.end_line || 0}`,
      ok: Boolean((attrChecks.start_line?.matched ?? true) && (attrChecks.end_line?.matched ?? true)),
    },
    {
      label: 'Markers',
      expected: 'START + END',
      actual: entry.markers_paired ? '2/2 Paired' : (entry.start_marker_detected ? '1/2 Unclosed' : '0/2 Missing'),
      ok: Boolean(entry.markers_paired),
    },
    {
      label: 'Sandbox VFS',
      expected: 'Materialized',
      actual: swarm.sandbox_exists ? `${swarm.sandbox_lines ?? entry.actual_lines ?? 0}L / ${swarm.sandbox_bytes ?? entry.actual_size ?? 0}B` : (isMatched ? 'Synced' : 'Pending'),
      ok: Boolean(swarm.sandbox_matched ?? swarm.sandbox_exists ?? isMatched),
    },
  ];

  return (
    <div className="file-audit-sheet" data-testid="file-audit-side-sheet">
      <div className={`file-audit-hero ${isMatched ? 'matched' : 'mismatch'}`}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          {isMatched ? <CheckCircle2 size={18} color="#34d399" /> : <AlertTriangle size={18} color="#f59e0b" />}
          <div style={{ minWidth: 0, flex: 1 }}>
            <div style={{ fontSize: '12.5px', fontWeight: 700, color: '#f8fafc', wordBreak: 'break-all' }}>
              {entry.file_number ? `#${entry.file_number} ` : ''}{filePath}
            </div>
            <div style={{ fontSize: '10.5px', color: '#94a3b8', marginTop: '2px' }}>
              {partNumber ? `Part ${partNumber} • ` : ''}
              {entry.type || 'source'} • {swarm.swarm_profile_label || 'Map-Driven OCR Specialist'}
            </div>
          </div>
          <span className={`file-audit-pill ${isMatched ? 'ok' : 'warn'}`}>
            {isMatched ? '100% VERIFIED' : String(entry.verification_status || 'PENDING').toUpperCase()}
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginTop: '10px', flexWrap: 'wrap' }}>
          <button
            type="button"
            className="btn btn-sm btn-primary"
            data-testid="file-audit-open-analyzer-btn"
            onClick={onOpenInAnalyzer}
            style={{ fontSize: '11px', padding: '4px 10px' }}
          >
            <Code2 size={12} />
            <span>Open in Analyzer &amp; Sandbox IDE</span>
          </button>
          {coveringFrames[0] && (
            <button
              type="button"
              className="btn btn-sm btn-outline"
              data-testid="file-audit-open-ocr-btn"
              onClick={() => onInspectFrame(coveringFrames[0].frame_id, entry.start_line || coveringFrames[0].top_line || 1)}
              style={{ fontSize: '11px', padding: '4px 10px', color: '#00ff9d', borderColor: 'rgba(0, 255, 157, 0.4)' }}
            >
              <ScanLine size={12} />
              <span>Inspect Source Image (L{entry.start_line || 1})</span>
            </button>
          )}
        </div>
      </div>

      <div className="file-audit-section">
        <div className="file-audit-section-title">
          <ShieldCheck size={13} color="#38bdf8" />
          <span>_map.md Attribute Verification Matrix</span>
          {typeof swarm.accuracy_pct === 'number' && (
            <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '10.5px', color: isMatched ? '#34d399' : '#fbbf24' }}>
              {swarm.accuracy_pct.toFixed(1)}% ({swarm.matched ?? 0}/{swarm.compared ?? 0})
            </span>
          )}
        </div>
        <div className="file-audit-grid">
          {metricRows.map((row) => (
            <div key={row.label} className={`file-audit-metric-card ${row.ok ? 'ok' : 'warn'}`}>
              <div className="file-audit-metric-label">
                <span>{row.label}</span>
                {row.delta && row.delta !== '0' && row.delta !== '0B' && (
                  <span style={{ color: '#f59e0b', fontFamily: 'var(--font-mono)' }}>{row.delta}</span>
                )}
              </div>
              <div className="file-audit-metric-actual">{row.actual}</div>
              <div className="file-audit-metric-expected">Map: {row.expected}</div>
            </div>
          ))}
        </div>
      </div>

      {(entry.mismatch_reasons && entry.mismatch_reasons.length > 0) && (
        <div className="file-audit-section">
          <div className="file-audit-section-title" style={{ color: '#fbbf24' }}>
            <AlertTriangle size={13} color="#f59e0b" />
            <span>Discrepancies Detected ({entry.mismatch_reasons.length})</span>
          </div>
          <ul className="file-audit-reasons-list">
            {entry.mismatch_reasons.map((reason, idx) => (
              <li key={idx}>{reason}</li>
            ))}
          </ul>
        </div>
      )}

      {typeof swarm.specialist_fixes === 'number' && swarm.specialist_fixes > 0 && (
        <div className="file-audit-section">
          <div className="file-audit-section-title">
            <Sparkles size={13} color="#a78bfa" />
            <span>Per-File-Type OCR Specialist Tuning</span>
          </div>
          <div style={{ fontSize: '11px', color: '#cbd5e1', lineHeight: 1.5 }}>
            Applied <strong>{swarm.specialist_fixes}</strong> deterministic / closed-loop image-verified repair(s) under profile{' '}
            <code style={{ color: '#c4b5fd' }}>{swarm.swarm_profile || 'default'}</code>.
            {swarm.syntax_valid === true && (
              <span style={{ color: '#34d399', marginLeft: '6px' }}>Syntax &amp; AST verified ✔</span>
            )}
          </div>
        </div>
      )}

      <div className="file-audit-section">
        <div className="file-audit-section-title">
          <Camera size={13} color="#00ff9d" />
          <span>Source Captured PNG Proof ({coveringFrames.length} frame{coveringFrames.length === 1 ? '' : 's'})</span>
        </div>
        {coveringFrames.length === 0 ? (
          <div style={{ fontSize: '11px', color: '#8b949e', padding: '10px', borderRadius: '6px', background: 'rgba(255,255,255,0.03)' }}>
            No covering source PNG frames found in memory for lines {entry.start_line}–{entry.end_line}.
          </div>
        ) : (
          <div className="file-audit-frames-grid">
            {coveringFrames.slice(0, 8).map((fr) => (
              <button
                key={fr.frame_id}
                type="button"
                className="file-audit-frame-card"
                onClick={() => onInspectFrame(fr.frame_id, Math.max(fr.top_line || 1, entry.start_line || 1))}
                title={`Click to inspect ${fr.frame_id} (Ln ${fr.top_line} → ${fr.bottom_line}) in OCR Line Inspector`}
              >
                <img
                  src={buildFrameThumbnailUrl(apiBase, fr.frame_id)}
                  alt={`Pg ${fr.page_index} Ln ${fr.top_line}-${fr.bottom_line}`}
                  loading="lazy"
                />
                <div className="file-audit-frame-meta">
                  <span>Pg {fr.page_index}</span>
                  <span>L{fr.top_line}→{fr.bottom_line}</span>
                  <ExternalLink size={10} />
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="file-audit-footer-note">
        <FileCode size={12} color="#64748b" />
        <span>Every reproduced file is verified against its `_map.md` JSON record, source PNG crops, and TypeScript/JSON AST validator.</span>
      </div>
    </div>
  );
};
