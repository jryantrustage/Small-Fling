import React from 'react';
import { Cpu, Activity, ShieldCheck, CheckCircle2, AlertTriangle } from 'lucide-react';
import type { ProcessAttributeItem } from '../../types';

export interface ProcessTableProps {
  processes: ProcessAttributeItem[];
  focusedApp?: string | null;
  sectionTitle?: string;
  focusLabel?: string;
  imeLabel?: string;
  imeBadgeText?: string;
  maxHeight?: string;
  accentColor?: string;
  iconColor?: string;
}

export const ProcessTable: React.FC<ProcessTableProps> = ({
  processes,
  focusedApp,
  sectionTitle,
  focusLabel = 'FOCUSED:',
  imeLabel = 'SOFT KEYBOARD SUPPRESSION:',
  imeBadgeText = 'ACTIVE',
  maxHeight,
  accentColor = 'var(--color-primary)',
  iconColor = 'var(--color-purple)',
}) => {
  const title = sectionTitle ?? `RUNNING PROCESSES (${processes.length})`;

  return (
    <div className="live-meta-section">
      <div className="live-meta-section-header">
        <Cpu size={12} color={iconColor} />
        <span>{title}</span>
      </div>

      {focusedApp && (
        <div className="live-meta-focus-banner">
          <Activity size={12} color={accentColor} />
          <span className="focus-label">{focusLabel}</span>
          <span className="focus-app" title={focusedApp}>
            {focusedApp.replace('mFocusedApp=ActivityRecord{', '').replace('}', '')}
          </span>
        </div>
      )}

      <div className="live-meta-procs-table-wrapper" style={maxHeight ? { maxHeight } : undefined}>
        <table className="live-meta-procs-table">
          <thead>
            <tr>
              <th>Process / Service</th>
              <th>PID</th>
              <th>UID</th>
              <th>RSS Memory</th>
              <th>Activity / Component</th>
              <th>Focus</th>
            </tr>
          </thead>
          <tbody>
            {processes.length > 0 ? (
              processes.map((p) => (
                <tr key={p.name} className={p.is_focused ? 'focused-row' : ''}>
                  <td className="proc-name-cell">
                    <div className="proc-title">{p.label || p.name}</div>
                    <div className="proc-pkg">{p.name}</div>
                  </td>
                  <td className="proc-mono">{p.pid}</td>
                  <td className="proc-mono">{p.user}</td>
                  <td className="proc-mono">{p.rss_mb ? `${p.rss_mb} MB` : `${p.rss_kb || 0} KB`}</td>
                  <td className="proc-activity">
                    <code>{p.activity || '—'}</code>
                  </td>
                  <td>
                    <span className={`proc-focus-badge ${p.is_focused ? 'focused' : 'background'}`}>
                      {p.is_focused ? 'FOCUSED' : 'BACKGROUND'}
                    </span>
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={6} style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '14px' }}>
                  No process attributes detected via ADB.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="live-meta-ime-strip" style={{ marginTop: maxHeight ? '12px' : undefined }}>
        <ShieldCheck size={12} color={accentColor} />
        <span>{imeLabel}</span>
        <span className="ime-badge active">{imeBadgeText}</span>
      </div>
    </div>
  );
};

export interface GutterAlignmentStatsProps {
  firstLineNumber: number;
  lastLineNumber: number;
  visibleLines: number;
  isAligned: boolean;
  fileName?: string;
  darkMode?: boolean;
  editMode?: boolean;
  compact?: boolean;
  fallbackFileName?: string;
}

export const GutterAlignmentStats: React.FC<GutterAlignmentStatsProps> = ({
  firstLineNumber,
  lastLineNumber,
  visibleLines,
  isAligned,
  fileName,
  darkMode,
  editMode,
  compact = false,
  fallbackFileName = 'Markdown',
}) => (
  <>
    <div
      className="live-meta-grid"
      style={compact ? { gridTemplateColumns: 'repeat(4, 1fr)', gap: '6px' } : undefined}
    >
      <div className="live-meta-stat-item gutter-top">
        <span className="stat-label">{compact ? 'TOP GUTTER' : 'TOP GUTTER LINE'}</span>
        <span className="stat-value gutter-green">
          Line #{firstLineNumber || (compact ? '—' : 'Detecting...')}
        </span>
      </div>
      <div className="live-meta-stat-item gutter-bottom">
        <span className="stat-label">{compact ? 'BOTTOM GUTTER' : 'BOTTOM GUTTER LINE'}</span>
        <span className="stat-value gutter-red">
          Line #{lastLineNumber || (compact ? '—' : 'Detecting...')}
        </span>
      </div>
      <div className="live-meta-stat-item">
        <span className="stat-label">{compact ? 'SPAN' : 'VIEWPORT SPAN'}</span>
        <span className="stat-value">
          {visibleLines > 0 ? `${visibleLines} ${compact ? 'lines' : 'lines visible'}` : 'Awaiting OCR'}
        </span>
      </div>
      {!compact && (
        <div className="live-meta-stat-item">
          <span className="stat-label">ALIGNMENT STATUS</span>
          <span className={`stat-value status-badge-pill ${isAligned ? 'aligned' : 'unaligned'}`}>
            {isAligned ? <CheckCircle2 size={11} /> : <AlertTriangle size={11} />}
            {isAligned ? 'ALIGNED' : 'NOT ALIGNED'}
          </span>
        </div>
      )}
      <div className={`live-meta-stat-item${compact ? '' : ' full-width'}`}>
        <span className="stat-label">DOCUMENT</span>
        <span className="stat-value mono-filename" style={compact ? { fontSize: '10.5px' } : undefined}>
          {fileName || fallbackFileName}
        </span>
      </div>
    </div>
    <div className="live-meta-pills-row" style={compact ? { marginTop: '6px' } : undefined}>
      <div className={`live-meta-pill ${darkMode ? 'pill-passed' : 'pill-failed'}`}>
        <span>Dark Mode</span>
        <span className="pill-dot">●</span>
      </div>
      <div className={`live-meta-pill ${editMode ? 'pill-passed' : 'pill-failed'}`}>
        <span>Edit Mode</span>
        <span className="pill-dot">●</span>
      </div>
      <div className={`live-meta-pill ${firstLineNumber > 0 ? 'pill-passed' : 'pill-pending'}`}>
        <span>Top Gutter</span>
        <span className="pill-dot">●</span>
      </div>
      <div className={`live-meta-pill ${lastLineNumber > 0 ? 'pill-passed' : 'pill-pending'}`}>
        <span>Bottom Gutter</span>
        <span className="pill-dot">●</span>
      </div>
    </div>
  </>
);
