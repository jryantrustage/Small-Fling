import React, { useState, useEffect, useCallback } from 'react';
import {
  FileCheck, Copy, Check, Download, AlertCircle, CheckCircle2,
  RefreshCw, Code, Eye, FileText, XCircle
} from 'lucide-react';
import { Modal } from '../../ConfirmModal';

export interface OcrDiagnosticsReportModalProps {
  isOpen: boolean;
  onClose: () => void;
  documentData: any;
  frames: any[];
}

export const OcrDiagnosticsReportModal: React.FC<OcrDiagnosticsReportModalProps> = ({
  isOpen,
  onClose,
  documentData,
  frames
}) => {
  const [reportMarkdown, setReportMarkdown] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);
  const [viewMode, setViewMode] = useState<'visual' | 'markdown' | 'verbatim'>('visual');

  const fetchReport = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch('/api/document/verified-lines-report');
      if (res.ok) {
        const text = await res.text();
        setReportMarkdown(text);
      }
    } catch (e) {
      console.error('Failed to fetch verified lines report:', e);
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

  const docLines = documentData?.lines || [];
  const totalMasterLines = docLines.length;
  const verifiedLines = docLines.filter((l: any) => l.status === 'verified' || l.status === 'ok');
  const gapLines = docLines.filter((l: any) => l.status === 'gap' || l.status === 'missing');
  const issueLines = docLines.filter((l: any) => l.status === 'issue' || l.status === 'unaligned' || l.status === 'flagged');
  const totalChars = docLines.reduce((acc: number, l: any) => acc + (l.text ? l.text.length : 0), 0);
  const completenessPct = totalMasterLines > 0 ? Math.round((verifiedLines.length / totalMasterLines) * 100) : 0;

  const sortedFrames = [...frames].sort((a, b) => (a.page_index || 0) - (b.page_index || 0));

  // Build per-page extraction analysis
  const pageStats = sortedFrames.map((f, idx) => {
    const pNum = f.page_index || idx + 1;
    const top = f.top_line || 0;
    const bot = f.bottom_line || 0;
    const expectedSpan = bot >= top && top > 0 ? bot - top + 1 : 0;
    const linesOnPage = docLines.filter((l: any) => l.line_number >= top && l.line_number <= bot && (l.status === 'verified' || l.status === 'ok'));
    const extractedCount = linesOnPage.length;
    const pagePct = expectedSpan > 0 ? Math.round((extractedCount / expectedSpan) * 100) : 0;

    return {
      page: pNum,
      top,
      bot,
      expectedSpan,
      extractedCount,
      completeness: pagePct,
      modelUsed: f.model_used || 'MiniCPM-V (Ollama)',
      status: pagePct >= 95 ? 'verified' : (pagePct > 0 ? 'degraded' : 'failed')
    };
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
    a.download = `ocr_verified_lines_report_${new Date().toISOString().replace(/[:.]/g, '-')}.md`;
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
          <FileCheck size={16} color="var(--color-cyan)" />
          <span>OCR Verified Lines &amp; Extraction Diagnostics Report</span>
        </div>
      }
      subtitle="Line-by-line OCR transcription accuracy, completeness, and missing-line diagnostics"
      maxWidth="880px"
      cancelText="Close"
    >
      <div style={{ display: 'flex', flexDirection: 'column', gap: '12px', color: 'var(--text-main)', fontSize: '12.5px' }}>
        {/* Compact Single-Row KPI Strip */}
        <div className="ui-kpi-strip">
          <div className="ui-kpi-item"><span className="ui-kpi-label">Completeness</span><span className={`ui-kpi-val ${completenessPct >= 90 ? 'accent-primary' : completenessPct > 50 ? 'accent-warning' : 'accent-danger'}`}>{completenessPct}%</span></div>
          <div className="ui-kpi-item"><span className="ui-kpi-label">Verified Lines</span><span className="ui-kpi-val accent-primary">{verifiedLines.length} / {totalMasterLines}</span></div>
          <div className="ui-kpi-item"><span className="ui-kpi-label">Missing / Issues</span><span className={`ui-kpi-val ${gapLines.length + issueLines.length === 0 ? 'accent-primary' : 'accent-danger'}`}>{gapLines.length + issueLines.length}</span></div>
          <div className="ui-kpi-item"><span className="ui-kpi-label">Characters</span><span className="ui-kpi-val accent-cyan">{totalChars.toLocaleString()}</span></div>
        </div>

        {/* View Mode & Export Toolbar */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderBottom: '1px solid var(--border-color)', paddingBottom: '8px', flexWrap: 'wrap', gap: '8px' }}>
          <div className="ui-segmented">
            <button type="button" className={`ui-segmented-btn ${viewMode === 'visual' ? 'active' : ''}`} onClick={() => setViewMode('visual')}>
              <Eye size={12} /><span>Page Breakdown</span>
            </button>
            <button type="button" className={`ui-segmented-btn ${viewMode === 'verbatim' ? 'active' : ''}`} onClick={() => setViewMode('verbatim')}>
              <Code size={12} /><span>Verbatim Sample</span>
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

        {/* Collapsible Failed / Missing Lines Section */}
        {gapLines.length > 0 && (
          <details className="ui-disclosure" style={{ borderColor: 'rgba(248, 113, 113, 0.35)' }}>
            <summary className="ui-disclosure-summary" style={{ color: '#fca5a5' }}>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
                <AlertCircle size={13} />
                <span>Missing / Unpopulated Lines ({gapLines.length})</span>
              </span>
              <span className="ui-pill ui-pill-danger">View line numbers</span>
            </summary>
            <div className="ui-disclosure-body">
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '5px', maxHeight: '100px', overflowY: 'auto' }}>
                {gapLines.slice(0, 50).map((l: any) => (
                  <span key={l.line_number} className="ui-pill ui-pill-danger" style={{ fontSize: '10px' }}>
                    Ln #{l.line_number}
                  </span>
                ))}
                {gapLines.length > 50 && (
                  <span style={{ color: 'var(--text-muted)', fontSize: '10.5px', alignSelf: 'center' }}>
                    +{gapLines.length - 50} more
                  </span>
                )}
              </div>
            </div>
          </details>
        )}

        {/* Tab 1: Per-Page Breakdown Table */}
        {viewMode === 'visual' && (
          <div style={{ maxHeight: '380px', overflow: 'auto', border: '1px solid var(--border-color)', borderRadius: '6px' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '12px' }}>
              <thead style={{ position: 'sticky', top: 0, zIndex: 2, background: 'var(--bg-card)' }}>
                <tr style={{ borderBottom: '1px solid var(--border-color)', color: 'var(--text-muted)' }}>
                  <th style={{ padding: '8px 12px' }}>Page</th>
                  <th style={{ padding: '8px 12px' }}>Expected Range</th>
                  <th style={{ padding: '8px 12px' }}>Expected</th>
                  <th style={{ padding: '8px 12px' }}>Extracted</th>
                  <th style={{ padding: '8px 12px' }}>Completeness</th>
                  <th style={{ padding: '8px 12px' }}>Vision Model</th>
                  <th style={{ padding: '8px 12px' }}>Status</th>
                </tr>
              </thead>
              <tbody>
                {pageStats.length === 0 ? (
                  <tr>
                    <td colSpan={7} style={{ padding: '24px', textAlign: 'center', color: 'var(--text-muted)' }}>
                      No per-page OCR diagnostics available yet.
                    </td>
                  </tr>
                ) : (
                  pageStats.map((row) => (
                    <tr key={row.page} style={{ borderBottom: '1px solid var(--border-color)' }}>
                      <td style={{ padding: '7px 12px', fontWeight: 600, color: 'var(--color-cyan)' }}>
                        Page {row.page}
                      </td>
                      <td style={{ padding: '7px 12px', fontFamily: 'var(--font-mono)', color: 'var(--text-main)' }}>
                        Ln {row.top} &rarr; {row.bot}
                      </td>
                      <td style={{ padding: '7px 12px', color: 'var(--text-secondary)' }}>
                        {row.expectedSpan}
                      </td>
                      <td style={{ padding: '7px 12px', fontWeight: 600 }}>
                        {row.extractedCount}
                      </td>
                      <td style={{ padding: '7px 12px' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                          <div style={{ width: '56px', height: '5px', background: 'var(--bg-elevated)', borderRadius: '3px', overflow: 'hidden' }}>
                            <div
                              style={{
                                width: `${Math.min(100, row.completeness)}%`,
                                height: '100%',
                                background: row.completeness >= 90 ? 'var(--color-primary)' : (row.completeness > 50 ? 'var(--color-warning)' : 'var(--color-danger)')
                              }}
                            />
                          </div>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '11px' }}>{row.completeness}%</span>
                        </div>
                      </td>
                      <td style={{ padding: '7px 12px', color: 'var(--text-muted)', fontSize: '11px' }}>
                        {row.modelUsed}
                      </td>
                      <td style={{ padding: '7px 12px' }}>
                        {row.completeness >= 90 ? (
                          <span className="ui-pill ui-pill-primary">
                            <CheckCircle2 size={10} /> OK
                          </span>
                        ) : (
                          <span className="ui-pill ui-pill-danger">
                            <XCircle size={10} /> Degraded ({row.completeness}%)
                          </span>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}

        {/* Tab 2: Verbatim Code Sampling */}
        {viewMode === 'verbatim' && (
          <div style={{ position: 'relative' }}>
            <div style={{ marginBottom: '6px', fontSize: '11px', color: 'var(--text-muted)' }}>
              Showing first {Math.min(60, verifiedLines.length)} of {verifiedLines.length.toLocaleString()} verified lines:
            </div>
            <pre style={{
              background: 'var(--bg-main)',
              border: '1px solid var(--border-color)',
              borderRadius: '6px',
              padding: '12px',
              fontSize: '11.5px',
              lineHeight: '1.55',
              fontFamily: 'var(--font-mono)',
              color: 'var(--text-secondary)',
              maxHeight: '380px',
              overflowY: 'auto',
              margin: 0
            }}>
              {verifiedLines.length === 0 ? 'No verified lines extracted yet.' : (
                verifiedLines.slice(0, 60).map((l: any) => (
                  <div key={l.line_number} style={{ display: 'flex', gap: '12px' }}>
                    <span style={{ color: 'var(--text-faint)', width: '36px', textAlign: 'right', userSelect: 'none' }}>
                      {l.line_number}
                    </span>
                    <span style={{ color: l.text ? 'var(--text-main)' : 'var(--text-faint)' }}>
                      {l.text || '(empty line)'}
                    </span>
                  </div>
                ))
              )}
            </pre>
          </div>
        )}

        {/* Tab 3: Raw Markdown View */}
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
              {reportMarkdown || 'Loading OCR diagnostics report...'}
            </pre>
          </div>
        )}
      </div>
    </Modal>
  );
};
