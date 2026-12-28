import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import {
  FolderTree, FileCode, Search, CheckCircle2, AlertTriangle, XCircle,
  Save, RotateCw, Eye, Play, Sparkles, Terminal, Layers,
  GitCompare, Network, Code2, Link2, ScanLine
} from 'lucide-react';
import type {
  BundleAttributeAudit,
  CrossSurfaceAnalyzerTarget,
  CrossSurfaceLineSync,
  DiffFileEntry,
  FilenameRepair,
  HierarchicalLineMap,
  HierarchicalLineRecord,
  OcrAndCorrectionScores,
  ReproducedMarkdownRow,
  RootCauseAnalysisItem,
  StructuralAnomaly,
} from '../../types/dag';
import { SurfaceFlowConnector } from '../dag/SurfaceFlowConnector';
import { DualScoreDashboardBar, OcrDiffViewPanel, HierarchicalLineageMapPanel } from './OcrDiffAndLineagePanels';
import { ReproducedMdVfsBridgePanel } from './ReproducedMdVfsBridgePanel';
import { InlineMdAndScanSplitPanel } from '../common/InlineMdAndScanSplitPanel';
import { loadAnalyzerSandboxState, saveAnalyzerSandboxState } from '../../utils/workspaceStateStore';
import { SERVER_RESYNCED_EVENT } from '../../hooks/useBackendPolling';
import { normalizeRelPath } from '../../utils/formatters';
import { useLatestRef } from '../../hooks/useLatestRef';
import {
  buildSandboxPreviewHtml,
  findVfsFile,
  formatDiagCode,
  resolveFrameIdForLine,
  type CompilerDiagnostic,
  type LineLoupeData,
  type VfsFileEntry,
} from './analyzerHelpers';

export interface AnalyzerSandboxWorkspaceProps {
  apiBase: string;
  projectId?: string;
  isActive?: boolean;
  compactMode?: boolean;
  onDocumentUpdated?: () => void;
  initialTarget?: CrossSurfaceAnalyzerTarget | null;
  onClearInitialTarget?: () => void;
  onScoresUpdated?: (scores: OcrAndCorrectionScores | null) => void;
  onInspectSourceGutter?: (frameId: string, lineNumber: number, sourceLabel?: string) => void;
  onOpenFileAudit?: (file: VfsFileEntry) => void;
  syncedLineSelection?: CrossSurfaceLineSync | null;
  onLineSelectionChange?: (payload: Omit<CrossSurfaceLineSync, 'seq'>) => void;
}

interface CaptureLoupeBarProps {
  activeFile: VfsFileEntry;
  activePartNumber: number;
  resolvedActiveGutterLine: number;
  focusedFileLine: number;
  currentGlobalMdLine: number;
  resolvedActiveFrameId: string;
  currentLineRecord: HierarchicalLineRecord | null;
  loupeData: LineLoupeData | null;
  isLoadingLoupe: boolean;
  currentEditorLineText: string | undefined;
  onExpandInline: () => void;
  onReOcrCrop: () => void;
  onApplyReOcrPatch: () => void;
  onInspectSourceGutter?: (frameId: string, lineNumber: number, sourceLabel?: string) => void;
}

const CaptureLoupeBar: React.FC<CaptureLoupeBarProps> = ({
  activeFile, activePartNumber, resolvedActiveGutterLine, focusedFileLine, currentGlobalMdLine,
  resolvedActiveFrameId, currentLineRecord, loupeData, isLoadingLoupe, currentEditorLineText,
  onExpandInline, onReOcrCrop, onApplyReOcrPatch, onInspectSourceGutter,
}) => (
  <div className="capture-loupe-bar" data-testid="original-capture-loupe">
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '10px', flexWrap: 'wrap' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
        <span className="loupe-badge">
          LOUPE • P{activePartNumber}:Ln {resolvedActiveGutterLine} • File Ln {focusedFileLine} ➔ Bundle L{currentGlobalMdLine}
        </span>
        {resolvedActiveFrameId && (
          <span style={{ fontSize: '10.5px', color: '#8b949e', fontFamily: 'var(--font-mono)' }}>
            Frame: <strong style={{ color: '#58a6ff' }}>{resolvedActiveFrameId}</strong>
            {loupeData ? ` • Ink: ${loupeData.ink_pixels}px` : ''}
          </span>
        )}
        {currentLineRecord?.col0_risk && <span className="col0-risk-chip">COL-0 RISK</span>}
        {isLoadingLoupe && <RotateCw size={11} className="spin" color="#58a6ff" />}
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
        <button
          type="button"
          className="btn btn-sm btn-outline"
          onClick={onExpandInline}
          data-testid="loupe-expand-md-scan-btn"
          style={{ padding: '2px 8px', fontSize: '10px', color: '#00ff9d', borderColor: 'rgba(0, 255, 157, 0.45)' }}
          title="Expand inline Reproduced Markdown + Scanned Frame context right here without switching views"
        >
          <ScanLine size={10} />
          <span>View MD + Scanned Inline</span>
        </button>
        {onInspectSourceGutter && (
          <SurfaceFlowConnector
            variant="surface-jump"
            fromLabel={`File:${focusedFileLine}`}
            toLabel={`Gutter L${resolvedActiveGutterLine}`}
            isConnected={true}
            isActive={true}
            accentColor="#00ff9d"
            title="Jump to exact source image gutter line in OCR Line Inspector"
            onClick={() =>
              onInspectSourceGutter(
                resolvedActiveFrameId,
                resolvedActiveGutterLine,
                `${activeFile.normalized_path || activeFile.path}:${focusedFileLine}`
              )
            }
            testId="loupe-jump-to-gutter-connector"
          />
        )}
        <button
          type="button"
          className="btn btn-sm btn-outline"
          onClick={onReOcrCrop}
          disabled={isLoadingLoupe}
          style={{ padding: '2px 8px', fontSize: '10px', color: '#58a6ff', borderColor: '#58a6ff44' }}
        >
          <RotateCw size={10} />
          <span>Re-OCR Crop</span>
        </button>
        {loupeData?.re_transcribed_text && loupeData.re_transcribed_text !== currentEditorLineText && (
          <button type="button" className="btn btn-sm btn-primary" onClick={onApplyReOcrPatch} style={{ padding: '2px 8px', fontSize: '10px' }}>
            <Sparkles size={10} />
            <span>Apply Re-OCR Patch</span>
          </button>
        )}
      </div>
    </div>

    {loupeData?.cropped_data_url ? (
      <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginTop: '6px' }}>
        <img
          src={loupeData.cropped_data_url}
          alt={`Capture strip L${currentGlobalMdLine}`}
          onClick={onExpandInline}
          title="Click to expand inline Reproduced Markdown + Scanned Frame context"
          style={{ height: '32px', maxWidth: '460px', objectFit: 'contain', borderRadius: '4px', border: '1px solid #30363d', background: '#010409', cursor: 'pointer' }}
        />
        <div style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: '#c9d1d9', minWidth: 0, display: 'flex', flexDirection: 'column', gap: '1px' }}>
          {loupeData.current_ocr_text !== undefined && (
            <div style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
              Reproduced MD (G{resolvedActiveGutterLine}): <code style={{ color: '#38bdf8' }}>{loupeData.current_ocr_text || '(blank)'}</code>
            </div>
          )}
          <div style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            RapidOCR 2x: <code style={{ color: '#00ff9d' }}>{loupeData.rapidocr_text || '(blank)'}</code>
          </div>
        </div>
      </div>
    ) : (
      <div style={{ fontSize: '10.5px', color: '#8b949e', marginTop: '4px', fontFamily: 'var(--font-mono)' }}>
        Click any line in the editor or diff to inspect its original screenshot strip from{' '}
        <code>{resolvedActiveFrameId || 'captured frame'}</code>.
      </div>
    )}
  </div>
);

interface SandboxRightPaneProps {
  tab: 'diagnostics' | 'preview';
  compactMode?: boolean;
  onTabChange: (tab: 'diagnostics' | 'preview') => void;
  diagnostics: CompilerDiagnostic[];
  compilationSummary: any;
  vfsFilesCount: number;
  previewKey: number;
  sandboxSrcDoc: string;
  onReloadPreview: () => void;
  onSelectDiagnostic: (diag: CompilerDiagnostic) => void;
  onInspectSourceGutter?: (frameId: string, lineNumber: number, sourceLabel?: string) => void;
}

const SandboxRightPane: React.FC<SandboxRightPaneProps> = ({
  tab, compactMode = false, onTabChange, diagnostics, compilationSummary, vfsFilesCount,
  previewKey, sandboxSrcDoc, onReloadPreview, onSelectDiagnostic, onInspectSourceGutter,
}) => (
  <aside className="analyzer-right-pane" style={{ width: compactMode ? '260px' : '340px', flexShrink: 0 }}>
    <div className="panel-header" style={{ padding: '6px 10px' }}>
      <div className="ui-segmented">
        <button
          type="button"
          className={`ui-segmented-btn ${tab === 'diagnostics' ? 'active' : ''}`}
          onClick={() => onTabChange('diagnostics')}
          style={{ fontSize: '10.5px', padding: '2px 8px' }}
        >
          <Terminal size={11} color={diagnostics.length === 0 ? 'var(--color-primary)' : 'var(--color-danger)'} />
          <span>Diagnostics ({diagnostics.length})</span>
        </button>
        <button
          type="button"
          className={`ui-segmented-btn ${tab === 'preview' ? 'active' : ''}`}
          onClick={() => onTabChange('preview')}
          style={{ fontSize: '10.5px', padding: '2px 8px' }}
        >
          <Layers size={11} color="var(--color-primary)" />
          <span>Preview</span>
        </button>
      </div>

      {tab === 'diagnostics' ? (
        compilationSummary && (
          <span style={{ fontSize: '10px', color: 'var(--color-primary)', fontFamily: 'var(--font-mono)' }}>
            {compilationSummary.compilable_files ?? 0}/{compilationSummary.total_files ?? vfsFilesCount} OK
          </span>
        )
      ) : (
        <button type="button" className="ui-icon-btn" onClick={onReloadPreview} title="Refresh Sandbox Iframe">
          <RotateCw size={10} />
          <span>Reload</span>
        </button>
      )}
    </div>

    {tab === 'diagnostics' ? (
      <div className="diagnostics-list pane-scrollable-with-buffer">
        {diagnostics.length === 0 ? (
          <div style={{ padding: '24px 14px', textAlign: 'center', color: 'var(--color-primary)', fontSize: '11.5px', fontFamily: 'var(--font-mono)' }}>
            Zero TypeScript syntactic or semantic diagnostics
          </div>
        ) : (
          diagnostics.map((diag, idx) => {
            const diagCode = formatDiagCode(diag.code);
            const gutterLn = (diag as any).image_gutter_line || diag.global_md_line;
            return (
              <div
                key={`${diag.file}-${diag.line}-${diag.code}-${idx}`}
                className="diagnostic-card-item"
                onClick={() => onSelectDiagnostic(diag)}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '3px', gap: '6px' }}>
                  <span
                    style={{ color: '#fca5a5', fontWeight: 700, fontSize: '10.5px', fontFamily: 'var(--font-mono)', minWidth: 0, flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}
                    title={`${diagCode} • ${diag.file}:${diag.line}:${diag.column}`}
                  >
                    {diagCode} &middot; {diag.file.split('/').pop()}:{diag.line}:{diag.column}
                  </span>
                  {onInspectSourceGutter && diag.global_md_line ? (
                    <span style={{ flexShrink: 0 }}>
                      <SurfaceFlowConnector
                        variant="surface-jump"
                        fromLabel="TS"
                        toLabel={`G${gutterLn}`}
                        accentColor="#f87171"
                        onClick={(e) => {
                          e.stopPropagation();
                          onInspectSourceGutter(diag.frame_id || '', gutterLn, `${diagCode} ${diag.file}:${diag.line}`);
                        }}
                      />
                    </span>
                  ) : (
                    <span style={{ fontSize: '10px', color: 'var(--color-cyan)', fontFamily: 'var(--font-mono)', flexShrink: 0 }}>
                      G{gutterLn}
                    </span>
                  )}
                </div>
                <div style={{ fontSize: '11px', color: 'var(--text-secondary)', lineHeight: 1.35 }}>{diag.message}</div>
                {diag.snippet && (
                  <code style={{ display: 'block', marginTop: '4px', padding: '2px 6px', background: 'var(--bg-main)', borderRadius: '3px', fontSize: '10px', color: 'var(--text-muted)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {diag.snippet}
                  </code>
                )}
              </div>
            );
          })
        )}
      </div>
    ) : (
      <div style={{ flex: 1, position: 'relative', background: 'var(--bg-main)', overflow: 'hidden' }}>
        <iframe
          key={previewKey}
          title="Sandbox Live Preview"
          srcDoc={sandboxSrcDoc}
          sandbox="allow-scripts"
          style={{ width: '100%', height: '100%', border: 'none', display: 'block' }}
          data-testid="sandbox-preview-iframe"
        />
      </div>
    )}
  </aside>
);

export const AnalyzerSandboxWorkspace: React.FC<AnalyzerSandboxWorkspaceProps> = ({
  apiBase, projectId, isActive = true, compactMode = false, onDocumentUpdated, initialTarget, onClearInitialTarget,
  onScoresUpdated, onInspectSourceGutter, onOpenFileAudit, syncedLineSelection, onLineSelectionChange,
}) => {
  const effectivePid = projectId || 'default';
  const savedInit = useMemo(() => loadAnalyzerSandboxState(effectivePid), [effectivePid]);
  const [showVfsTree, setShowVfsTree] = useState<boolean>(() => !compactMode);
  const [showDiagnosticsPane, setShowDiagnosticsPane] = useState<boolean>(() => !compactMode);
  const [vfsFiles, setVfsFiles] = useState<VfsFileEntry[]>([]);
  const [diagnostics, setDiagnostics] = useState<CompilerDiagnostic[]>([]);
  const [compilationSummary, setCompilationSummary] = useState<any>(null);
  const [tagParseReport, setTagParseReport] = useState<any>(null);
  const [lineToFrameMap, setLineToFrameMap] = useState<Record<string, any>>({});
  const [hierarchicalLineMap, setHierarchicalLineMap] = useState<HierarchicalLineMap | null>(null);
  const [diffFiles, setDiffFiles] = useState<DiffFileEntry[]>([]);
  const [filenameRepairs, setFilenameRepairs] = useState<FilenameRepair[]>([]);
  const [structuralAnomalies, setStructuralAnomalies] = useState<StructuralAnomaly[]>([]);
  const [ocrScores, setOcrScores] = useState<OcrAndCorrectionScores | null>(null);
  const [bundleAttributeAudit, setBundleAttributeAudit] = useState<BundleAttributeAudit | null>(null);
  const [rootCauseAnalyses, setRootCauseAnalyses] = useState<RootCauseAnalysisItem[]>([]);

  const [centerViewMode, setCenterViewMode] = useState<'bridge' | 'editor' | 'diff' | 'lineage'>(() => savedInit.centerViewMode ?? 'bridge');
  const [activeCategoryFilter, setActiveCategoryFilter] = useState<string | null>(() => savedInit.activeCategoryFilter ?? null);
  const [selectedFilePath, setSelectedFilePath] = useState<string>(() => savedInit.selectedFilePath ?? '');
  const [editorLines, setEditorLines] = useState<string[]>([]);
  const [isDirty, setIsDirty] = useState(false);
  const [focusedFileLine, setFocusedFileLine] = useState<number>(() => savedInit.focusedFileLine ?? 1);
  const [selectedBundleLine, setSelectedBundleLine] = useState<number | null>(() => savedInit.selectedBundleLine ?? null);
  const [syncScrollToken, setSyncScrollToken] = useState<number>(0);
  const [userFileSelectToken, setUserFileSelectToken] = useState<number>(0);
  const [fileSearchQuery, setFileSearchQuery] = useState<string>(() => savedInit.fileSearchQuery ?? '');

  const [isLoadingWorkspace, setIsLoadingWorkspace] = useState(false);
  const [isRunningAnalyzerDag, setIsRunningAnalyzerDag] = useState(false);
  const [isSavingFile, setIsSavingFile] = useState(false);

  const [showLoupe, setShowLoupe] = useState<boolean>(() => savedInit.showLoupe ?? false);
  const [rightPaneTab, setRightPaneTab] = useState<'diagnostics' | 'preview'>('diagnostics');
  const [showInlineMdScanPanel, setShowInlineMdScanPanel] = useState<boolean>(() => savedInit.showInlineMdScanPanel ?? false);
  const [inlineMdScanPanelHeight, setInlineMdScanPanelHeight] = useState<number>(() => savedInit.inlineMdScanPanelHeight ?? 250);
  const [inlineScanViewMode, setInlineScanViewMode] = useState<'context' | 'full'>(() => savedInit.inlineScanViewMode ?? 'context');
  const [loupeData, setLoupeData] = useState<LineLoupeData | null>(null);
  const [isLoadingLoupe, setIsLoadingLoupe] = useState(false);

  const [previewKey, setPreviewKey] = useState(0);
  const [workspaceVersion, setWorkspaceVersion] = useState(0);
  const editorContainerRef = useRef<HTMLDivElement>(null);
  const vfsTreeRef = useRef<HTMLDivElement>(null);
  const [editorScrollTop, setEditorScrollTop] = useState<number>(() => savedInit.editorScrollTop ?? 0);
  const savedVfsTreeScrollTopRef = useRef<number>(savedInit.vfsTreeScrollTop ?? 0);
  const savedEditorScrollTopRef = useRef<number>(savedInit.editorScrollTop ?? 0);
  const prevEffectivePidRef = useRef<string>(effectivePid);
  const wasActiveRef = useRef<boolean>(isActive);
  const lastAppliedSyncSeqRef = useRef<number>(0);
  const pendingEditorSyncLineRef = useRef<number | null>(null);

  const isMountedRef = useRef(true);
  useEffect(() => {
    isMountedRef.current = true;
    return () => { isMountedRef.current = false; };
  }, []);

  const activeFile = useMemo(
    () => findVfsFile(vfsFiles, selectedFilePath) || vfsFiles[0] || null,
    [vfsFiles, selectedFilePath]
  );

  const onScoresUpdatedRef = useLatestRef(onScoresUpdated);
  const onDocumentUpdatedRef = useLatestRef(onDocumentUpdated);
  const onClearInitialTargetRef = useLatestRef(onClearInitialTarget);
  const onLineSelectionChangeRef = useLatestRef(onLineSelectionChange);
  const activeFileRef = useLatestRef(activeFile);
  const isDirtyRef = useLatestRef(isDirty);

  const workspaceAbortRef = useRef<AbortController | null>(null);
  const loupeAbortRef = useRef<AbortController | null>(null);
  const loadedWorkspaceKeyRef = useRef<string>('');
  const inFlightWorkspaceKeyRef = useRef<string>('');
  const loadedLoupeKeyRef = useRef<string>('');
  const inFlightLoupeKeyRef = useRef<string>('');

  // Restore saved UI state when switching between real projects
  useEffect(() => {
    const prevPid = prevEffectivePidRef.current;
    if (prevPid === effectivePid) return;
    prevEffectivePidRef.current = effectivePid;

    const restored = loadAnalyzerSandboxState(effectivePid);
    const isRealProjectSwitch = prevPid !== 'default' && effectivePid !== 'default' && prevPid !== effectivePid;
    if (!isRealProjectSwitch && Object.keys(restored).length === 0) return;

    if (isRealProjectSwitch || restored.centerViewMode !== undefined) setCenterViewMode(restored.centerViewMode ?? 'bridge');
    if (isRealProjectSwitch || restored.activeCategoryFilter !== undefined) setActiveCategoryFilter(restored.activeCategoryFilter ?? null);
    if (isRealProjectSwitch || restored.selectedFilePath !== undefined) setSelectedFilePath(restored.selectedFilePath ?? '');
    if (isRealProjectSwitch || restored.focusedFileLine !== undefined) setFocusedFileLine(restored.focusedFileLine ?? 1);
    if (isRealProjectSwitch || restored.selectedBundleLine !== undefined) setSelectedBundleLine(restored.selectedBundleLine ?? null);
    if (isRealProjectSwitch || restored.fileSearchQuery !== undefined) setFileSearchQuery(restored.fileSearchQuery ?? '');
    if (isRealProjectSwitch || restored.showLoupe !== undefined) setShowLoupe(restored.showLoupe ?? true);
    if (isRealProjectSwitch || restored.showInlineMdScanPanel !== undefined) setShowInlineMdScanPanel(restored.showInlineMdScanPanel ?? false);
    if (isRealProjectSwitch || restored.inlineMdScanPanelHeight !== undefined) setInlineMdScanPanelHeight(restored.inlineMdScanPanelHeight ?? 250);
    if (isRealProjectSwitch || restored.inlineScanViewMode !== undefined) setInlineScanViewMode(restored.inlineScanViewMode ?? 'context');
    if (isRealProjectSwitch || restored.vfsTreeScrollTop !== undefined) savedVfsTreeScrollTopRef.current = restored.vfsTreeScrollTop ?? 0;
    if (isRealProjectSwitch || restored.editorScrollTop !== undefined) savedEditorScrollTopRef.current = restored.editorScrollTop ?? 0;
  }, [effectivePid]);

  useEffect(() => {
    if (!projectId) return;
    saveAnalyzerSandboxState(effectivePid, {
      centerViewMode, activeCategoryFilter, selectedFilePath, focusedFileLine,
      selectedBundleLine, fileSearchQuery, showLoupe, showInlineMdScanPanel,
      inlineMdScanPanelHeight, inlineScanViewMode,
    });
  }, [
    effectivePid, projectId, centerViewMode, activeCategoryFilter, selectedFilePath,
    focusedFileLine, selectedBundleLine, fileSearchQuery, showLoupe,
    showInlineMdScanPanel, inlineMdScanPanelHeight, inlineScanViewMode,
  ]);

  const applyWorkspacePayload = useCallback((data: any) => {
    const files: VfsFileEntry[] = Array.isArray(data.vfs_files) ? data.vfs_files : [];
    setVfsFiles(files);
    const diags: CompilerDiagnostic[] =
      data.compiler_diagnostics || data.diagnostics || data.compilation_summary?.diagnostics || [];
    setDiagnostics(Array.isArray(diags) ? diags : []);
    setCompilationSummary(data.compilation_summary || null);
    setTagParseReport(data.tag_parse_report || null);
    setLineToFrameMap(
      data.global_md_line_to_frame ||
        data.global_md_line_to_frame_id ||
        data.line_to_frame_map?.by_md_line ||
        data.line_to_frame_map ||
        {}
    );
    setHierarchicalLineMap(data.hierarchical_line_map || null);
    setDiffFiles(Array.isArray(data.diff_files) ? data.diff_files : []);
    setFilenameRepairs(Array.isArray(data.filename_repairs) ? data.filename_repairs : []);
    setStructuralAnomalies(Array.isArray(data.structural_anomalies) ? data.structural_anomalies : []);
    setBundleAttributeAudit(data.bundle_attribute_audit?.extracted_files_count !== undefined ? data.bundle_attribute_audit : null);
    setRootCauseAnalyses(Array.isArray(data.root_cause_analyses) ? data.root_cause_analyses : []);
    const scoresObj: OcrAndCorrectionScores | null =
      data.ocr_and_correction_scores?.raw_ocr_score_pct !== undefined ? data.ocr_and_correction_scores : null;
    setOcrScores(scoresObj);
    onScoresUpdatedRef.current?.(scoresObj);
    setWorkspaceVersion((v) => v + 1);

    if (files.length > 0) {
      setSelectedFilePath((curr) => {
        const match = findVfsFile(files, curr);
        const chosen = match || files[0];
        if (!isDirtyRef.current || !match) {
          setEditorLines((chosen.content || '').split('\n'));
          setIsDirty(false);
        }
        return chosen.normalized_path || chosen.path;
      });
    }
  }, [onScoresUpdatedRef, isDirtyRef]);

  const fetchWorkspace = useCallback(
    async (force = false) => {
      const wsKey = `${apiBase}::${effectivePid}`;
      if (!force) {
        if (loadedWorkspaceKeyRef.current === wsKey) { setIsLoadingWorkspace(false); return; }
        if (inFlightWorkspaceKeyRef.current === wsKey) return;
      }
      workspaceAbortRef.current?.abort();
      const controller = new AbortController();
      workspaceAbortRef.current = controller;
      inFlightWorkspaceKeyRef.current = wsKey;

      setIsLoadingWorkspace(true);
      try {
        const res = await fetch(`${apiBase}/api/analyzer/workspace/${encodeURIComponent(effectivePid)}`, { signal: controller.signal });
        if (res.ok && !controller.signal.aborted && isMountedRef.current) {
          const data = await res.json();
          if (!controller.signal.aborted && isMountedRef.current) {
            loadedWorkspaceKeyRef.current = wsKey;
            applyWorkspacePayload(data);
          }
        }
      } catch {
        // Ignore aborts / transient network errors
      } finally {
        if (inFlightWorkspaceKeyRef.current === wsKey) inFlightWorkspaceKeyRef.current = '';
        if (workspaceAbortRef.current === controller && isMountedRef.current) setIsLoadingWorkspace(false);
      }
    },
    [apiBase, effectivePid, applyWorkspacePayload]
  );

  useEffect(() => {
    const wsKey = `${apiBase}::${effectivePid}`;
    if (loadedWorkspaceKeyRef.current !== wsKey && inFlightWorkspaceKeyRef.current !== wsKey) {
      loadedLoupeKeyRef.current = '';
      inFlightLoupeKeyRef.current = '';
    }
    fetchWorkspace(false);
  }, [apiBase, effectivePid, fetchWorkspace]);

  // Re-hydrate Analyzer VFS & diagnostics immediately after server reconnect/state-sync
  useEffect(() => {
    const onServerResynced = () => {
      loadedWorkspaceKeyRef.current = '';
      loadedLoupeKeyRef.current = '';
      void fetchWorkspace(true);
    };
    window.addEventListener(SERVER_RESYNCED_EVENT, onServerResynced);
    return () => window.removeEventListener(SERVER_RESYNCED_EVENT, onServerResynced);
  }, [fetchWorkspace]);

  const emitFileLineSync = useCallback(
    (
      file: VfsFileEntry,
      targetLine: number,
      bundleLineOverride: number | null,
      source: 'analyzer_reproduced_md' | 'analyzer_editor' = 'analyzer_reproduced_md'
    ) => {
      const cleanPath = normalizeRelPath(file.normalized_path || file.path);
      const lineRec = hierarchicalLineMap?.by_file?.[cleanPath]?.[String(targetLine)];
      const parts = hierarchicalLineMap?.parts || [];
      const partNum = lineRec?.part_number ?? file.part_number ?? 1;
      const partEntry = parts.find((p) => p.part_number === partNum);
      const partOffset = partEntry ? Math.max(0, (partEntry.bundle_start_line || 1) - 1) : 0;
      const contentStart = (file.start_md_line || file.tag_start_md_line || 1) + 1;
      const resolvedBundleLn = bundleLineOverride || lineRec?.bundle_line || (contentStart + Math.max(1, targetLine) - 1);
      const resolvedGutterLn = lineRec?.image_gutter_line || lineRec?.part_line || Math.max(1, resolvedBundleLn - partOffset);
      const resolvedFrameId = resolveFrameIdForLine(lineRec, resolvedBundleLn, resolvedGutterLn, lineToFrameMap, file.source_frame_ids);

      onLineSelectionChangeRef.current?.({
        source,
        projectId: effectivePid,
        frameId: resolvedFrameId || undefined,
        partNumber: partNum,
        partProjectId: (lineRec as any)?.part_project_id || partEntry?.project_id || undefined,
        gutterLine: resolvedGutterLn,
        bundleLine: resolvedBundleLn,
        filePath: cleanPath,
        fileLine: Math.max(1, targetLine),
      });
    },
    [effectivePid, hierarchicalLineMap, lineToFrameMap, onLineSelectionChangeRef]
  );

  const loadTargetFileIntoEditor = useCallback((file: VfsFileEntry) => {
    const nextPath = file.normalized_path || file.path;
    const isSameFile = activeFileRef.current && (activeFileRef.current.normalized_path || activeFileRef.current.path) === nextPath;
    setSelectedFilePath(nextPath);
    if (!isSameFile || !isDirtyRef.current) {
      setEditorLines((file.content || '').split('\n'));
      setIsDirty(false);
    }
    return nextPath;
  }, [activeFileRef, isDirtyRef]);

  const handleSelectFile = useCallback(
    (
      file: VfsFileEntry,
      targetLine = 1,
      nextViewMode?: 'bridge' | 'editor' | 'diff' | 'lineage',
      bundleLineOverride: number | null = null,
      emitSync = true
    ) => {
      loadTargetFileIntoEditor(file);
      setFocusedFileLine(targetLine);
      setSelectedBundleLine(bundleLineOverride);
      if (nextViewMode) setCenterViewMode(nextViewMode);
      if (emitSync) {
        setUserFileSelectToken((t) => t + 1);
        emitFileLineSync(file, targetLine, bundleLineOverride, nextViewMode === 'editor' ? 'analyzer_editor' : 'analyzer_reproduced_md');
      }
      const targetScrollTop = Math.max(0, (targetLine - 8) * 24);
      savedEditorScrollTopRef.current = targetScrollTop;
      setEditorScrollTop(targetScrollTop);
      setTimeout(() => {
        if (editorContainerRef.current) editorContainerRef.current.scrollTop = targetScrollTop;
        window.requestAnimationFrame(() => {
          document.getElementById(`monaco-line-${targetLine}`)?.scrollIntoView({ behavior: 'auto', block: 'center' });
        });
      }, 45);
    },
    [loadTargetFileIntoEditor, emitFileLineSync]
  );

  const scrollTreePathIntoView = (path: string) => {
    window.requestAnimationFrame(() => {
      const treeItem = vfsTreeRef.current?.querySelector(
        `[data-vfs-tree-path="${CSS.escape(normalizeRelPath(path))}"]`
      ) as HTMLElement | null;
      treeItem?.scrollIntoView({ block: 'nearest' });
    });
  };

  // Cross-surface navigation targets
  useEffect(() => {
    if (!initialTarget) return;
    if (initialTarget.projectId && initialTarget.projectId !== effectivePid) return;
    if (initialTarget.viewMode) setCenterViewMode(initialTarget.viewMode);

    const wsKey = `${apiBase}::${effectivePid}`;
    if (initialTarget.filePath && vfsFiles.length === 0) {
      if (isLoadingWorkspace || loadedWorkspaceKeyRef.current !== wsKey) return;
    }

    if (initialTarget.filePath && vfsFiles.length > 0) {
      const found = findVfsFile(vfsFiles, initialTarget.filePath, initialTarget.bundleLine, { fuzzy: true });
      if (found) {
        const matchedPath = normalizeRelPath(found.normalized_path || found.path);
        if (fileSearchQuery.trim() && !matchedPath.toLowerCase().includes(fileSearchQuery.trim().toLowerCase())) {
          setFileSearchQuery('');
        }
        handleSelectFile(found, initialTarget.fileLine || 1, initialTarget.viewMode, initialTarget.bundleLine ?? null, false);
        setSyncScrollToken((t) => t + 1);
        scrollTreePathIntoView(matchedPath);
      }
    }
    onClearInitialTargetRef.current?.();
  }, [apiBase, effectivePid, isLoadingWorkspace, initialTarget, vfsFiles, fileSearchQuery, handleSelectFile, onClearInitialTargetRef]);

  // Bidirectional line selection sync from OCR Line Inspector
  useEffect(() => {
    if (!syncedLineSelection || syncedLineSelection.source !== 'ocr_inspector') return;
    if (syncedLineSelection.seq <= lastAppliedSyncSeqRef.current || vfsFiles.length === 0) return;

    lastAppliedSyncSeqRef.current = syncedLineSelection.seq;

    const applySyncedFileTarget = (targetFile: VfsFileEntry, resolvedFileLine: number, resolvedBundleLine: number | null) => {
      const nextPath = loadTargetFileIntoEditor(targetFile);
      const clampedLine = Math.max(1, resolvedFileLine);
      setFocusedFileLine(clampedLine);
      setSelectedBundleLine(resolvedBundleLine);
      setSyncScrollToken((t) => t + 1);
      pendingEditorSyncLineRef.current = clampedLine;
      scrollTreePathIntoView(nextPath);
    };

    const parts = hierarchicalLineMap?.parts || [];
    const matchedPart =
      (syncedLineSelection.partNumber ? parts.find((p) => p.part_number === syncedLineSelection.partNumber) : undefined) ||
      (syncedLineSelection.partProjectId ? parts.find((p) => p.project_id === syncedLineSelection.partProjectId) : undefined) ||
      parts.find((p) => p.project_id === effectivePid) ||
      parts[0];

    const resolvedPartNum = syncedLineSelection.partNumber || matchedPart?.part_number || 1;
    const partOffset = matchedPart ? Math.max(0, (matchedPart.bundle_start_line || 1) - 1) : 0;
    const gutterLn = syncedLineSelection.gutterLine || 0;
    const resolvedBundleLn = syncedLineSelection.bundleLine || (gutterLn > 0 ? partOffset + gutterLn : 0);

    const matchedFile = findVfsFile(vfsFiles, syncedLineSelection.filePath, resolvedBundleLn, {
      bundleMargin: true,
      partNumber: resolvedPartNum,
      gutterLine: gutterLn,
      frameId: syncedLineSelection.frameId,
    });

    if (matchedFile) {
      const contentStart = (matchedFile.start_md_line || matchedFile.tag_start_md_line || 1) + 1;
      const totalFileLns = Math.max(1, matchedFile.actual_lines || (matchedFile.content || '').split('\n').length);
      let nextFileLine = 1;
      if (syncedLineSelection.fileLine && syncedLineSelection.fileLine > 0) {
        nextFileLine = Math.min(totalFileLns, syncedLineSelection.fileLine);
      } else if (resolvedBundleLn >= contentStart && resolvedBundleLn < contentStart + totalFileLns) {
        nextFileLine = resolvedBundleLn - contentStart + 1;
      } else if (resolvedBundleLn >= contentStart + totalFileLns) {
        nextFileLine = totalFileLns;
      }
      applySyncedFileTarget(matchedFile, nextFileLine, resolvedBundleLn > 0 ? resolvedBundleLn : null);
      return;
    }

    if (gutterLn > 0 || resolvedBundleLn > 0) {
      const params = new URLSearchParams();
      if (resolvedBundleLn > 0) params.set('bundle_line', String(resolvedBundleLn));
      else {
        params.set('part_number', String(resolvedPartNum));
        params.set('part_line', String(gutterLn));
      }
      fetch(`${apiBase}/api/analyzer/workspace/${encodeURIComponent(effectivePid)}/line-correlation?${params.toString()}`)
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {
          const rec = d?.correlation;
          if (!isMountedRef.current || !rec?.file_path) return;
          const found = findVfsFile(vfsFiles, rec.file_path);
          if (found) applySyncedFileTarget(found, Number(rec.file_line || 1), Number(rec.bundle_line || resolvedBundleLn || 0) || null);
        })
        .catch(() => {});
    }
  }, [syncedLineSelection, vfsFiles, hierarchicalLineMap, effectivePid, apiBase, loadTargetFileIntoEditor]);

  // Restore scroll positions or scroll synced editor line into view when keep-alive tab becomes active
  useEffect(() => {
    const becameActive = isActive && !wasActiveRef.current;
    wasActiveRef.current = isActive;
    if (!becameActive) return;

    const raf = window.requestAnimationFrame(() => {
      if (vfsTreeRef.current && savedVfsTreeScrollTopRef.current > 0) {
        vfsTreeRef.current.scrollTop = savedVfsTreeScrollTopRef.current;
      }
      if (centerViewMode === 'editor') {
        if (pendingEditorSyncLineRef.current) {
          const ln = pendingEditorSyncLineRef.current;
          pendingEditorSyncLineRef.current = null;
          document.getElementById(`monaco-line-${ln}`)?.scrollIntoView({ behavior: 'auto', block: 'center' });
        } else if (editorContainerRef.current && savedEditorScrollTopRef.current > 0) {
          editorContainerRef.current.scrollTop = savedEditorScrollTopRef.current;
        }
      }
    });
    return () => window.cancelAnimationFrame(raf);
  }, [isActive, centerViewMode]);

  const fetchLoupeForLine = useCallback(
    async (globalMdLine: number, runVlm = false, applyPatch = false, forceRefresh = false) => {
      if (!globalMdLine || globalMdLine <= 0) return;
      const loupeKey = `${effectivePid}:${globalMdLine}`;
      if (!forceRefresh && !runVlm && !applyPatch) {
        if (loadedLoupeKeyRef.current === loupeKey || inFlightLoupeKeyRef.current === loupeKey) return;
      }

      loupeAbortRef.current?.abort();
      const controller = new AbortController();
      loupeAbortRef.current = controller;
      inFlightLoupeKeyRef.current = loupeKey;

      setIsLoadingLoupe(true);
      try {
        const res = await fetch(`${apiBase}/api/analyzer/workspace/${encodeURIComponent(effectivePid)}/verify-line-from-frame`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          signal: controller.signal,
          body: JSON.stringify({ global_md_line: globalMdLine, run_vlm: runVlm, apply_patch: applyPatch }),
        });
        if (res.ok && !controller.signal.aborted && isMountedRef.current) {
          const data: LineLoupeData = await res.json();
          if (controller.signal.aborted || !isMountedRef.current) return;
          loadedLoupeKeyRef.current = loupeKey;
          setLoupeData(data);
          const curFile = activeFileRef.current;
          if (applyPatch && data.re_transcribed_text !== undefined && curFile) {
            const relIdx = globalMdLine - curFile.start_md_line;
            if (relIdx >= 0) {
              setEditorLines((prevLines) => {
                if (relIdx >= prevLines.length) return prevLines;
                const nextLines = [...prevLines];
                nextLines[relIdx] = data.re_transcribed_text;
                return nextLines;
              });
              setIsDirty(true);
            }
            onDocumentUpdatedRef.current?.();
          }
        }
      } catch {
        // Ignore aborts / missing frames on disk
      } finally {
        if (inFlightLoupeKeyRef.current === loupeKey) inFlightLoupeKeyRef.current = '';
        if (loupeAbortRef.current === controller && isMountedRef.current) setIsLoadingLoupe(false);
      }
    },
    [apiBase, effectivePid, activeFileRef, onDocumentUpdatedRef]
  );

  // On-demand per-file hierarchical lineage lookup
  const [fetchedFileLineMap, setFetchedFileLineMap] = useState<Record<string, HierarchicalLineRecord>>({});
  const activeFileKey = normalizeRelPath(activeFile?.normalized_path || activeFile?.path);
  const hasInlineFileMap = Boolean(activeFileKey && hierarchicalLineMap?.by_file?.[activeFileKey]);

  useEffect(() => {
    if (!activeFileKey) { setFetchedFileLineMap({}); return; }
    if (hasInlineFileMap) { setFetchedFileLineMap(hierarchicalLineMap?.by_file?.[activeFileKey] || {}); return; }
    let cancelled = false;
    fetch(`${apiBase}/api/analyzer/workspace/${encodeURIComponent(effectivePid)}/frame-correlations?file_path=${encodeURIComponent(activeFileKey)}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (!cancelled && isMountedRef.current && d?.file_lines) setFetchedFileLineMap(d.file_lines); })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [apiBase, effectivePid, activeFileKey, hasInlineFileMap, workspaceVersion, hierarchicalLineMap]);

  const activeFileLineMap = useMemo<Record<string, HierarchicalLineRecord>>(
    () => (activeFileKey ? hierarchicalLineMap?.by_file?.[activeFileKey] || fetchedFileLineMap || {} : {}),
    [activeFileKey, hierarchicalLineMap, fetchedFileLineMap]
  );

  const currentLineRecord: HierarchicalLineRecord | null = activeFileLineMap[String(focusedFileLine)] || null;
  const currentGlobalMdLine = selectedBundleLine || currentLineRecord?.bundle_line || (activeFile ? activeFile.start_md_line + focusedFileLine : 0);
  const activePartNumber = currentLineRecord?.part_number ?? activeFile?.part_number ?? 1;
  const activePartEntry = useMemo(() => {
    const parts = hierarchicalLineMap?.parts || [];
    return parts.find((p) => p.part_number === activePartNumber) || parts[0] || null;
  }, [hierarchicalLineMap, activePartNumber]);
  const activePartOffset = activePartEntry ? Math.max(0, (activePartEntry.bundle_start_line || 1) - 1) : 0;
  const resolvedActiveGutterLine =
    currentLineRecord?.image_gutter_line ||
    currentLineRecord?.part_line ||
    (currentGlobalMdLine > 0 ? Math.max(1, currentGlobalMdLine - activePartOffset) : 1);

  const resolvedActiveFrameId = useMemo(() => {
    if (loupeData && loupeData.global_md_line === currentGlobalMdLine && loupeData.frame_id) return loupeData.frame_id;
    return (
      resolveFrameIdForLine(currentLineRecord, currentGlobalMdLine, resolvedActiveGutterLine, lineToFrameMap, activeFile?.source_frame_ids) ||
      loupeData?.frame_id ||
      ''
    );
  }, [loupeData, currentGlobalMdLine, currentLineRecord, lineToFrameMap, activeFile?.source_frame_ids, resolvedActiveGutterLine]);

  const gutterToFileLineMap = useMemo(() => {
    const map = new Map<number, number>();
    for (const [flKey, rec] of Object.entries(activeFileLineMap)) {
      const fl = Number(flKey);
      const gl = rec?.image_gutter_line || rec?.part_line;
      if (fl > 0 && gl && gl > 0) map.set(gl, fl);
    }
    if (map.size === 0 && activeFile) {
      const contentStart = (activeFile.start_md_line || activeFile.tag_start_md_line || 1) + 1;
      const total = Math.max(activeFile.actual_lines || 0, editorLines.length);
      for (let fl = Math.max(1, focusedFileLine - 40); fl <= Math.min(total, focusedFileLine + 40); fl++) {
        map.set(Math.max(1, contentStart + fl - 1 - activePartOffset), fl);
      }
    }
    return map;
  }, [activeFileLineMap, activeFile, editorLines.length, focusedFileLine, activePartOffset]);

  const handleSelectInlineDockGutterLine = useCallback(
    (clickedGutterLn: number, clickedFrameId: string) => {
      const targetBundleLn = activePartOffset + clickedGutterLn;
      setSelectedBundleLine(targetBundleLn);
      const curFile = activeFileRef.current;
      let resolvedFl: number | null = gutterToFileLineMap.get(clickedGutterLn) ?? null;
      if (resolvedFl === null && curFile) {
        const contentStart = (curFile.start_md_line || curFile.tag_start_md_line || 1) + 1;
        const maxFl = Math.max(curFile.actual_lines || 0, editorLines.length);
        const rel = targetBundleLn - contentStart + 1;
        if (rel >= 1 && rel <= maxFl) resolvedFl = rel;
      }
      if (resolvedFl !== null) {
        setFocusedFileLine(resolvedFl);
        window.setTimeout(() => {
          document.getElementById(`monaco-line-${resolvedFl}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }, 30);
      }
      setSyncScrollToken((t) => t + 1);
      onLineSelectionChangeRef.current?.({
        source: 'analyzer_reproduced_md',
        projectId: effectivePid,
        frameId: clickedFrameId || undefined,
        partNumber: activePartNumber,
        partProjectId: activePartEntry?.project_id || undefined,
        gutterLine: clickedGutterLn,
        bundleLine: targetBundleLn,
        filePath: activeFileKey || undefined,
        fileLine: resolvedFl,
      });
    },
    [activePartOffset, gutterToFileLineMap, editorLines.length, effectivePid, activePartNumber, activePartEntry?.project_id, activeFileKey, activeFileRef, onLineSelectionChangeRef]
  );

  useEffect(() => {
    if (isActive && (showLoupe || showInlineMdScanPanel) && currentGlobalMdLine > 0) {
      const t = window.setTimeout(() => fetchLoupeForLine(currentGlobalMdLine, false, false, false), 150);
      return () => window.clearTimeout(t);
    }
  }, [isActive, showLoupe, showInlineMdScanPanel, currentGlobalMdLine, fetchLoupeForLine]);

  const handleReproducedMdRowSelect = useCallback(
    (row: ReproducedMarkdownRow, filePath: string) => {
      setSelectedBundleLine(row.bundle_line > 0 ? row.bundle_line : null);
      if (row.file_line != null && row.file_line > 0) setFocusedFileLine(row.file_line);
      onLineSelectionChangeRef.current?.({
        source: 'analyzer_reproduced_md',
        projectId: effectivePid,
        frameId: row.frame_id || undefined,
        partNumber: row.part_number,
        partProjectId: row.part_project_id || undefined,
        gutterLine: row.image_gutter_line || row.part_line,
        bundleLine: row.bundle_line,
        filePath,
        fileLine: row.file_line,
      });
    },
    [effectivePid, onLineSelectionChangeRef]
  );

  const handleUserSelectEditorLine = useCallback(
    (fileLn: number, rec: HierarchicalLineRecord | undefined, globalLn: number) => {
      setFocusedFileLine(fileLn);
      setSelectedBundleLine(globalLn > 0 ? globalLn : null);
      onLineSelectionChangeRef.current?.({
        source: 'analyzer_editor',
        projectId: effectivePid,
        frameId: rec?.frame_id || undefined,
        partNumber: rec?.part_number ?? activeFileRef.current?.part_number,
        partProjectId: (rec as any)?.part_project_id || undefined,
        gutterLine: rec?.image_gutter_line || rec?.part_line || globalLn,
        bundleLine: rec?.bundle_line || globalLn,
        filePath: activeFileKey || undefined,
        fileLine: fileLn,
      });
    },
    [effectivePid, activeFileKey, activeFileRef, onLineSelectionChangeRef]
  );

  const handleOpenPathInView = useCallback(
    (fp: string, fln = 1, mode: 'bridge' | 'editor' | 'diff' | 'lineage') => {
      const target = findVfsFile(vfsFiles, fp);
      if (target) handleSelectFile(target, fln, mode);
    },
    [vfsFiles, handleSelectFile]
  );

  const handleInspectLoupeFromChild = useCallback(
    (mdLn: number, fp: string, fln: number) => {
      const target = findVfsFile(vfsFiles, fp);
      if (target) {
        loadTargetFileIntoEditor(target);
        setFocusedFileLine(fln);
      }
      setShowLoupe(true);
      fetchLoupeForLine(mdLn, false, false);
    },
    [vfsFiles, loadTargetFileIntoEditor, fetchLoupeForLine]
  );

  const handleRunAnalyzerPipeline = async () => {
    setIsRunningAnalyzerDag(true);
    try {
      const res = await fetch(`${apiBase}/api/analyzer/workspace/${encodeURIComponent(effectivePid)}/run-pre-compile-fixes`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ project_id: effectivePid }),
      });
      if (res.ok) {
        const data = await res.json();
        loadedLoupeKeyRef.current = '';
        inFlightLoupeKeyRef.current = '';
        applyWorkspacePayload(data);
        setPreviewKey((k) => k + 1);
      }
    } finally {
      setIsRunningAnalyzerDag(false);
    }
  };

  const handleSaveFile = async (overrideLines?: string[]) => {
    if (!activeFile) return;
    setIsSavingFile(true);
    try {
      const res = await fetch(`${apiBase}/api/analyzer/workspace/${encodeURIComponent(effectivePid)}/file`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: activeFile.normalized_path || activeFile.path, content: (overrideLines || editorLines).join('\n') }),
      });
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data.vfs_files)) setVfsFiles(data.vfs_files);
        if (Array.isArray(data.diagnostics)) setDiagnostics(data.diagnostics);
        if (data.compilation_summary) setCompilationSummary(data.compilation_summary);
        setIsDirty(false);
        setPreviewKey((k) => k + 1);
        onDocumentUpdated?.();
      }
    } finally {
      setIsSavingFile(false);
    }
  };

  const diagnosticsByFile = useMemo(() => {
    const map = new Map<string, CompilerDiagnostic[]>();
    for (const d of diagnostics) {
      const key = normalizeRelPath(d.file);
      const list = map.get(key) || [];
      list.push(d);
      map.set(key, list);
    }
    return map;
  }, [diagnostics]);

  const activeFileDiagnosticsByLine = useMemo(() => {
    const map = new Map<number, CompilerDiagnostic[]>();
    if (!activeFileKey) return map;
    for (const d of diagnosticsByFile.get(activeFileKey) || []) {
      const ln = d.line || 1;
      const arr = map.get(ln) || [];
      arr.push(d);
      map.set(ln, arr);
    }
    return map;
  }, [activeFileKey, diagnosticsByFile]);

  const filteredVfsFiles = useMemo(() => {
    const q = fileSearchQuery.trim().toLowerCase();
    return q ? vfsFiles.filter((f) => (f.normalized_path || f.path).toLowerCase().includes(q)) : vfsFiles;
  }, [vfsFiles, fileSearchQuery]);

  const sandboxSrcDoc = useMemo(
    () => buildSandboxPreviewHtml({ vfsFiles, editorLines, activeFile, errorCount: diagnostics.length }),
    [vfsFiles, editorLines, activeFile, diagnostics.length]
  );

  const diffChangedCount = ocrScores?.counts?.changed_lines ?? diffFiles.reduce((a, b) => a + b.changed_lines_count, 0);

  return (
    <div className="analyzer-sandbox-workspace" data-testid="analyzer-sandbox-workspace">
      {/* Left Pane: VFS File Tree (collapsible in simultaneous mode since Left Explorer already lists every file) */}
      {showVfsTree && (
      <aside className="analyzer-left-pane" style={{ width: compactMode ? '210px' : '260px', flexShrink: 0 }}>
        <div className="panel-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
            <FolderTree size={13} color="#38bdf8" />
            <span>VFS File Tree ({vfsFiles.length})</span>
          </div>
          <button
            type="button"
            className="btn btn-sm btn-primary"
            onClick={handleRunAnalyzerPipeline}
            disabled={isRunningAnalyzerDag}
            data-testid="run-precompile-check-btn"
            style={{ padding: '2px 8px', fontSize: '10px' }}
            title="Run Phase III: Pre-Compile OCR Auto-Fix, Part→File→Gutter Lineage, TS AST Compile Check & Dual Scoring"
          >
            {isRunningAnalyzerDag ? <RotateCw size={10} className="spin" /> : <Play size={10} />}
            <span>{isRunningAnalyzerDag ? 'Running...' : 'Pre-Fix & Check'}</span>
          </button>
        </div>

        <div className="filter-bar" style={{ padding: '6px 10px' }}>
          <Search size={12} color="#8b949e" />
          <input
            type="text"
            className="search-input"
            placeholder="Filter VFS files..."
            value={fileSearchQuery}
            onChange={(e) => setFileSearchQuery(e.target.value)}
            style={{ padding: '4px 8px', fontSize: '11px' }}
          />
        </div>

        {tagParseReport && (
          <details className="ui-disclosure" style={{ margin: '6px 6px 2px', borderRadius: '6px' }}>
            <summary className="ui-disclosure-summary" style={{ padding: '4px 8px', fontSize: '10px', fontFamily: 'var(--font-mono)' }}>
              <span>
                Markers {tagParseReport.markers_summary?.paired_markers_count ?? tagParseReport.total_files ?? 0}/{tagParseReport.markers_summary?.total_start_markers ?? tagParseReport.total_files ?? 0}
              </span>
              <span style={{ color: 'var(--color-primary)' }}>{tagParseReport.repaired_tags_count ?? 0} healed</span>
            </summary>
            {tagParseReport.distinct_metrics_summary && (
              <div className="ui-disclosure-body" style={{ display: 'flex', justifyContent: 'space-between', fontSize: '9.5px', fontFamily: 'var(--font-mono)', padding: '5px 8px', color: 'var(--text-muted)' }}>
                <span>Size <strong>{tagParseReport.distinct_metrics_summary.size_matched_count}/{tagParseReport.distinct_metrics_summary.total_files}</strong></span>
                <span>Lines <strong>{tagParseReport.distinct_metrics_summary.lines_matched_count}/{tagParseReport.distinct_metrics_summary.total_files}</strong></span>
                <span>Chars <strong>{tagParseReport.distinct_metrics_summary.chars_matched_count}/{tagParseReport.distinct_metrics_summary.total_files}</strong></span>
              </div>
            )}
          </details>
        )}

        <div
          ref={vfsTreeRef}
          className="vfs-file-list pane-scrollable-with-buffer"
          onScroll={(e) => {
            savedVfsTreeScrollTopRef.current = e.currentTarget.scrollTop;
            saveAnalyzerSandboxState(effectivePid, { vfsTreeScrollTop: e.currentTarget.scrollTop });
          }}
        >
          {isLoadingWorkspace && vfsFiles.length === 0 ? (
            <div style={{ padding: '24px 12px', textAlign: 'center', color: '#8b949e', fontSize: '11px' }}>Loading VFS workspace...</div>
          ) : filteredVfsFiles.length === 0 ? (
            <div style={{ padding: '24px 14px', textAlign: 'center', color: '#8b949e', fontSize: '11.5px' }}>
              <p style={{ marginBottom: '8px' }}>No VFS files parsed yet.</p>
              <button type="button" className="btn btn-sm btn-primary" onClick={handleRunAnalyzerPipeline} disabled={isRunningAnalyzerDag} style={{ margin: '0 auto' }}>
                <Sparkles size={11} />
                <span>Extract VFS from Markdown</span>
              </button>
            </div>
          ) : (
            filteredVfsFiles.map((file) => {
              const normPath = normalizeRelPath(file.normalized_path || file.path);
              const isSelected = normPath === normalizeRelPath(selectedFilePath);
              const fileDiags = diagnosticsByFile.get(normPath) || [];
              const hasErrors = fileDiags.length > 0;
              const isTagHealed = file.tag_status && file.tag_status !== 'valid' && file.tag_status !== 'ok';

              return (
                <div key={normPath} data-vfs-tree-path={normPath} className={`vfs-file-item ${isSelected ? 'active' : ''}`} onClick={() => handleSelectFile(file, 1)}>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '6px', width: '100%' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '6px', minWidth: 0, flex: 1 }}>
                      <FileCode size={12} color={hasErrors ? 'var(--color-danger)' : isSelected ? 'var(--color-primary)' : 'var(--color-cyan)'} style={{ flexShrink: 0 }} />
                      <span
                        style={{ fontSize: '11.5px', fontFamily: 'var(--font-mono)', color: isSelected ? 'var(--text-main)' : 'var(--text-secondary)', fontWeight: isSelected ? 600 : 400, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}
                        title={
                          `${normPath}\n` +
                          `• Size: ${file.actual_size ?? 0}/${file.expected_size ?? file.size ?? 0}B · Lines: ${file.actual_lines}/${file.expected_lines} · Chars: ${file.actual_chars ?? 0}/${file.expected_chars ?? 0}\n` +
                          ((file.pre_compile_fixes_count ?? 0) > 0 ? `• Pre-compile fixes: ${file.pre_compile_fixes_count}` : '• Clean extraction')
                        }
                      >
                        {normPath}
                      </span>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px', flexShrink: 0 }}>
                      {(file.pre_compile_fixes_count ?? 0) > 0 && (
                        <span
                          style={{ fontSize: '9px', fontFamily: 'var(--font-mono)', color: 'var(--text-muted)', cursor: 'pointer' }}
                          title={`${file.pre_compile_fixes_count} pre-compile OCR fix(es) — click for diff`}
                          onClick={(e) => { e.stopPropagation(); handleSelectFile(file, 1, 'diff'); }}
                        >
                          Δ{file.pre_compile_fixes_count}
                        </span>
                      )}
                      {hasErrors ? (
                        <span className="vfs-status-badge error" title={`${fileDiags.length} TS Compiler Error(s)`}>
                          <XCircle size={10} /><span>{fileDiags.length}</span>
                        </span>
                      ) : isTagHealed ? (
                        <span className="vfs-status-badge healed" title={`Tag status: ${file.tag_status}`}><AlertTriangle size={10} /></span>
                      ) : (
                        <CheckCircle2 size={11} color="var(--color-primary)" style={{ opacity: 0.7 }} />
                      )}
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </aside>
      )}

      {/* Center Pane: Dual Score Dashboard + 4-Tab Switcher + Loupe + Surface + Inline MD/Scan Dock */}
      <main className="analyzer-center-pane">
        <DualScoreDashboardBar
          scores={ocrScores}
          activeCategoryFilter={activeCategoryFilter}
          onSelectCategoryFilter={setActiveCategoryFilter}
          onJumpToDiff={() => setCenterViewMode('diff')}
        />

        <div className="panel-header analyzer-center-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap', minWidth: 0 }}>
            <button
              type="button"
              className="ui-icon-btn"
              onClick={() => setShowVfsTree((v) => !v)}
              data-testid="analyzer-toggle-vfs-tree-btn"
              style={showVfsTree ? { color: 'var(--color-cyan)', borderColor: 'rgba(56, 189, 248, 0.4)', background: 'rgba(56, 189, 248, 0.1)' } : undefined}
              title={showVfsTree ? 'Hide internal VFS tree' : `Show VFS file tree (${vfsFiles.length} files)`}
            >
              <FolderTree size={11} />
              <span>VFS ({vfsFiles.length})</span>
            </button>
            <div className="analyzer-mode-tabs" role="tablist" aria-label="Analyzer Views">
              {([
                { id: 'bridge', label: compactMode ? 'Bridge' : 'MD ↔ VFS Bridge', icon: Link2, count: rootCauseAnalyses.length || null, countCls: 'amber' },
                { id: 'editor', label: compactMode ? 'Editor' : 'VFS Editor', icon: Code2, count: null, countCls: '' },
                { id: 'diff', label: compactMode ? 'Diff' : 'OCR Diff', icon: GitCompare, count: diffFiles.length > 0 ? diffChangedCount : null, countCls: 'emerald' },
                { id: 'lineage', label: compactMode ? 'Lineage' : 'Lineage Map', icon: Network, count: (hierarchicalLineMap?.bundle?.total_parts ?? 0) > 0 ? `${hierarchicalLineMap?.bundle?.total_parts}P` : null, countCls: 'purple' },
              ] as const).map((t) => {
                const Icon = t.icon;
                return (
                  <button
                    key={t.id}
                    type="button"
                    role="tab"
                    aria-selected={centerViewMode === t.id}
                    className={`analyzer-mode-tab ${centerViewMode === t.id ? 'active' : ''}`}
                    onClick={() => setCenterViewMode(t.id)}
                    data-testid={`analyzer-tab-${t.id}`}
                  >
                    <Icon size={11} />
                    <span>{t.label}</span>
                    {t.count !== null && <span className={`analyzer-tab-count ${t.countCls}`}>{t.count}</span>}
                  </button>
                );
              })}
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '5px', flexShrink: 0 }}>
            {!compactMode && (
              <button
                type="button"
                className="ui-icon-btn"
                onClick={() => setShowInlineMdScanPanel((v) => !v)}
                data-testid="toggle-inline-md-scan-btn"
                style={showInlineMdScanPanel ? { color: 'var(--color-primary)', borderColor: 'var(--color-primary-border)', background: 'var(--color-primary-soft)' } : { color: 'var(--color-primary)' }}
                title="View Reproduced Markdown & Associated Scanned Line side-by-side inline without switching views"
              >
                <ScanLine size={11} />
                <span>MD + Scanned</span>
              </button>
            )}
            <button
              type="button"
              className="ui-icon-btn"
              onClick={() => {
                if (showInlineMdScanPanel) { setShowInlineMdScanPanel(false); setShowLoupe(true); }
                else setShowLoupe((v) => !v);
              }}
              style={showLoupe && !showInlineMdScanPanel ? { color: 'var(--color-cyan)', borderColor: 'rgba(96, 165, 250, 0.4)', background: 'var(--color-cyan-soft)' } : undefined}
              title="Toggle compact Original Screen Capture Loupe for currently focused line"
            >
              <Eye size={11} />
              <span>Loupe</span>
            </button>
            {!compactMode && onOpenFileAudit && activeFile && (
              <button
                type="button"
                className="ui-icon-btn"
                data-testid="analyzer-open-file-audit-drawer-btn"
                onClick={() => onOpenFileAudit(activeFile)}
                style={{ color: '#34d399', borderColor: 'rgba(52, 211, 153, 0.35)', background: 'rgba(16, 185, 129, 0.1)' }}
                title="Open File Audit & Source PNG Proof"
              >
                <CheckCircle2 size={11} />
                <span>File Audit</span>
              </button>
            )}
            <button
              type="button"
              className="ui-icon-btn"
              onClick={() => setShowDiagnosticsPane((v) => !v)}
              data-testid="analyzer-toggle-diagnostics-btn"
              style={
                showDiagnosticsPane
                  ? { color: diagnostics.length > 0 ? '#fca5a5' : 'var(--color-primary)', borderColor: diagnostics.length > 0 ? 'rgba(248, 113, 113, 0.45)' : 'var(--color-primary-border)', background: diagnostics.length > 0 ? 'rgba(248, 113, 113, 0.12)' : 'var(--color-primary-soft)' }
                  : diagnostics.length > 0
                    ? { color: '#fca5a5', borderColor: 'rgba(248, 113, 113, 0.35)' }
                    : undefined
              }
              title={showDiagnosticsPane ? 'Hide AST Diagnostics & Preview pane' : `Show AST Diagnostics (${diagnostics.length}) & Live Sandbox Preview`}
            >
              <Terminal size={11} />
              <span>AST ({diagnostics.length})</span>
            </button>
            <button
              type="button"
              className="btn btn-sm btn-primary"
              onClick={() => handleSaveFile()}
              disabled={!activeFile || isSavingFile}
              style={{ padding: '2px 8px', fontSize: '10.5px', height: '22px' }}
              title="Save edits to Sandbox VFS + state.document_lines and run incremental TypeScript AST check"
            >
              <Save size={11} />
              <span>{isSavingFile ? 'Validating...' : (compactMode ? 'Save' : 'Save & Check AST')}</span>
            </button>
          </div>
        </div>

        {centerViewMode === 'editor' && activeFile && (
          <div className="ui-compact-bar" style={{ padding: '3px 10px', fontFamily: 'var(--font-mono)', fontSize: '10.5px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', minWidth: 0 }}>
              <span style={{ color: 'var(--text-main)', fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {activeFile.normalized_path || activeFile.path}
              </span>
              {(activeFile.ext || activeFile.path) && (
                <span className="ui-pill" style={{ fontSize: '9px', padding: '0 5px', textTransform: 'uppercase', opacity: 0.85 }} title={`File type: ${activeFile.ext || activeFile.path.split('/').pop()}`}>
                  {(activeFile.ext || '').replace(/^\./, '') || activeFile.path.split('/').pop()}
                </span>
              )}
              {activeFile.renamed_from && (
                <span className="ocr-renamed-pill" title={`Auto-repaired from OCR filename ${activeFile.renamed_from}`}>from {activeFile.renamed_from}</span>
              )}
              {isDirty && <span style={{ color: 'var(--color-warning)', fontWeight: 700 }}>&bull; Modified</span>}
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexShrink: 0, color: 'var(--text-muted)', fontSize: '10px' }}>
              <span title={`Tracked CODESCAN boundaries: START L${activeFile.tag_start_md_line ?? activeFile.start_md_line} -> END L${activeFile.end_md_line}`}>
                P{activeFile.part_number ?? 1} &middot; MD L{activeFile.tag_start_md_line ?? activeFile.start_md_line}&ndash;{activeFile.end_md_line}
              </span>
              {activeFile.tag_status !== 'generated' && (
                <span
                  className={`ui-pill ${activeFile.lines_matches ? 'ui-pill-primary' : 'ui-pill-warning'}`}
                  style={{ fontSize: '9.5px', padding: '0 5px' }}
                  title={`Size: ${activeFile.actual_size ?? 0}/${activeFile.expected_size ?? activeFile.size ?? 0}B · Lines: ${activeFile.actual_lines}/${activeFile.expected_lines} · Chars: ${activeFile.actual_chars ?? 0}/${activeFile.expected_chars ?? 0}`}
                >
                  {activeFile.actual_lines}/{activeFile.expected_lines}L
                </span>
              )}
            </div>
          </div>
        )}

        {showLoupe && !showInlineMdScanPanel && activeFile && (
          <CaptureLoupeBar
            activeFile={activeFile}
            activePartNumber={activePartNumber}
            resolvedActiveGutterLine={resolvedActiveGutterLine}
            focusedFileLine={focusedFileLine}
            currentGlobalMdLine={currentGlobalMdLine}
            resolvedActiveFrameId={resolvedActiveFrameId}
            currentLineRecord={currentLineRecord}
            loupeData={loupeData}
            isLoadingLoupe={isLoadingLoupe}
            currentEditorLineText={editorLines[focusedFileLine - 1]}
            onExpandInline={() => setShowInlineMdScanPanel(true)}
            onReOcrCrop={() => fetchLoupeForLine(currentGlobalMdLine, true, false)}
            onApplyReOcrPatch={() => fetchLoupeForLine(currentGlobalMdLine, false, true)}
            onInspectSourceGutter={onInspectSourceGutter}
          />
        )}

        {centerViewMode === 'bridge' ? (
          <ReproducedMdVfsBridgePanel
            apiBase={apiBase}
            projectId={effectivePid}
            isActive={isActive}
            activeFilePath={activeFile ? activeFile.normalized_path || activeFile.path : ''}
            focusedFileLine={focusedFileLine}
            selectedBundleLine={selectedBundleLine}
            syncScrollToken={syncScrollToken}
            userFileSelectToken={userFileSelectToken}
            onFocusFileLine={setFocusedFileLine}
            onReproducedMdRowSelect={handleReproducedMdRowSelect}
            onResolvedMdSelection={handleReproducedMdRowSelect}
            attributeAudit={bundleAttributeAudit}
            rootCauseAnalyses={rootCauseAnalyses}
            onSelectFilePath={(fp, fln = 1) => handleOpenPathInView(fp, fln, 'bridge')}
            onOpenFileInDiff={(fp, fln = 1) => handleOpenPathInView(fp, fln, 'diff')}
            onInspectLoupe={handleInspectLoupeFromChild}
            onInspectSourceGutter={onInspectSourceGutter}
          />
        ) : centerViewMode === 'diff' ? (
          <OcrDiffViewPanel
            projectId={effectivePid}
            diffFiles={diffFiles}
            filenameRepairs={filenameRepairs}
            structuralAnomalies={structuralAnomalies}
            scores={ocrScores}
            activeFilePath={activeFile ? activeFile.normalized_path || activeFile.path : ''}
            activeCategoryFilter={activeCategoryFilter}
            onClearCategoryFilter={() => setActiveCategoryFilter(null)}
            onOpenFileInEditor={(fp, fln) => handleOpenPathInView(fp, fln, 'editor')}
            onInspectLoupe={handleInspectLoupeFromChild}
            onInspectSourceGutter={onInspectSourceGutter}
          />
        ) : centerViewMode === 'lineage' ? (
          <HierarchicalLineageMapPanel
            hierarchicalLineMap={hierarchicalLineMap}
            scores={ocrScores}
            onOpenFile={(fp, fln, mode) => handleOpenPathInView(fp, fln, mode)}
            onInspectSourceGutter={onInspectSourceGutter}
          />
        ) : (
          <div
            ref={editorContainerRef}
            className="monaco-vfs-editor pane-scrollable-with-buffer"
            data-testid="monaco-vfs-editor"
            onScroll={(e) => {
              const nextTop = e.currentTarget.scrollTop;
              savedEditorScrollTopRef.current = nextTop;
              setEditorScrollTop(nextTop);
              saveAnalyzerSandboxState(effectivePid, { editorScrollTop: nextTop });
            }}
          >
            {!activeFile ? (
              <div style={{ padding: '40px', textAlign: 'center', color: '#8b949e' }}>Select a file from the VFS tree to inspect and edit in Monaco.</div>
            ) : (() => {
              const isVirtualized = editorLines.length > 350;
              const edRowH = 24;
              const edStart = isVirtualized ? Math.max(0, Math.floor(editorScrollTop / edRowH) - 35) : 0;
              const edEnd = isVirtualized ? Math.min(editorLines.length - 1, Math.ceil((editorScrollTop + 780) / edRowH) + 35) : editorLines.length - 1;
              const topPadPx = isVirtualized ? edStart * edRowH : 0;
              const botPadPx = isVirtualized ? Math.max(0, (editorLines.length - 1 - edEnd) * edRowH) : 0;
              const sliceLines = isVirtualized ? editorLines.slice(edStart, edEnd + 1) : editorLines;

              return (
                <>
                  {topPadPx > 0 && <div aria-hidden="true" style={{ height: `${topPadPx}px` }} />}
                  {sliceLines.map((lineText, localIdx) => {
                    const idx = edStart + localIdx;
                    const fileLn = idx + 1;
                    const rec = activeFileLineMap[String(fileLn)];
                    const globalLn = rec?.bundle_line || (activeFile.start_md_line + fileLn);
                    const lineDiags = activeFileDiagnosticsByLine.get(fileLn) || [];
                    const hasErr = lineDiags.length > 0;
                    const recFixCount = rec
                      ? (rec.fix_count ?? (Array.isArray(rec.fixes_applied) ? rec.fixes_applied.length : Number(rec.fixes_applied || 0)))
                      : 0;
                    const recFixRules = rec?.fix_rules || (Array.isArray(rec?.fixes_applied) ? rec.fixes_applied : []);

                    return (
                      <div key={fileLn} id={`monaco-line-${fileLn}`} className="monaco-line-block">
                        <div
                          className={`monaco-line-row ${focusedFileLine === fileLn ? 'focused' : ''} ${hasErr ? 'has-error' : ''} ${recFixCount > 0 ? 'has-ocr-fix' : ''}`}
                          onClick={() => handleUserSelectEditorLine(fileLn, rec, globalLn)}
                        >
                          <span className="monaco-gutter-file-ln" title={`File Line ${fileLn}`}>{fileLn}</span>
                          <span className="monaco-gutter-md-ln" title={`Part ${rec?.part_number ?? activeFile.part_number ?? 1}:Ln ${rec?.part_line ?? fileLn} • Bundle L${globalLn} • Gutter L${rec?.image_gutter_line ?? globalLn}`}>
                            L{globalLn}
                          </span>
                          <span className="monaco-gutter-badges">
                            {recFixCount > 0 && (
                              <span className="monaco-fix-dot" title={`Auto-fixed (${recFixCount}): ${recFixRules.join(', ')}`} onClick={(e) => { e.stopPropagation(); setCenterViewMode('diff'); }}>
                                ⚡
                              </span>
                            )}
                            {rec?.col0_risk && <span className="monaco-col0-dot" title="Column-0 Lost-Indentation Risk Line">C0</span>}
                          </span>
                          <input
                            type="text"
                            className="monaco-line-input"
                            value={lineText}
                            onFocus={() => setFocusedFileLine(fileLn)}
                            onChange={(e) => {
                              const next = [...editorLines];
                              next[idx] = e.target.value;
                              setEditorLines(next);
                              setIsDirty(true);
                            }}
                            onKeyDown={(e) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') { e.preventDefault(); handleSaveFile(); } }}
                            spellCheck={false}
                          />
                        </div>
                        {hasErr && lineDiags.map((d, dIdx) => (
                          <div key={dIdx} className="monaco-inline-diagnostic">
                            <AlertTriangle size={11} color="#f85149" />
                            <span>[{formatDiagCode(d.code)}] Ln {d.line}:{d.column} — {d.message}</span>
                          </div>
                        ))}
                      </div>
                    );
                  })}
                  {botPadPx > 0 && <div aria-hidden="true" style={{ height: `${botPadPx}px` }} />}
                </>
              );
            })()}
          </div>
        )}

        {showInlineMdScanPanel && activeFile && (
          <InlineMdAndScanSplitPanel
            apiBase={apiBase}
            projectId={effectivePid}
            isActive={isActive}
            frameId={resolvedActiveFrameId}
            gutterLine={resolvedActiveGutterLine}
            bundleLine={currentGlobalMdLine}
            partNumber={activePartNumber}
            filePath={activeFile.normalized_path || activeFile.path}
            fileLine={focusedFileLine}
            vfsLineText={editorLines[focusedFileLine - 1] ?? null}
            gutterToFileLineMap={gutterToFileLineMap}
            loupeData={loupeData}
            isLoadingLoupe={isLoadingLoupe}
            heightPx={inlineMdScanPanelHeight}
            onChangeHeightPx={setInlineMdScanPanelHeight}
            scanViewMode={inlineScanViewMode}
            onChangeScanViewMode={setInlineScanViewMode}
            onSelectGutterLine={handleSelectInlineDockGutterLine}
            onReOcrCrop={() => fetchLoupeForLine(currentGlobalMdLine, true, false)}
            onApplyReOcrPatch={() => fetchLoupeForLine(currentGlobalMdLine, false, true)}
            canApplyReOcrPatch={Boolean(loupeData?.re_transcribed_text && loupeData.re_transcribed_text !== editorLines[focusedFileLine - 1])}
            onJumpToOcrInspector={
              onInspectSourceGutter
                ? () => onInspectSourceGutter(resolvedActiveFrameId, resolvedActiveGutterLine, `${activeFile.normalized_path || activeFile.path}:${focusedFileLine}`)
                : undefined
            }
            onClose={() => setShowInlineMdScanPanel(false)}
          />
        )}
      </main>

      {/* Right Pane: Tabbed Compiler Diagnostics & Live Sandbox Preview */}
      {showDiagnosticsPane && (
      <SandboxRightPane
        tab={rightPaneTab}
        compactMode={compactMode}
        onTabChange={setRightPaneTab}
        diagnostics={diagnostics}
        compilationSummary={compilationSummary}
        vfsFilesCount={vfsFiles.length}
        previewKey={previewKey}
        sandboxSrcDoc={sandboxSrcDoc}
        onReloadPreview={() => setPreviewKey((k) => k + 1)}
        onSelectDiagnostic={(diag) => {
          const targetFile = findVfsFile(vfsFiles, diag.file);
          if (targetFile) handleSelectFile(targetFile, diag.line || 1, 'editor');
          setShowLoupe(true);
          if (diag.global_md_line) fetchLoupeForLine(diag.global_md_line, false, false);
        }}
        onInspectSourceGutter={onInspectSourceGutter}
      />
      )}
    </div>
  );
};

export default AnalyzerSandboxWorkspace;
