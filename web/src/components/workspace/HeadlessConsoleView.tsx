import React from 'react';
import { Cpu, Download, Eye, Zap } from 'lucide-react';
import type { AlignmentData, MultipartBundleState, ProjectData } from '../../types';
import type { TelemetryData } from '../../TelemetryToaster';
import type { HeadlessTelemetryData } from '../HeadlessTelemetryModal';

export interface HeadlessConsoleViewProps {
  apiBase: string;
  activeProject: ProjectData | null;
  alignmentData: AlignmentData;
  telemetry: TelemetryData;
  headlessTelemetry: HeadlessTelemetryData | null;
  multipartState: MultipartBundleState;
  documentTotalLines: number;
  documentMaxLine: number;
  framesCount: number;
  isAutoCreatingProject: boolean;
  isScanningFolderBundle: boolean;
  isCaptureLoopRunning: boolean;
  isTransitioningNextPart: boolean;
  isPreparingScreen: boolean;
  isExportingMarkdown: boolean;
  onAutoCreateProject: () => void;
  onToggleCaptureLoop: (start: boolean) => void;
  onSwitchToFullWebUi: () => void;
  onToggleHeadlessMode: () => void;
  onToggleAutoChain: (enabled: boolean) => void;
  onTransitionNextPart: () => void;
  onPrepareScreen: () => void;
  onExportMarkdown: (id: string, name: string) => void;
}

const cardStyle: React.CSSProperties = {
  background: '#111827',
  border: '1px solid #1f2937',
  borderRadius: '10px',
  padding: '16px',
  display: 'flex',
  flexDirection: 'column',
  gap: '8px',
};

export const HeadlessConsoleView: React.FC<HeadlessConsoleViewProps> = ({
  apiBase, activeProject, alignmentData, telemetry, headlessTelemetry, multipartState,
  documentTotalLines, documentMaxLine, framesCount,
  isAutoCreatingProject, isScanningFolderBundle, isCaptureLoopRunning,
  isTransitioningNextPart, isPreparingScreen, isExportingMarkdown,
  onAutoCreateProject, onToggleCaptureLoop, onSwitchToFullWebUi, onToggleHeadlessMode,
  onToggleAutoChain, onTransitionNextPart, onPrepareScreen, onExportMarkdown,
}) => {
  const curBot = telemetry.current_bottom_line || documentMaxLine || 0;
  const targetLines = activeProject?.target_total_lines || telemetry.target_total_lines || headlessTelemetry?.target_total_lines;
  const pct = Math.min(100, Math.round((curBot / Math.max(1, targetLines || 1)) * 100));

  return (
    <main
      className="frame-inspector-panel headless-console-workspace"
      style={{ flex: 1, display: 'flex', flexDirection: 'column', overflowY: 'auto', background: 'radial-gradient(ellipse at 50% 0%, rgba(88, 28, 135, 0.22) 0%, #090d16 70%)', padding: '24px 32px', gap: '20px' }}
    >
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '14px', background: 'rgba(15, 23, 42, 0.9)', border: '1px solid rgba(168, 85, 247, 0.45)', borderRadius: '10px', padding: '16px 20px', boxShadow: '0 8px 28px rgba(0,0,0,0.45)' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', background: 'rgba(168, 85, 247, 0.2)', border: '1px solid rgba(168, 85, 247, 0.5)', color: '#e9d5ff', padding: '3px 10px', borderRadius: '14px', fontSize: '11px', fontWeight: 800 }}>
              <Cpu size={13} color="#c084fc" /><span>⚡ HEADLESS MULTI-BUNDLE ACCELERATION ACTIVE</span>
            </span>
            <span style={{ fontSize: '13px', fontWeight: 700, color: '#f0f6fc' }}>
              {activeProject ? `Active Project: ${activeProject.name}` : (alignmentData.file_name ? `Detected File: ${alignmentData.file_name}` : 'Ready to Initialize Project')}
            </span>
          </div>
          <span style={{ fontSize: '12px', color: '#94a3b8' }}>
            Browser live video stream, SVG canvas, and DOM line tables are suspended so 100% of local CPU/GPU accelerates image capture, OCR, and multi-part markdown assembly.
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
          {!activeProject ? (
            <button
              type="button"
              className="btn btn-primary"
              disabled={isAutoCreatingProject || isScanningFolderBundle}
              onClick={onAutoCreateProject}
              style={{ background: '#059669', borderColor: '#10b981', padding: '8px 14px', fontSize: '12px', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '6px' }}
            >
              <Zap size={14} /><span>{isAutoCreatingProject ? 'Detecting Bundle & Starting...' : 'Auto-Detect Project & Run Full DAG (Headless)'}</span>
            </button>
          ) : (
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => onToggleCaptureLoop(!isCaptureLoopRunning)}
              style={{ background: isCaptureLoopRunning ? '#dc2626' : '#059669', borderColor: isCaptureLoopRunning ? '#ef4444' : '#10b981', padding: '8px 14px', fontSize: '12px', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '6px' }}
            >
              <Zap size={14} /><span>{isCaptureLoopRunning ? '⏹ Stop Capture Loop' : '▶ Start Continuous Loop'}</span>
            </button>
          )}
          <button type="button" className="btn btn-outline" onClick={onSwitchToFullWebUi} style={{ background: 'rgba(56, 189, 248, 0.16)', borderColor: '#38bdf8', color: '#38bdf8', padding: '8px 14px', fontSize: '12px', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '6px' }}>
            <Eye size={14} /><span>🖥️ Switch to Full Web UI View (Inspect Quality)</span>
          </button>
          <button type="button" className="btn btn-outline" onClick={onToggleHeadlessMode} style={{ padding: '8px 12px', fontSize: '12px', color: '#cbd5e1' }}>
            Turn Off Headless
          </button>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '14px' }}>
        <div style={cardStyle}>
          <span style={{ fontSize: '11px', fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase' }}>Document Line Progress</span>
          <div style={{ fontSize: '22px', fontWeight: 800, color: '#00ff9d', fontFamily: 'monospace' }}>
            Ln {curBot} / {targetLines || 'Calibrating'}
          </div>
          <div style={{ width: '100%', height: '8px', background: '#1e293b', borderRadius: '4px', overflow: 'hidden' }}>
            <div style={{ width: `${pct}%`, height: '100%', background: 'linear-gradient(90deg, #10b981, #38bdf8)', transition: 'width 0.3s ease' }} />
          </div>
          <span style={{ fontSize: '11.5px', color: '#cbd5e1' }}>
            Page #{telemetry.current_page || framesCount || 1} • {documentTotalLines} Verified Lines • {framesCount} Frames
          </span>
        </div>

        <div style={cardStyle}>
          <span style={{ fontSize: '11px', fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase' }}>Multi-Part Markdown Bundle (`*part*.md`)</span>
          <div style={{ fontSize: '16px', fontWeight: 800, color: '#38bdf8' }}>
            {multipartState.is_multipart || alignmentData.is_multipart
              ? `Part ${multipartState.current_part || alignmentData.part_number || 1}${multipartState.total_parts || alignmentData.total_parts ? ` of ${multipartState.total_parts || alignmentData.total_parts}` : ''} (${alignmentData.file_name || activeProject?.name || ''})`
              : (alignmentData.file_name || activeProject?.name || 'Single Markdown Document')}
          </div>
          {telemetry.codescan_hierarchy && (
            <div style={{ fontSize: '11px', fontFamily: 'monospace', color: '#cbd5e1', background: '#0f172a', border: '1px solid #1e293b', borderRadius: '6px', padding: '6px 8px', display: 'flex', flexDirection: 'column', gap: '3px' }}>
              <div>
                Files: <strong>{telemetry.codescan_hierarchy.part?.files_captured ?? 0}/{telemetry.codescan_hierarchy.part?.files_declared ?? 0}</strong>
                {telemetry.codescan_hierarchy.bundle?.total_project_files ? ` (Proj: ${telemetry.codescan_hierarchy.bundle.total_project_files})` : ''} • Size: <strong>{telemetry.codescan_hierarchy.part?.size_kb_captured ?? 0}/{telemetry.codescan_hierarchy.part?.size_kb_declared ?? 0}KB</strong> • Chars: <strong>{(telemetry.codescan_hierarchy.part?.chars_captured ?? 0).toLocaleString()}/{(telemetry.codescan_hierarchy.part?.chars_declared ?? 0).toLocaleString()}</strong>
              </div>
              {telemetry.codescan_hierarchy.active_file?.path && (
                <div style={{ color: '#93c5fd', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={telemetry.codescan_hierarchy.active_file.path}>
                  ↳ [{telemetry.codescan_hierarchy.active_file.type || 'file'}] <strong>{telemetry.codescan_hierarchy.active_file.short_name || telemetry.codescan_hierarchy.active_file.path}</strong> • {telemetry.codescan_hierarchy.active_file.actual_size ?? 0}/{telemetry.codescan_hierarchy.active_file.expected_size ?? 0}B • {telemetry.codescan_hierarchy.active_file.actual_lines ?? 0}/{telemetry.codescan_hierarchy.active_file.expected_lines ?? 0}Ln • {telemetry.codescan_hierarchy.active_file.actual_chars ?? 0}/{telemetry.codescan_hierarchy.active_file.expected_chars ?? 0}Ch
                </div>
              )}
            </div>
          )}
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', marginTop: '4px' }}>
            <button type="button" className="btn btn-xs btn-outline" onClick={() => onToggleAutoChain(!multipartState.auto_chain_enabled)} style={{ borderColor: multipartState.auto_chain_enabled ? '#00ff9d' : '#475569', color: multipartState.auto_chain_enabled ? '#00ff9d' : '#94a3b8', fontSize: '11px', padding: '4px 8px' }}>
              Auto-Chain Next Part: {multipartState.auto_chain_enabled ? 'ON ✔' : 'OFF'}
            </button>
            <button type="button" className="btn btn-xs btn-outline" onClick={onTransitionNextPart} disabled={isTransitioningNextPart} style={{ borderColor: '#38bdf8', color: '#38bdf8', fontSize: '11px', padding: '4px 8px' }} title="Click Back Arrow (<-), select next part in Teams folder, maximize window (□), enable Edit + Dark mode, create project & continue">
              {isTransitioningNextPart ? 'Opening Next Part...' : '⏭ Exit (←) & Open Next Part Now'}
            </button>
            <button type="button" className="btn btn-xs btn-outline" onClick={onPrepareScreen} disabled={isPreparingScreen} style={{ borderColor: '#c084fc', color: '#c084fc', fontSize: '11px', padding: '4px 8px' }}>
              {isPreparingScreen ? 'Preparing...' : '□ Maximize + Edit + Dark'}
            </button>
          </div>
          {multipartState.last_transition_message && <span style={{ fontSize: '11px', color: '#a7f3d0' }}>{multipartState.last_transition_message}</span>}
        </div>

        <div style={cardStyle}>
          <span style={{ fontSize: '11px', fontWeight: 700, color: '#94a3b8', textTransform: 'uppercase' }}>Live Engine Status</span>
          <div style={{ fontSize: '13px', fontWeight: 700, color: '#f8fafc', lineHeight: 1.4 }}>
            {telemetry.status_message || headlessTelemetry?.finish_status_message || 'Ready'}
          </div>
          <div style={{ fontSize: '11.5px', color: '#94a3b8', display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
            <span>Speed: <strong style={{ color: '#e2e8f0' }}>{headlessTelemetry?.lines_per_second || 0} lines/s</strong></span>
            <span>Avg OCR: <strong style={{ color: '#e2e8f0' }}>{headlessTelemetry?.avg_ocr_latency_ms || telemetry.capture_telemetry?.last_latency_ms || 0}ms</strong></span>
          </div>
        </div>
      </div>

      <div style={{ ...cardStyle, gap: '10px' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <span style={{ fontSize: '12px', fontWeight: 700, color: '#f0f6fc' }}>
            Exported Markdown Files ({multipartState.exported_parts?.length || 0})
          </span>
          {activeProject && (
            <button type="button" className="btn-download-action variant-markdown" onClick={() => onExportMarkdown(activeProject.id, activeProject.name)} disabled={isExportingMarkdown} style={{ fontSize: '11px', padding: '4px 10px', gap: '6px' }} title={`Export verified lines as Markdown (.md) • Downloaded ${activeProject.markdown_download_count ?? 0} time(s)`}>
              <Download size={12} /><span>Export Current Markdown (.md)</span>
              <span className="download-counter-badge">{activeProject.markdown_download_count ?? 0}</span>
            </button>
          )}
        </div>
        {multipartState.exported_parts && multipartState.exported_parts.length > 0 ? (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
            {multipartState.exported_parts.map((exp, idx) => (
              <a
                key={idx}
                href={`${apiBase}/api/dag/multipart/exports/${encodeURIComponent(exp.file_name)}`}
                download={exp.file_name}
                style={{ display: 'inline-flex', alignItems: 'center', gap: '8px', background: 'rgba(16, 185, 129, 0.12)', border: '1px solid rgba(16, 185, 129, 0.4)', borderRadius: '6px', padding: '6px 12px', color: '#10b981', fontSize: '12px', fontWeight: 600, textDecoration: 'none' }}
              >
                <Download size={13} /><span>{exp.file_name}</span>
                <span style={{ fontSize: '11px', color: '#94a3b8' }}>({exp.line_count} lines)</span>
                <span className="download-counter-badge" title="Times downloaded">{exp.download_count ?? 0}</span>
              </a>
            ))}
          </div>
        ) : (
          <span style={{ fontSize: '12px', color: '#64748b' }}>
            Completed markdown parts are automatically exported to `storage/exports/` as each part reaches its last line.
          </span>
        )}
      </div>
    </main>
  );
};
