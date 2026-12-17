import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Camera,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Code2,
  Copy,
  Download,
  FileJson,
  FileText,
  FolderTree,
  Layers,
  RefreshCw,
  Search,
  Sparkles,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import type { BundleMapArtifact, BundleMapFrame, BundleMapOcrLine } from '../../types';

interface BundleMapInspectorWorkspaceProps {
  apiBase: string;
  bundleId: string;
  bundleName: string;
  mapFileName?: string;
  onClose: () => void;
  onSelectPart?: (partNumber: number, fileName: string, totalParts: number) => void;
}

function formatBytesHuman(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(1)} KB`;
  return `${(kb / 1024).toFixed(2)} MB`;
}

function classifyOcrLineKind(text: string): 'marker' | 'fence' | 'heading' | 'key' | 'brace' | 'plain' {
  const s = (text || '').trim();
  if (/codescan_map_(start|end)/i.test(s)) return 'marker';
  if (s.startsWith('```')) return 'fence';
  if (s.startsWith('#') || s.startsWith('>')) return 'heading';
  if (/^"[^"]+"\s*:/.test(s)) return 'key';
  if (/^[\{\}\[\],]+$/.test(s)) return 'brace';
  return 'plain';
}

export const BundleMapInspectorWorkspace: React.FC<BundleMapInspectorWorkspaceProps> = ({
  apiBase,
  bundleId,
  bundleName,
  mapFileName,
  onClose,
  onSelectPart,
}) => {
  const [artifact, setArtifact] = useState<BundleMapArtifact | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedFrameIndex, setSelectedFrameIndex] = useState<number>(0);
  const [zoomed, setZoomed] = useState(false);
  const [ocrSearch, setOcrSearch] = useState('');
  const [onlySelectedFrameLines, setOnlySelectedFrameLines] = useState(false);
  const [jsonViewMode, setJsonViewMode] = useState<'structured' | 'raw'>('structured');
  const [jsonSearch, setJsonSearch] = useState('');
  const [expandedJsonParts, setExpandedJsonParts] = useState<Set<number>>(new Set([1]));
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [layoutMode, setLayoutMode] = useState<'all' | 'captures_ocr' | 'ocr_json'>('all');

  const ocrListRef = useRef<HTMLDivElement>(null);

  const fetchMapArtifact = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams();
      if (bundleName) qs.set('bundle_name', bundleName);
      if (mapFileName) qs.set('map_file_name', mapFileName);
      const url = `${apiBase}/api/projects/bundle/${encodeURIComponent(bundleId)}/map${qs.toString() ? `?${qs.toString()}` : ''}`;
      const res = await fetch(url);
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}: Failed to load bundle map`);
      }
      const data: BundleMapArtifact = await res.json();
      setArtifact(data);
      setSelectedFrameIndex(0);
    } catch (e: any) {
      setError(e?.message || 'Failed to load bundle map artifact');
    } finally {
      setLoading(false);
    }
  }, [apiBase, bundleId, bundleName, mapFileName]);

  useEffect(() => {
    fetchMapArtifact();
  }, [fetchMapArtifact]);

  const mapFrames: BundleMapFrame[] = artifact?.map_frames || [];
  const activeFrame: BundleMapFrame | null =
    mapFrames.length > 0 ? mapFrames[Math.min(selectedFrameIndex, mapFrames.length - 1)] : null;

  const ocrLines: BundleMapOcrLine[] = artifact?.ocr_map_lines || [];

  const filteredOcrLines = useMemo(() => {
    const q = ocrSearch.trim().toLowerCase();
    return ocrLines.filter(ln => {
      if (onlySelectedFrameLines && activeFrame) {
        const matchesFrameId = Boolean(ln.frame_id && ln.frame_id === activeFrame.frame_id);
        const matchesPage = Boolean(ln.page_index && ln.page_index === activeFrame.page_index);
        const matchesRange =
          activeFrame.top_line > 0 &&
          activeFrame.bottom_line >= activeFrame.top_line &&
          ln.line_number >= activeFrame.top_line &&
          ln.line_number <= activeFrame.bottom_line;
        if (!matchesFrameId && !matchesPage && !matchesRange) return false;
      }
      if (!q) return true;
      return (
        String(ln.line_number).includes(q) ||
        (ln.text || '').toLowerCase().includes(q)
      );
    });
  }, [ocrLines, ocrSearch, onlySelectedFrameLines, activeFrame]);

  // Keep DOM responsive for very large maps while showing exact matched ranges
  const MAX_RENDER_OCR_LINES = 800;
  const [ocrWindowStart, setOcrWindowStart] = useState(0);

  useEffect(() => {
    if (!activeFrame || onlySelectedFrameLines || ocrSearch.trim()) {
      setOcrWindowStart(0);
      return;
    }
    const targetIdx = filteredOcrLines.findIndex(
      ln =>
        (activeFrame.frame_id && ln.frame_id === activeFrame.frame_id) ||
        (activeFrame.top_line > 0 && ln.line_number >= activeFrame.top_line)
    );
    if (targetIdx >= 0) {
      const nextStart = Math.max(0, targetIdx - 12);
      setOcrWindowStart(nextStart);
      requestAnimationFrame(() => {
        if (ocrListRef.current) ocrListRef.current.scrollTop = 0;
      });
    }
  }, [activeFrame?.frame_id, activeFrame?.top_line, onlySelectedFrameLines, ocrSearch, filteredOcrLines]);

  const visibleOcrLines = useMemo(() => {
    return filteredOcrLines.slice(ocrWindowStart, ocrWindowStart + MAX_RENDER_OCR_LINES);
  }, [filteredOcrLines, ocrWindowStart]);

  const recreatedJsonString = useMemo(() => {
    if (!artifact?.recreated_map_json) return '{}';
    try {
      return JSON.stringify(artifact.recreated_map_json, null, 2);
    } catch {
      return '{}';
    }
  }, [artifact?.recreated_map_json]);

  const rawJsonLines = useMemo(() => {
    const all = recreatedJsonString.split('\n');
    const q = jsonSearch.trim().toLowerCase();
    if (!q) {
      return all.slice(0, 1200).map((text, idx) => ({ num: idx + 1, text }));
    }
    const matched: Array<{ num: number; text: string }> = [];
    for (let i = 0; i < all.length; i++) {
      if (all[i].toLowerCase().includes(q)) {
        matched.push({ num: i + 1, text: all[i] });
        if (matched.length >= 600) break;
      }
    }
    return matched;
  }, [recreatedJsonString, jsonSearch]);

  const schemaParts: Array<Record<string, any>> = useMemo(() => {
    const rp = artifact?.recreated_map_json?.parts;
    if (Array.isArray(rp) && rp.length > 0) return rp;
    return artifact?.parts || [];
  }, [artifact]);

  const handleCopy = async (key: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(prev => (prev === key ? null : prev)), 1800);
    } catch {
      // ignore clipboard errors in headless environments
    }
  };

  const handleDownloadText = (filename: string, content: string, mime: string) => {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const handleClickOcrLine = (ln: BundleMapOcrLine) => {
    if (mapFrames.length === 0) return;
    let idx = -1;
    if (ln.frame_id) {
      idx = mapFrames.findIndex(f => f.frame_id === ln.frame_id);
    }
    if (idx < 0 && ln.page_index && ln.page_index > 0) {
      idx = mapFrames.findIndex(f => f.page_index === ln.page_index);
    }
    if (idx < 0 && ln.line_number > 0) {
      idx = mapFrames.findIndex(
        f => f.top_line > 0 && f.bottom_line >= f.top_line && ln.line_number >= f.top_line && ln.line_number <= f.bottom_line
      );
    }
    if (idx >= 0) {
      setSelectedFrameIndex(idx);
    }
  };

  const isLineInActiveFrame = (ln: BundleMapOcrLine): boolean => {
    if (!activeFrame) return false;
    if (ln.frame_id && ln.frame_id === activeFrame.frame_id) return true;
    if (ln.page_index && ln.page_index === activeFrame.page_index) return true;
    if (
      activeFrame.top_line > 0 &&
      activeFrame.bottom_line >= activeFrame.top_line &&
      ln.line_number >= activeFrame.top_line &&
      ln.line_number <= activeFrame.bottom_line
    ) {
      return true;
    }
    return false;
  };

  const displayMapName = artifact?.map_file_name || mapFileName || `${bundleName}_map.md`;
  const totals = artifact?.totals;

  return (
    <div className="bundle-map-workspace" data-testid="bundle-map-inspector-workspace">
      {/* Top Amber-Tinted _map.md Header Banner */}
      <div className="bundle-map-workspace-header">
        <div className="bundle-map-header-left">
          <div className="bundle-map-title-line">
            <Layers size={16} color="#f59e0b" />
            <span className="sidebar-map-badge">MAP</span>
            <h2 className="bundle-map-filename" data-testid="bundle-map-inspector-title">
              {displayMapName}
            </h2>
            {artifact?.parse_mode && (
              <span className="bundle-map-meta-tag tag-parse" data-testid="bundle-map-parse-mode">
                <Sparkles size={10} />
                <span>{artifact.parse_mode}</span>
              </span>
            )}
            {artifact?.stop_gate_triggered && (
              <span className="bundle-map-meta-tag tag-stopgate">
                CODESCAN_MAP_END {artifact.map_end_line ? `L${artifact.map_end_line}` : '✔'}
              </span>
            )}
          </div>
          <div className="bundle-map-kpis-row" data-testid="bundle-map-kpis">
            <span className="bundle-map-kpi">
              <strong>{totals?.total_parts ?? schemaParts.length}</strong> Parts
            </span>
            <span className="bundle-map-kpi">
              <strong>{(totals?.total_project_files ?? 0).toLocaleString()}</strong> Files
            </span>
            <span className="bundle-map-kpi">
              <strong>{(totals?.total_lines ?? 0).toLocaleString()}</strong> Lines
            </span>
            <span className="bundle-map-kpi">
              Map: <strong>{formatBytesHuman(artifact?.map_size_bytes || 0)}</strong>
            </span>
            <span className="bundle-map-kpi kpi-amber">
              <Camera size={11} />
              <strong>{totals?.map_frames_captured ?? mapFrames.length}</strong> Image Captures
            </span>
            <span className="bundle-map-kpi kpi-cyan">
              <FileText size={11} />
              <strong>{(totals?.stitched_lines_count ?? ocrLines.length).toLocaleString()}</strong> OCR Lines
            </span>
          </div>
        </div>

        <div className="bundle-map-header-actions">
          <div className="bundle-map-layout-toggle" role="group" aria-label="Map workspace layout">
            <button
              type="button"
              className={layoutMode === 'all' ? 'active' : ''}
              onClick={() => setLayoutMode('all')}
              title="Show Image Captures, Stitched OCR Map, and Recreated map.json side-by-side"
            >
              All 3
            </button>
            <button
              type="button"
              className={layoutMode === 'captures_ocr' ? 'active' : ''}
              onClick={() => setLayoutMode('captures_ocr')}
              title="Focus on Image Captures + Stitched OCR Map"
            >
              Captures + OCR
            </button>
            <button
              type="button"
              className={layoutMode === 'ocr_json' ? 'active' : ''}
              onClick={() => setLayoutMode('ocr_json')}
              title="Focus on Stitched OCR Map + Recreated map.json"
            >
              OCR + map.json
            </button>
          </div>

          <button
            type="button"
            className="bundle-map-action-btn"
            onClick={() => handleCopy('json', recreatedJsonString)}
            title="Copy recreated map.json to clipboard"
          >
            {copiedKey === 'json' ? <Check size={12} color="#34d399" /> : <Copy size={12} />}
            <span>{copiedKey === 'json' ? 'Copied' : 'Copy JSON'}</span>
          </button>

          <button
            type="button"
            className="bundle-map-action-btn"
            onClick={() =>
              handleDownloadText(
                `${displayMapName.replace(/\.md$/i, '')}.json`,
                recreatedJsonString,
                'application/json'
              )
            }
            title="Download recreated map.json"
          >
            <Download size={12} />
            <span>map.json</span>
          </button>

          <button
            type="button"
            className="bundle-map-action-btn"
            onClick={() =>
              handleDownloadText(
                displayMapName,
                artifact?.stitched_markdown || '',
                'text/markdown'
              )
            }
            title="Download stitched _map.md"
          >
            <Download size={12} />
            <span>_map.md</span>
          </button>

          <button
            type="button"
            className="bundle-map-action-btn icon-only"
            onClick={fetchMapArtifact}
            disabled={loading}
            title="Reload map captures & recreated map.json"
          >
            <RefreshCw size={12} className={loading ? 'spin' : ''} />
          </button>

          <button
            type="button"
            className="bundle-map-action-btn icon-only close-btn"
            data-testid="close-bundle-map-inspector-btn"
            onClick={onClose}
            title="Return to active part workspace"
          >
            <X size={14} />
          </button>
        </div>
      </div>

      {loading && !artifact ? (
        <div className="bundle-map-loading-state">
          <RefreshCw size={18} className="spin" color="#f59e0b" />
          <span>Loading image captures, OCR map, and recreated map.json for {displayMapName}...</span>
        </div>
      ) : error ? (
        <div className="bundle-map-error-state">
          <span>{error}</span>
          <button type="button" className="bundle-map-action-btn" onClick={fetchMapArtifact}>
            Retry
          </button>
        </div>
      ) : (
        <div className={`bundle-map-panes layout-${layoutMode}`}>
          {/* PANE 1: Image Captures used to scan _map.md */}
          {layoutMode !== 'ocr_json' && (
            <section className="bundle-map-pane pane-captures" data-testid="bundle-map-captures-pane">
              <div className="bundle-map-pane-header">
                <div className="bundle-map-pane-title">
                  <Camera size={13} color="#f59e0b" />
                  <span>1. _map.md Image Captures ({mapFrames.length})</span>
                </div>
                {mapFrames.length > 0 && (
                  <div className="bundle-map-frame-nav">
                    <button
                      type="button"
                      disabled={selectedFrameIndex <= 0}
                      onClick={() => setSelectedFrameIndex(i => Math.max(0, i - 1))}
                      title="Previous capture page"
                    >
                      <ChevronLeft size={12} />
                    </button>
                    <span>
                      Pg {activeFrame?.page_index ?? selectedFrameIndex + 1} / {mapFrames.length}
                    </span>
                    <button
                      type="button"
                      disabled={selectedFrameIndex >= mapFrames.length - 1}
                      onClick={() => setSelectedFrameIndex(i => Math.min(mapFrames.length - 1, i + 1))}
                      title="Next capture page"
                    >
                      <ChevronRight size={12} />
                    </button>
                    <button
                      type="button"
                      onClick={() => setZoomed(z => !z)}
                      title={zoomed ? 'Fit image to stage' : 'Zoom image'}
                    >
                      {zoomed ? <ZoomOut size={12} /> : <ZoomIn size={12} />}
                    </button>
                  </div>
                )}
              </div>

              {mapFrames.length === 0 ? (
                <div className="bundle-map-pane-empty" data-testid="bundle-map-no-captures">
                  <Camera size={22} color="#64748b" />
                  <p>No PNG screen captures recorded for this map snapshot yet.</p>
                  <span>
                    Run <strong>Bundle &amp; Map Detect</strong> on a connected device to capture and OCR{' '}
                    <code>{displayMapName}</code> pages automatically.
                  </span>
                </div>
              ) : (
                <div className="bundle-map-captures-body">
                  {/* Full-resolution active frame stage */}
                  {activeFrame && (
                    <div className="bundle-map-active-stage">
                      <div className="bundle-map-stage-meta">
                        <span className="stage-fid" title={activeFrame.filename}>
                          {activeFrame.filename}
                        </span>
                        <div className="stage-badges">
                          {activeFrame.top_line > 0 && (
                            <span className="stage-badge badge-lines">
                              L{activeFrame.top_line}–L{activeFrame.bottom_line}
                            </span>
                          )}
                          {activeFrame.has_codescan_map_start && (
                            <span className="stage-badge badge-start">MAP_START</span>
                          )}
                          {activeFrame.has_codescan_map_end && (
                            <span className="stage-badge badge-end">MAP_END</span>
                          )}
                          {activeFrame.file_size ? (
                            <span className="stage-badge">{formatBytesHuman(activeFrame.file_size)}</span>
                          ) : null}
                        </div>
                      </div>
                      <div className={`bundle-map-stage-img-wrap ${zoomed ? 'zoomed' : ''}`}>
                        <img
                          key={activeFrame.frame_id}
                          src={`${apiBase}${activeFrame.image_url}`}
                          alt={`Map capture page ${activeFrame.page_index}`}
                          data-testid="bundle-map-active-image"
                          className="bundle-map-stage-img"
                        />
                      </div>
                    </div>
                  )}

                  {/* Scrollable thumbnail strip of all _map.md capture pages */}
                  <div className="bundle-map-thumb-strip" data-testid="bundle-map-thumb-strip">
                    {mapFrames.map((mf, idx) => {
                      const isSel = idx === selectedFrameIndex;
                      return (
                        <button
                          key={mf.frame_id}
                          type="button"
                          className={`bundle-map-thumb-card ${isSel ? 'selected' : ''}`}
                          data-testid={`bundle-map-thumb-${mf.page_index}`}
                          onClick={() => setSelectedFrameIndex(idx)}
                          title={`${mf.filename}${mf.top_line > 0 ? ` • Lines ${mf.top_line}–${mf.bottom_line}` : ''}`}
                        >
                          <img
                            src={`${apiBase}${mf.thumbnail_url}`}
                            alt={`Pg ${mf.page_index}`}
                            loading="lazy"
                            className="bundle-map-thumb-img"
                          />
                          <div className="bundle-map-thumb-caption">
                            <span className="thumb-pg">Pg {mf.page_index}</span>
                            {mf.top_line > 0 && (
                              <span className="thumb-ln">
                                L{mf.top_line}–{mf.bottom_line}
                              </span>
                            )}
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}
            </section>
          )}

          {/* PANE 2: Stitched OCR Map (_map.md) */}
          <section className="bundle-map-pane pane-ocr" data-testid="bundle-map-ocr-pane">
            <div className="bundle-map-pane-header">
              <div className="bundle-map-pane-title">
                <Code2 size={13} color="#38bdf8" />
                <span>
                  2. OCR Map &amp; Stitched _map.md ({filteredOcrLines.length.toLocaleString()} ln)
                </span>
              </div>
              <div className="bundle-map-ocr-tools">
                {activeFrame && (
                  <label className="bundle-map-checkbox-pill" title="Filter OCR lines to the currently selected capture image">
                    <input
                      type="checkbox"
                      checked={onlySelectedFrameLines}
                      onChange={e => setOnlySelectedFrameLines(e.target.checked)}
                    />
                    <span>Pg {activeFrame.page_index} only</span>
                  </label>
                )}
              </div>
            </div>

            <div className="bundle-map-pane-search">
              <Search size={12} color="#64748b" />
              <input
                type="text"
                value={ocrSearch}
                onChange={e => {
                  setOcrSearch(e.target.value);
                  setOcrWindowStart(0);
                }}
                placeholder="Search stitched OCR _map.md lines..."
                data-testid="bundle-map-ocr-search"
              />
              {artifact?.ocr_lines_source && (
                <span className="ocr-source-pill" title="Source of stitched OCR lines">
                  {artifact.ocr_lines_source === 'captured_ocr'
                    ? 'LIVE OCR'
                    : artifact.ocr_lines_source === 'reconstructed_from_snapshot'
                    ? 'SNAPSHOT'
                    : artifact.ocr_lines_source.toUpperCase()}
                </span>
              )}
            </div>

            {filteredOcrLines.length > MAX_RENDER_OCR_LINES && (
              <div className="bundle-map-window-bar">
                <span>
                  Showing lines {ocrWindowStart + 1}–{Math.min(filteredOcrLines.length, ocrWindowStart + MAX_RENDER_OCR_LINES)} of{' '}
                  {filteredOcrLines.length.toLocaleString()}
                </span>
                <div style={{ display: 'inline-flex', gap: '4px' }}>
                  <button
                    type="button"
                    disabled={ocrWindowStart <= 0}
                    onClick={() => setOcrWindowStart(s => Math.max(0, s - MAX_RENDER_OCR_LINES))}
                  >
                    Prev
                  </button>
                  <button
                    type="button"
                    disabled={ocrWindowStart + MAX_RENDER_OCR_LINES >= filteredOcrLines.length}
                    onClick={() => setOcrWindowStart(s => s + MAX_RENDER_OCR_LINES)}
                  >
                    Next
                  </button>
                </div>
              </div>
            )}

            <div className="bundle-map-ocr-lines" ref={ocrListRef} data-testid="bundle-map-ocr-lines">
              {visibleOcrLines.length === 0 ? (
                <div className="bundle-map-pane-empty">
                  <FileText size={20} color="#64748b" />
                  <p>No stitched OCR lines available.</p>
                </div>
              ) : (
                visibleOcrLines.map(ln => {
                  const inFrame = isLineInActiveFrame(ln);
                  const kind = classifyOcrLineKind(ln.text);
                  return (
                    <div
                      key={`ocr_ln_${ln.line_number}`}
                      className={`bundle-map-ocr-row kind-${kind} ${inFrame ? 'in-active-frame' : ''}`}
                      onClick={() => handleClickOcrLine(ln)}
                      title={
                        ln.frame_id
                          ? `Line ${ln.line_number} • Captured on Pg ${ln.page_index || '?'} (${ln.frame_id}) • Click to view capture`
                          : `Line ${ln.line_number}`
                      }
                    >
                      <span className="ocr-ln-gutter">{ln.line_number}</span>
                      {ln.page_index ? (
                        <span className="ocr-ln-pg-pill">P{ln.page_index}</span>
                      ) : (
                        <span className="ocr-ln-pg-spacer" />
                      )}
                      <span className="ocr-ln-text">{ln.text || ' '}</span>
                    </div>
                  );
                })
              )}
            </div>
          </section>

          {/* PANE 3: Recreated map.json File */}
          {layoutMode !== 'captures_ocr' && (
            <section className="bundle-map-pane pane-json" data-testid="bundle-map-json-pane">
              <div className="bundle-map-pane-header">
                <div className="bundle-map-pane-title">
                  <FileJson size={13} color="#a78bfa" />
                  <span>3. Recreated map.json</span>
                </div>
                <div className="bundle-map-subtabs">
                  <button
                    type="button"
                    className={jsonViewMode === 'structured' ? 'active' : ''}
                    data-testid="bundle-map-tab-structured"
                    onClick={() => setJsonViewMode('structured')}
                  >
                    <FolderTree size={11} />
                    <span>Parts Tree</span>
                  </button>
                  <button
                    type="button"
                    className={jsonViewMode === 'raw' ? 'active' : ''}
                    data-testid="bundle-map-tab-raw-json"
                    onClick={() => setJsonViewMode('raw')}
                  >
                    <FileJson size={11} />
                    <span>Raw JSON</span>
                  </button>
                </div>
              </div>

              {jsonViewMode === 'raw' ? (
                <>
                  <div className="bundle-map-pane-search">
                    <Search size={12} color="#64748b" />
                    <input
                      type="text"
                      value={jsonSearch}
                      onChange={e => setJsonSearch(e.target.value)}
                      placeholder="Filter recreated map.json lines..."
                      data-testid="bundle-map-json-search"
                    />
                  </div>
                  <div className="bundle-map-raw-json" data-testid="bundle-map-raw-json">
                    {rawJsonLines.map(item => (
                      <div key={`jln_${item.num}`} className="bundle-map-json-line">
                        <span className="ocr-ln-gutter">{item.num}</span>
                        <span className="ocr-ln-text">{item.text}</span>
                      </div>
                    ))}
                  </div>
                </>
              ) : (
                <div className="bundle-map-structured-parts" data-testid="bundle-map-structured-parts">
                  {schemaParts.length === 0 ? (
                    <div className="bundle-map-pane-empty">
                      <FileJson size={20} color="#64748b" />
                      <p>No parsed parts inside map.json yet.</p>
                    </div>
                  ) : (
                    schemaParts.map((pt: any, idx: number) => {
                      const pno = Number(pt.partIndex ?? pt.part_number ?? idx + 1);
                      const totP = Number(pt.totalParts ?? pt.total_parts ?? schemaParts.length);
                      const fname = String(pt.fileName || pt.file_name || `${bundleName}_part${pno}.md`);
                      const fCount = Number(pt.filesInPart ?? pt.files_in_part ?? 0);
                      const pLines = Number(pt.partTotalLines ?? pt.declared_lines ?? 0);
                      const pChars = Number(pt.partTotalChars ?? pt.declared_chars ?? 0);
                      const pSize =
                        pt.partSize ||
                        pt.part_size_label ||
                        formatBytesHuman(Number(pt.partSizeBytes ?? pt.part_size_bytes ?? 0));
                      const dirGroups: Array<Record<string, any>> = Array.isArray(pt.directoryStructure)
                        ? pt.directoryStructure
                        : Array.isArray(pt.directory_structure?.directories)
                        ? pt.directory_structure.directories
                        : [];
                      const isOpen = expandedJsonParts.has(pno);

                      return (
                        <div key={`map_json_pt_${pno}`} className="bundle-map-part-accordion">
                          <div
                            className="bundle-map-part-accordion-head"
                            onClick={() =>
                              setExpandedJsonParts(prev => {
                                const next = new Set(prev);
                                if (next.has(pno)) next.delete(pno);
                                else next.add(pno);
                                return next;
                              })
                            }
                          >
                            <div className="bundle-map-part-head-left">
                              {isOpen ? (
                                <ChevronDown size={13} color="#a78bfa" />
                              ) : (
                                <ChevronRight size={13} color="#64748b" />
                              )}
                              <FileText size={12} color="#a78bfa" />
                              <span className="bundle-map-part-fn">{fname}</span>
                            </div>
                            <div className="bundle-map-part-head-right">
                              <span className="bundle-map-part-pill">{fCount}f</span>
                              <span className="bundle-map-part-pill">{pLines.toLocaleString()}L</span>
                              <span className="bundle-map-part-pill">{pSize}</span>
                              {onSelectPart && (
                                <button
                                  type="button"
                                  className="bundle-map-open-part-btn"
                                  onClick={e => {
                                    e.stopPropagation();
                                    onSelectPart(pno, fname, totP);
                                  }}
                                  title={`Open ${fname} in Capture Workspace`}
                                >
                                  Open
                                </button>
                              )}
                            </div>
                          </div>

                          {isOpen && (
                            <div className="bundle-map-part-accordion-body">
                              <div className="bundle-map-part-meta-strip">
                                <span>Part {pno}/{totP}</span>
                                <span>•</span>
                                <span>Files: {fCount}</span>
                                <span>•</span>
                                <span>Lines: {pLines.toLocaleString()}</span>
                                <span>•</span>
                                <span>Chars: {pChars.toLocaleString()}</span>
                                <span>•</span>
                                <span>Size: {pSize}</span>
                              </div>
                              <div className="bundle-map-part-dirs">
                                {dirGroups.map((dg: any, dIdx: number) => {
                                  const dPath = String(dg.path || 'Root');
                                  const dFiles: Array<Record<string, any>> = Array.isArray(dg.files) ? dg.files : [];
                                  return (
                                    <div key={`dg_${pno}_${dIdx}`} className="bundle-map-dir-group">
                                      <div className="bundle-map-dir-label">{dPath}/</div>
                                      {dFiles.map((df: any, fIdx: number) => {
                                        const csi = df.code_scan_index || {};
                                        const fnum = Number(csi['#'] ?? fIdx + 1);
                                        const flines = Number(csi.lines ?? 0);
                                        const fbytes = Number(csi.bytes ?? 0);
                                        const sl = Number(df.startLine ?? 0);
                                        const el = Number(df.endLine ?? 0);
                                        return (
                                          <div key={`df_${pno}_${dIdx}_${fIdx}`} className="bundle-map-dir-file">
                                            <span className="bm-f-num">#{fnum}</span>
                                            <span className="bm-f-name" title={String(csi.path || df.name || '')}>
                                              {df.name}
                                            </span>
                                            <span className="bm-f-range">
                                              {sl > 0 ? `L${sl}–${el}` : ''}
                                            </span>
                                            <span className="bm-f-stats">
                                              {flines.toLocaleString()}L {formatBytesHuman(fbytes)}
                                            </span>
                                          </div>
                                        );
                                      })}
                                    </div>
                                  );
                                })}
                              </div>
                            </div>
                          )}
                        </div>
                      );
                    })
                  )}
                </div>
              )}
            </section>
          )}
        </div>
      )}
    </div>
  );
};
