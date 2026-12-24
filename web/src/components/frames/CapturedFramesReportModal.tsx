import React, { useState, useEffect, useCallback } from 'react';
import {
  Camera, Copy, Check, Download, AlertTriangle, CheckCircle2,
  RefreshCw, Eye, FileText
} from 'lucide-react';
import { Modal } from '../../ConfirmModal';

export interface CapturedFramesReportModalProps {
  isOpen: boolean;
  onClose: () => void;
  frames: any[];
  totalVerifiedLines: number;
}

export const CapturedFramesReportModal: React.FC<CapturedFramesReportModalProps> = ({
  isOpen,
  onClose,
  frames,
  totalVerifiedLines
}) => {
  const [reportMarkdown, setReportMarkdown] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);
  const [viewMode, setViewMode] = useState<'visual' | 'markdown'>('visual');

  const fetchReport = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch('/api/frames/page-report');
      if (res.ok) {
        const text = await res.text();
        setReportMarkdown(text);
      }
    } catch (e) {
      console.error('Failed to fetch page report:', e);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (isOpen) {
      fetchReport();
    }
  }, [isOpen, fetchReport]);

  if (!isOpen) return null;

  const sortedFrames = [...frames].sort((a, b) => 
    (a.page_index || 0) - (b.page_index || 0) || 
    (a.created_at || '').localeCompare(b.created_at || '') || 
    (a.top_line || 0) - (b.top_line || 0)
  );

  // Compute true uncovered gaps via merged interval coverage across ALL captured frames
  // (so surgical gap-fill frames appended out of order never show false gaps!)
  const coverageOrdered = [...frames]
    .filter((f) => (f.top_line || 0) > 0 && (f.bottom_line || f.top_line || 0) >= (f.top_line || 0))
    .sort((a, b) => (a.top_line || 0) - (b.top_line || 0) || (a.bottom_line || 0) - (b.bottom_line || 0));

  const detectedGaps: any[] = [];
  let covMaxBot = 0;
  let covPrevPage: number | null = null;
  for (const cf of coverageOrdered) {
    const tl = cf.top_line || 0;
    const bl = cf.bottom_line || tl;
    const pNum = cf.page_index || 0;
    if (covMaxBot > 0 && tl > covMaxBot + 1) {
      const gStart = covMaxBot + 1;
      const gEnd = tl - 1;
      detectedGaps.push({
        prevPage: covPrevPage ?? '?',
        page: pNum || '?',
        fromLine: gStart,
        toLine: gEnd,
        count: gEnd - gStart + 1,
      });
    }
    if (bl > covMaxBot) {
      covMaxBot = bl;
      covPrevPage = pNum || covPrevPage;
    }
  }

  const frameBreakdown: any[] = [];
  let prevBottom: number | null = null;

  sortedFrames.forEach((f, idx) => {
    const pNum = f.page_index || idx + 1;
    const top = f.top_line || 0;
    const bot = f.bottom_line || 0;
    const span = bot >= top && top > 0 ? bot - top + 1 : 0;
    const flags: string[] = [];
    const isGapFill = String(f.model_used || '').toLowerCase().includes('gap-fill');

    if (isGapFill) {
      flags.push('GAP-FILL ✔');
    } else if (prevBottom !== null) {
      if (top === prevBottom + 1) {
        flags.push('CONTINUOUS');
      } else if (top > prevBottom + 1) {
        const hasTrueGap = detectedGaps.some(
          (g) => g.fromLine <= top - 1 && g.toLine >= prevBottom! + 1
        );
        if (hasTrueGap) {
          const count = (top - 1) - (prevBottom + 1) + 1;
          flags.push(`GAP (${count} lines)`);
        } else {
          flags.push('GAP CLOSED ✔');
        }
      } else if (top <= prevBottom && top > 0) {
        const overlap = prevBottom - top + 1;
        flags.push(`OVERLAP (${overlap} lines)`);
      }
    } else {
      flags.push('START');
    }

    frameBreakdown.push({
      pageIndex: pNum,
      frameId: f.frame_id,
      topLine: top,
      bottomLine: bot,
      span,
      arrowCount: f.arrow_count || 0,
      flags,
      status: f.status || 'processed',
      createdAt: f.created_at
    });

    prevBottom = bot;
  });

  const handleCopy = async () => {
    if (!reportMarkdown) return;
    try {
      await navigator.clipboard.writeText(reportMarkdown);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (e) {
      console.error('Failed to copy report:', e);
    }
  };

  const handleDownload = () => {
    if (!reportMarkdown) return;
    const blob = new Blob([reportMarkdown], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `captured_frames_report_${new Date().toISOString().replace(/[:.]/g, '-')}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <Camera size={16} color="var(--color-primary)" />
          <span>Captured Frames &amp; Viewport Coverage Report</span>
        </div>
      }
      subtitle="Sequential viewport line coverage and frame-to-frame continuity diagnostics"
      maxWidth="860px"
      cancelText="Close"
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: '12px', color: 'var(--text-main)', fontSize: '12.5px' }}>
        {/* Compact Single-Row KPI Strip */}
        <div className="ui-kpi-strip">
          <div className="ui-kpi-item"><span className="ui-kpi-label">Frames</span><span className="ui-kpi-val accent-primary">{sortedFrames.length}</span></div>
          <div className="ui-kpi-item"><span className="ui-kpi-label">Span</span><span className="ui-kpi-val accent-cyan">{sortedFrames.length > 0 ? `Ln ${sortedFrames[0].top_line} → ${sortedFrames[sortedFrames.length - 1].bottom_line}` : 'None'}</span></div>
          <div className="ui-kpi-item"><span className="ui-kpi-label">Verified Lines</span><span className="ui-kpi-val">{totalVerifiedLines}</span></div>
          <div className="ui-kpi-item"><span className="ui-kpi-label">Frame Gaps</span><span className={`ui-kpi-val ${detectedGaps.length === 0 ? 'accent-primary' : 'accent-danger'}`}>{detectedGaps.length === 0 ? '0 (Continuous)' : `${detectedGaps.length} Gaps`}</span></div>
        </div>

        {/* View Mode & Export Toolbar */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderBottom: '1px solid var(--border-color)', paddingBottom: '8px', flexWrap: 'wrap', gap: '8px' }}>
          <div className="ui-segmented">
            <button type="button" className={`ui-segmented-btn ${viewMode === 'visual' ? 'active' : ''}`} onClick={() => setViewMode('visual')}>
              <Eye size={12} /><span>Interactive Table</span>
            </button>
            <button type="button" className={`ui-segmented-btn ${viewMode === 'markdown' ? 'active' : ''}`} onClick={() => setViewMode('markdown')}>
              <FileText size={12} /><span>Raw Markdown</span>
            </button>
          </div>
          <div style={{ display: 'flex', gap: '6px' }}>
            <button type="button" className="ui-icon-btn" onClick={fetchReport} disabled={loading} title="Refresh report data">
              <RefreshCw size={11} className={loading ? 'spin' : ''} /><span>Refresh</span>
            </button>
            <button type="button" className="ui-icon-btn" onClick={handleCopy}>
              {copied ? <Check size={11} color="var(--color-primary)" /> : <Copy size={11} />}<span>{copied ? 'Copied' : 'Copy MD'}</span>
            </button>
            <button type="button" className="ui-icon-btn" onClick={handleDownload}>
              <Download size={11} /><span>Download</span>
            </button>
          </div>
        </div>

        {/* Collapsible Detected Gaps Warning */}
        {detectedGaps.length > 0 && (
          <details className="ui-disclosure" style={{ borderColor: 'rgba(248, 113, 113, 0.35)' }}>
            <summary className="ui-disclosure-summary" style={{ color: '#fca5a5' }}>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
                <AlertTriangle size={13} />
                <span>Viewport Continuity Warning: {detectedGaps.length} Frame Gap(s)</span>
              </span>
              <span className="ui-pill ui-pill-danger">Expand details</span>
            </summary>
            <div className="ui-disclosure-body">
              <ul style={{ margin: '0 0 0 18px', padding: 0, color: 'var(--text-secondary)', fontSize: '11.5px', lineHeight: 1.5 }}>
                {detectedGaps.map((g, idx) => (
                  <li key={idx}>
                    Page {g.prevPage} &rarr; {g.page}: Missing Ln {g.fromLine} &rarr; {g.toLine} ({g.count} lines)
                  </li>
                ))}
              </ul>
            </div>
          </details>
        )}

        {/* Tab 1: Interactive Breakdown Table */}
        {viewMode === 'visual' && (
          <div style={{ maxHeight: '380px', overflow: 'auto', border: '1px solid var(--border-color)', borderRadius: '6px' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '12px' }}>
              <thead style={{ position: 'sticky', top: 0, zIndex: 2, background: 'var(--bg-card)' }}>
                <tr style={{ borderBottom: '1px solid var(--border-color)', color: 'var(--text-muted)' }}>
                  <th style={{ padding: '8px 12px' }}>Page</th>
                  <th style={{ padding: '8px 12px' }}>Viewport Bounds</th>
                  <th style={{ padding: '8px 12px' }}>Lines</th>
                  <th style={{ padding: '8px 12px' }}>Down Arrows</th>
                  <th style={{ padding: '8px 12px' }}>Continuity</th>
                  <th style={{ padding: '8px 12px' }}>Status</th>
                </tr>
              </thead>
              <tbody>
                {frameBreakdown.length === 0 ? (
                  <tr>
                    <td colSpan={6} style={{ padding: '24px', textAlign: 'center', color: 'var(--text-muted)' }}>
                      No captured frames available.
                    </td>
                  </tr>
                ) : (
                  frameBreakdown.map((row) => {
                    const isGap = row.flags.some((f: string) => f.startsWith('GAP'));
                    const isContinuous = row.flags.includes('CONTINUOUS') || row.flags.includes('START');
                    return (
                      <tr key={row.frameId} style={{ borderBottom: '1px solid var(--border-color)', background: isGap ? 'rgba(248, 113, 113, 0.05)' : 'transparent' }}>
                        <td style={{ padding: '7px 12px', fontWeight: 600, color: 'var(--color-cyan)' }}>
                          Page {row.pageIndex}
                        </td>
                        <td style={{ padding: '7px 12px', fontFamily: 'var(--font-mono)', color: 'var(--text-main)' }}>
                          Ln {row.topLine} &rarr; {row.bottomLine}
                        </td>
                        <td style={{ padding: '7px 12px', color: 'var(--text-secondary)' }}>
                          {row.span}
                        </td>
                        <td style={{ padding: '7px 12px', fontFamily: 'var(--font-mono)', color: 'var(--text-secondary)' }}>
                          {row.pageIndex === 1 ? '0 (Start)' : `${row.arrowCount ?? 0}`}
                        </td>
                        <td style={{ padding: '7px 12px' }}>
                          {isContinuous ? (
                            <span className="ui-pill ui-pill-primary">
                              <CheckCircle2 size={10} /> Continuous
                            </span>
                          ) : (
                            <span className="ui-pill ui-pill-danger">
                              <AlertTriangle size={10} /> {row.flags.join(' ')}
                            </span>
                          )}
                        </td>
                        <td style={{ padding: '7px 12px', textTransform: 'capitalize', color: row.status.startsWith('error') ? 'var(--color-danger)' : 'var(--text-muted)' }}>
                          {row.status}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        )}

        {/* Tab 2: Raw Markdown View */}
        {viewMode === 'markdown' && (
          <div style={{ position: 'relative' }}>
            <pre style={{
              background: 'var(--bg-main)',
              border: '1px solid var(--border-color)',
              borderRadius: '6px',
              padding: '12px',
              fontSize: '11.5px',
              lineHeight: '1.5',
              fontFamily: 'var(--font-mono)',
              color: 'var(--text-secondary)',
              maxHeight: '380px',
              overflowY: 'auto',
              whiteSpace: 'pre-wrap',
              margin: 0
            }}>
              {reportMarkdown || 'Loading captured frames report...'}
            </pre>
          </div>
        )}
      </div>
    </Modal>
  );
};
