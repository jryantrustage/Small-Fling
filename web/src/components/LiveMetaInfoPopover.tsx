import React, { useState, useEffect, useCallback } from 'react';
import { Info, RefreshCw, X, Monitor, Smartphone, Layers, Clock } from 'lucide-react';
import type { LiveViewMeta, AlignmentData } from '../types';
import { useAgoTimer } from '../hooks/useAgoTimer';
import { ProcessTable, GutterAlignmentStats } from './device/ProcessTable';

interface Props {
  isOpen: boolean;
  onClose: () => void;
  apiBase: string;
  streamKey: number;
  onRefresh: () => void;
  alignmentData?: AlignmentData;
  liveMode?: 'desktop' | 'phone';
}

export const LiveMetaInfoPopover: React.FC<Props> = ({
  isOpen, onClose, apiBase, streamKey, onRefresh, alignmentData, liveMode = 'desktop',
}) => {
  const [meta, setMeta] = useState<LiveViewMeta | null>(null);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<'overview' | 'processes'>('overview');
  const { secondsAgo, resetTimer } = useAgoTimer(streamKey);

  const fetchMeta = useCallback(async () => {
    try {
      const res = await fetch(`${apiBase}/api/device/live-meta?mode=${liveMode}&t=${Date.now()}`);
      if (res.ok) { setMeta(await res.json()); resetTimer(); }
    } catch (e) {
      console.error('Failed to fetch live metadata:', e);
    } finally { setLoading(false); }
  }, [apiBase, liveMode, resetTimer]);

  useEffect(() => { if (isOpen) fetchMeta(); }, [isOpen, streamKey, fetchMeta]);

  useEffect(() => {
    if (!isOpen) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const gutterStats = meta?.gutter_stats || {
    first_line_number: alignmentData?.first_line_number || 0,
    last_line_number: alignmentData?.last_line_number || 0,
    visible_lines: (alignmentData?.last_line_number && alignmentData?.first_line_number) ? (alignmentData.last_line_number - alignmentData.first_line_number + 1) : 0,
    alignment_status: alignmentData?.status || 'pending',
    is_aligned: alignmentData?.is_aligned || false,
    file_name: alignmentData?.file_name || 'Markdown Document',
    dark_mode: alignmentData?.boxes?.dark_mode?.passed ?? true,
    edit_mode: alignmentData?.boxes?.edit_mode?.passed ?? true,
  };

  const procs = meta?.processes?.running_processes || [];
  const { display, device } = meta || {};

  return (
    <div className="live-meta-popover-overlay" onClick={onClose} role="dialog" aria-modal="true" aria-label="Live Desktop Metadata">
      <div className="live-meta-popover-card" onClick={(e) => e.stopPropagation()}>
        <div className="live-meta-header">
          <div className="live-meta-title-group">
            <div className="live-meta-icon-badge"><Info size={14} color="var(--color-primary)" /></div>
            <div>
              <div className="live-meta-title">LIVE DESKTOP METADATA</div>
              <div className="live-meta-subtitle">Display, Gutter Alignment &amp; Process Telemetry</div>
            </div>
          </div>
          <div className="live-meta-actions">
            <div className="ui-segmented">
              <button type="button" className={`ui-segmented-btn ${activeTab === 'overview' ? 'active' : ''}`} onClick={() => setActiveTab('overview')}>
                Overview
              </button>
              <button type="button" className={`ui-segmented-btn ${activeTab === 'processes' ? 'active' : ''}`} onClick={() => setActiveTab('processes')}>
                Processes ({procs.length})
              </button>
            </div>
            <button type="button" className="btn btn-sm btn-outline live-meta-refresh-btn" onClick={() => { setLoading(true); fetchMeta(); onRefresh(); }} disabled={loading}>
              <RefreshCw size={11} className={loading ? 'spin' : ''} /><span>{loading ? 'Refreshing...' : 'Refresh'}</span>
            </button>
            <button type="button" className="live-meta-close-btn" onClick={onClose} aria-label="Close"><X size={15} /></button>
          </div>
        </div>

        <div className="live-meta-body">
          {activeTab === 'overview' ? (
            <>
              <div className="live-meta-section">
                <div className="live-meta-section-header"><Clock size={12} color="var(--color-cyan)" /><span>DISPLAY TARGET</span></div>
                <div className="live-meta-grid">
                  <div className="live-meta-stat-item"><span className="stat-label">LAST REFRESHED</span><span className="stat-value highlight-green">{secondsAgo <= 1 ? 'Just now' : `${secondsAgo}s ago`} <span className="sub-timestamp">({meta?.timestamp ? new Date(meta.timestamp).toLocaleTimeString() : 'Live'})</span></span></div>
                  <div className="live-meta-stat-item"><span className="stat-label">DISPLAY MODE</span><span className="stat-value highlight-blue"><Monitor size={11} style={{ display: 'inline', marginRight: '4px' }} />{display?.mode?.toUpperCase() || 'DESKTOP'} ({display?.name || 'HDMI TO USB'})</span></div>
                  <div className="live-meta-stat-item"><span className="stat-label">RESOLUTION &amp; REFRESH</span><span className="stat-value">{display?.resolution || '1920x1080'} @ {display?.fps ? Math.round(display.fps) : 60}Hz</span></div>
                  <div className="live-meta-stat-item"><span className="stat-label">TARGET DEVICE</span><span className="stat-value"><Smartphone size={11} style={{ display: 'inline', marginRight: '4px' }} />{device?.model || 'Pixel Device'}{device?.serial ? ` (${device.serial})` : ''}</span></div>
                </div>
              </div>

              <div className="live-meta-section">
                <div className="live-meta-section-header"><Layers size={12} color="var(--color-primary)" /><span>GUTTER &amp; VIEWPORT ALIGNMENT</span></div>
                <GutterAlignmentStats
                  firstLineNumber={gutterStats.first_line_number}
                  lastLineNumber={gutterStats.last_line_number}
                  visibleLines={gutterStats.visible_lines}
                  isAligned={gutterStats.is_aligned}
                  fileName={gutterStats.file_name}
                  darkMode={gutterStats.dark_mode}
                  editMode={gutterStats.edit_mode}
                  fallbackFileName="Matrix_main_26-09-17-8-19am.md"
                />
              </div>
            </>
          ) : (
            <ProcessTable
              processes={procs}
              focusedApp={meta?.processes?.focused_app}
            />
          )}
        </div>

        <div className="live-meta-footer">
          <div className="live-meta-footer-text">Live ADB capture metadata</div>
          <button type="button" className="btn btn-sm btn-primary" onClick={onClose}>Close</button>
        </div>
      </div>
    </div>
  );
};
