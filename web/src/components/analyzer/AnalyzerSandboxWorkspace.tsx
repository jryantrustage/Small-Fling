import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import {
  FolderTree, CheckCircle2, Save, RotateCw, Eye, Sparkles, Terminal, Layers,
  GitCompare, Network, Code2, Link2, ScanLine, Table2,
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
import { VfsBranchHierarchyTree, type VfsScopeFilter } from './VfsBranchHierarchyTree';
import { MonacoSandboxEditor, type SelectedFileAstPayload } from './MonacoSandboxEditor';
import { AnalyzerBundleTableView } from './AnalyzerBundleTableView';
import {
  computeVfsFileMetrics,
  isVfsFileParsed100Pct,
  synthesizeDatasetRowsFromVfs,
  tokenizeSearchQuery,
  type BundleDatasetFileRow,
  type BundleDatasetResponse,
} from './bundleDatasetUtils';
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

type CenterMode = 'sandbox' | 'table' | 'bridge' | 'diff' | 'lineage';

function normalizeCenterMode(mode?: string | null): CenterMode {
  if (mode === 'table' || mode === 'bridge' || mode === 'diff' || mode === 'lineage') return mode;
  return 'sandbox';
}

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
        Click any line in Monaco or diff to inspect its original screenshot strip from{' '}
        <code>{resolvedActiveFrameId || 'captured frame'}</code>.
      </div>
    )}
  </div>
);

interface SandboxRightPaneProps {
  tab: 'diagnostics' | 'preview';
  compactMode?: boolean;
  onTabChange: (tab: 'diagnostics' | 'preview') => void;
  selectedFileDiagnostics: CompilerDiagnostic[];
  allDiagnostics: CompilerDiagnostic[];
  activeFileName: string;
  compilationSummary: any;
  vfsFilesCount: number;
  previewKey: number;
  sandboxSrcDoc: string;
  onReloadPreview: () => void;
  onSelectDiagnostic: (diag: CompilerDiagnostic) => void;
  onInspectSourceGutter?: (frameId: string, lineNumber: number, sourceLabel?: string) => void;
}

const SandboxRightPane: React.FC<SandboxRightPaneProps> = ({
  tab, compactMode = false, onTabChange, selectedFileDiagnostics, allDiagnostics, activeFileName,
  compilationSummary, vfsFilesCount, previewKey, sandboxSrcDoc, onReloadPreview, onSelectDiagnostic, onInspectSourceGutter,
}) => {
  const [diagScope, setDiagScope] = useState<'file' | 'all'>('file');
  const visibleDiags = diagScope === 'file' ? selectedFileDiagnostics : allDiagnostics;

  return (
    <aside className="analyzer-right-pane" style={{ width: compactMode ? '260px' : '320px', flexShrink: 0 }}>
      <div className="panel-header" style={{ padding: '6px 10px' }}>
        <div className="ui-segmented">
          <button
            type="button"
            className={`ui-segmented-btn ${tab === 'diagnostics' ? 'active' : ''}`}
            onClick={() => onTabChange('diagnostics')}
            style={{ fontSize: '10.5px', padding: '2px 8px' }}
          >
            <Terminal size={11} color={visibleDiags.length === 0 ? 'var(--color-primary)' : 'var(--color-danger)'} />
            <span>AST ({visibleDiags.length})</span>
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
          <div className="ui-segmented" style={{ fontSize: '9.5px' }}>
            <button
              type="button"
              className={`ui-segmented-btn ${diagScope === 'file' ? 'active' : ''}`}
              onClick={() => setDiagScope('file')}
              style={{ fontSize: '9.5px', padding: '1px 6px' }}
              title={`Show AST errors strictly for ${activeFileName || 'selected file'}`}
            >
              File ({selectedFileDiagnostics.length})
            </button>
            <button
              type="button"
              className={`ui-segmented-btn ${diagScope === 'all' ? 'active' : ''}`}
              onClick={() => setDiagScope('all')}
              style={{ fontSize: '9.5px', padding: '1px 6px' }}
              title="Show all project AST diagnostics"
            >
              All ({allDiagnostics.length})
            </button>
          </div>
        ) : (
          <button type="button" className="ui-icon-btn" onClick={onReloadPreview} title="Refresh Sandbox Iframe">
            <RotateCw size={10} />
            <span>Reload</span>
          </button>
        )}
      </div>

      {tab === 'diagnostics' ? (
        <div className="diagnostics-list pane-scrollable-with-buffer">
          {compilationSummary && (
            <div style={{ padding: '4px 10px', fontSize: '10px', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)', borderBottom: '1px solid var(--border-subtle)', display: 'flex', justifyContent: 'space-between' }}>
              <span>Scope: <strong style={{ color: '#e2e8f0' }}>{diagScope === 'file' ? (activeFileName || 'Selected File') : 'Entire Project'}</strong></span>
              <span style={{ color: 'var(--color-primary)' }}>
                {compilationSummary.compilable_files ?? 0}/{compilationSummary.total_files ?? vfsFilesCount} OK
              </span>
            </div>
          )}
          {visibleDiags.length === 0 ? (
            <div style={{ padding: '24px 14px', textAlign: 'center', color: 'var(--color-primary)', fontSize: '11.5px', fontFamily: 'var(--font-mono)' }}>
              {diagScope === 'file'
                ? `Zero AST parsing errors in ${activeFileName || 'selected file'}`
                : 'Zero TypeScript syntactic or semantic diagnostics'}
            </div>
          ) : (
            visibleDiags.map((diag, idx) => {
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
                          fromLabel="AST"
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
};

export const AnalyzerSandboxWorkspace: React.FC<AnalyzerSandboxWorkspaceProps> = ({
  apiBase, projectId, isActive = true, compactMode = false, onDocumentUpdated, initialTarget, onClearInitialTarget,
  onScoresUpdated, onInspectSourceGutter, onOpenFileAudit, syncedLineSelection, onLineSelectionChange,
}) => {
  const effectivePid = projectId || 'default';
  const savedInit = useMemo(() => loadAnalyzerSandboxState(effectivePid), [effectivePid]);

  const [showVfsTree, setShowVfsTree] = useState<boolean>(true);
  const [showDiagnosticsPane, setShowDiagnosticsPane] = useState<boolean>(false);
  const [vfsFiles, setVfsFiles] = useState<VfsFileEntry[]>([]);
  const [diagnostics, setDiagnostics] = useState<CompilerDiagnostic[]>([]);
  const [fileDiagCounts, setFileDiagCounts] = useState<Record<string, number>>({});
  const [compilationSummary, setCompilationSummary] = useState<any>(null);
  const [lineToFrameMap, setLineToFrameMap] = useState<Record<string, any>>({});
  const [hierarchicalLineMap, setHierarchicalLineMap] = useState<HierarchicalLineMap | null>(null);
  const [diffFiles, setDiffFiles] = useState<DiffFileEntry[]>([]);
  const [filenameRepairs, setFilenameRepairs] = useState<FilenameRepair[]>([]);
  const [structuralAnomalies, setStructuralAnomalies] = useState<StructuralAnomaly[]>([]);
  const [ocrScores, setOcrScores] = useState<OcrAndCorrectionScores | null>(null);
  const [bundleAttributeAudit, setBundleAttributeAudit] = useState<BundleAttributeAudit | null>(null);
  const [rootCauseAnalyses, setRootCauseAnalyses] = useState<RootCauseAnalysisItem[]>([]);

  // Unified Bundle Markdown Dataset powering VFS Tree, Monaco, and Table View
  const [bundleDataset, setBundleDataset] = useState<BundleDatasetResponse | null>(null);
  const [isLoadingDataset, setIsLoadingDataset] = useState<boolean>(false);

  // Selected-file isolated AST & raw content cache
  const [selectedFileAst, setSelectedFileAst] = useState<SelectedFileAstPayload | null>(null);
  const fileAstCacheRef = useRef<Map<string, SelectedFileAstPayload>>(new Map());

  const [centerViewMode, setCenterViewMode] = useState<CenterMode>(() =>
    normalizeCenterMode(savedInit.centerViewMode)
  );
  const [vfsScopeFilter, setVfsScopeFilter] = useState<VfsScopeFilter>(() =>
    savedInit.vfsScopeFilter ?? 'parsed_100'
  );
  const [monacoDiffMode, setMonacoDiffMode] = useState<boolean>(() =>
    savedInit.monacoDiffMode ?? false
  );
  const [activeCategoryFilter, setActiveCategoryFilter] = useState<string | null>(() => savedInit.activeCategoryFilter ?? null);
  const [selectedFilePath, setSelectedFilePath] = useState<string>(() => savedInit.selectedFilePath ?? '');
  const [editorContent, setEditorContent] = useState<string>('');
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
  const prevEffectivePidRef = useRef<string>(effectivePid);
  const lastAppliedSyncSeqRef = useRef<number>(0);

  const isMountedRef = useRef(true);
  useEffect(() => {
    isMountedRef.current = true;
    return () => { isMountedRef.current = false; };
  }, []);

  const activeFile = useMemo(
    () => findVfsFile(vfsFiles, selectedFilePath) || vfsFiles[0] || null,
    [vfsFiles, selectedFilePath]
  );
  const editorLines = useMemo(() => editorContent.split('\n'), [editorContent]);

  const onScoresUpdatedRef = useLatestRef(onScoresUpdated);
  const onDocumentUpdatedRef = useLatestRef(onDocumentUpdated);
  const onClearInitialTargetRef = useLatestRef(onClearInitialTarget);
  const onLineSelectionChangeRef = useLatestRef(onLineSelectionChange);
  const activeFileRef = useLatestRef(activeFile);
  const selectedFilePathRef = useLatestRef(selectedFilePath);
  const isDirtyRef = useLatestRef(isDirty);

  const workspaceAbortRef = useRef<AbortController | null>(null);
  const datasetAbortRef = useRef<AbortController | null>(null);
  const loupeAbortRef = useRef<AbortController | null>(null);
  const loadedWorkspaceKeyRef = useRef<string>('');
  const inFlightWorkspaceKeyRef = useRef<string>('');
  const loadedDatasetKeyRef = useRef<string>('');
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

    if (isRealProjectSwitch || restored.centerViewMode !== undefined) setCenterViewMode(normalizeCenterMode(restored.centerViewMode));
    if (isRealProjectSwitch || restored.vfsScopeFilter !== undefined) setVfsScopeFilter(restored.vfsScopeFilter ?? 'parsed_100');
    if (isRealProjectSwitch || restored.monacoDiffMode !== undefined) setMonacoDiffMode(restored.monacoDiffMode ?? false);
    if (isRealProjectSwitch || restored.activeCategoryFilter !== undefined) setActiveCategoryFilter(restored.activeCategoryFilter ?? null);
    if (isRealProjectSwitch || restored.selectedFilePath !== undefined) setSelectedFilePath(restored.selectedFilePath ?? '');
    if (isRealProjectSwitch || restored.focusedFileLine !== undefined) setFocusedFileLine(restored.focusedFileLine ?? 1);
    if (isRealProjectSwitch || restored.selectedBundleLine !== undefined) setSelectedBundleLine(restored.selectedBundleLine ?? null);
    if (isRealProjectSwitch || restored.fileSearchQuery !== undefined) setFileSearchQuery(restored.fileSearchQuery ?? '');
    if (isRealProjectSwitch || restored.showLoupe !== undefined) setShowLoupe(restored.showLoupe ?? false);
    if (isRealProjectSwitch || restored.showInlineMdScanPanel !== undefined) setShowInlineMdScanPanel(restored.showInlineMdScanPanel ?? false);
    if (isRealProjectSwitch || restored.inlineMdScanPanelHeight !== undefined) setInlineMdScanPanelHeight(restored.inlineMdScanPanelHeight ?? 250);
    if (isRealProjectSwitch || restored.inlineScanViewMode !== undefined) setInlineScanViewMode(restored.inlineScanViewMode ?? 'context');
  }, [effectivePid]);

  useEffect(() => {
    if (!projectId) return;
    saveAnalyzerSandboxState(effectivePid, {
      centerViewMode, vfsScopeFilter, monacoDiffMode, activeCategoryFilter, selectedFilePath, focusedFileLine,
      selectedBundleLine, fileSearchQuery, showLoupe, showInlineMdScanPanel,
      inlineMdScanPanelHeight, inlineScanViewMode,
    });
  }, [
    effectivePid, projectId, centerViewMode, vfsScopeFilter, monacoDiffMode, activeCategoryFilter,
    selectedFilePath, focusedFileLine, selectedBundleLine, fileSearchQuery, showLoupe,
    showInlineMdScanPanel, inlineMdScanPanelHeight, inlineScanViewMode,
  ]);

  const applyWorkspacePayload = useCallback((data: any) => {
    const files: VfsFileEntry[] = Array.isArray(data.vfs_files) ? data.vfs_files : [];
    setVfsFiles(files);
    const diags: CompilerDiagnostic[] =
      data.compiler_diagnostics || data.diagnostics || data.compilation_summary?.diagnostics || [];
    setDiagnostics(Array.isArray(diags) ? diags : []);
    setFileDiagCounts(
      data.file_diagnostics_counts && typeof data.file_diagnostics_counts === 'object'
        ? data.file_diagnostics_counts
        : {}
    );
    setCompilationSummary(data.compilation_summary || null);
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
    fileAstCacheRef.current.clear();
    setWorkspaceVersion((v) => v + 1);

    if (files.length > 0) {
      // Auto-select a 100%-parsed file if no selection exists yet, falling back to first file
      const parsed100Files = files.filter((f) => isVfsFileParsed100Pct(f));
      if (parsed100Files.length === 0) {
        setVfsScopeFilter((curr) => (curr === 'parsed_100' ? 'all' : curr));
      }
      const match = findVfsFile(files, selectedFilePathRef.current);
      const chosen = match || parsed100Files[0] || files[0];
      const nextPath = chosen.normalized_path || chosen.path;
      setSelectedFilePath(nextPath);
      if (!isDirtyRef.current || !match) {
        setEditorContent(chosen.content || '');
        setIsDirty(false);
      }
    }
  }, [onScoresUpdatedRef, isDirtyRef, selectedFilePathRef]);

  const fetchBundleDataset = useCallback(
    async (force = false) => {
      const dsKey = `${apiBase}::${effectivePid}`;
      if (!force && loadedDatasetKeyRef.current === dsKey) return;
      datasetAbortRef.current?.abort();
      const controller = new AbortController();
      datasetAbortRef.current = controller;
      setIsLoadingDataset(true);
      try {
        const res = await fetch(
          `${apiBase}/api/analyzer/workspace/${encodeURIComponent(effectivePid)}/bundle-dataset`,
          { signal: controller.signal }
        );
        if (res.ok && !controller.signal.aborted && isMountedRef.current) {
          const data: BundleDatasetResponse = await res.json();
          if (!controller.signal.aborted && isMountedRef.current && Array.isArray(data?.rows)) {
            loadedDatasetKeyRef.current = dsKey;
            setBundleDataset(data);
          }
        }
      } catch {
        // Fallback synthesis from vfsFiles handles offline/mocked tests cleanly
      } finally {
        if (datasetAbortRef.current === controller && isMountedRef.current) {
          setIsLoadingDataset(false);
        }
      }
    },
    [apiBase, effectivePid]
  );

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
            void fetchBundleDataset(force);
          }
        }
      } catch {
        // Ignore aborts / transient network errors
      } finally {
        if (inFlightWorkspaceKeyRef.current === wsKey) inFlightWorkspaceKeyRef.current = '';
        if (workspaceAbortRef.current === controller && isMountedRef.current) setIsLoadingWorkspace(false);
      }
    },
    [apiBase, effectivePid, applyWorkspacePayload, fetchBundleDataset]
  );

  useEffect(() => {
    const wsKey = `${apiBase}::${effectivePid}`;
    if (loadedWorkspaceKeyRef.current !== wsKey && inFlightWorkspaceKeyRef.current !== wsKey) {
      loadedLoupeKeyRef.current = '';
      inFlightLoupeKeyRef.current = '';
      loadedDatasetKeyRef.current = '';
      setBundleDataset(null);
    }
    void fetchWorkspace(false);
  }, [apiBase, effectivePid, fetchWorkspace]);

  // Re-hydrate Analyzer VFS, diagnostics & dataset immediately after server reconnect/state-sync
  useEffect(() => {
    const onServerResynced = () => {
      loadedWorkspaceKeyRef.current = '';
      loadedLoupeKeyRef.current = '';
      loadedDatasetKeyRef.current = '';
      fileAstCacheRef.current.clear();
      void fetchWorkspace(true);
    };
    window.addEventListener(SERVER_RESYNCED_EVENT, onServerResynced);
    return () => window.removeEventListener(SERVER_RESYNCED_EVENT, onServerResynced);
  }, [fetchWorkspace]);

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

  const diffCountsByPath = useMemo(() => {
    const map = new Map<string, number>();
    for (const df of diffFiles) {
      const key = normalizeRelPath(df.file_path);
      if (key && df.changed_lines_count > 0) {
        map.set(key, df.changed_lines_count);
      }
    }
    return map;
  }, [diffFiles]);

  // Unified Bundle Markdown Dataset Rows (backend authoritative merged with live VFS fallback)
  const datasetRows: BundleDatasetFileRow[] = useMemo(() => {
    if (bundleDataset && bundleDataset.rows.length > 0) return bundleDataset.rows;
    return synthesizeDatasetRowsFromVfs(vfsFiles, diagnosticsByFile, fileDiagCounts, effectivePid);
  }, [bundleDataset, vfsFiles, diagnosticsByFile, fileDiagCounts, effectivePid]);

  const datasetParts = useMemo(() => {
    if (bundleDataset && bundleDataset.parts.length > 0) return bundleDataset.parts;
    const partNums = Array.from(new Set(datasetRows.map((r) => r.part_number || 1))).sort((a, b) => a - b);
    return partNums.map((pno) => ({
      part_number: pno,
      total_parts: Math.max(1, partNums.length),
      part_project_id: effectivePid,
      part_file_name: `Part ${pno}`,
    }));
  }, [bundleDataset, datasetRows, effectivePid]);

  const bundleDisplayName = useMemo(
    () => bundleDataset?.bundle_name || datasetRows[0]?.bundle_name || effectivePid,
    [bundleDataset, datasetRows, effectivePid]
  );

  // Active file normalized key & on-demand isolated AST fetch (/file-ast)
  const activeFileKey = normalizeRelPath(activeFile?.normalized_path || activeFile?.path);

  useEffect(() => {
    if (!activeFileKey) {
      setSelectedFileAst(null);
      return;
    }
    const cacheKey = `${effectivePid}::${activeFileKey}::${workspaceVersion}`;
    const cached = fileAstCacheRef.current.get(cacheKey);
    if (cached) {
      setSelectedFileAst(cached);
      return;
    }
    let cancelled = false;
    setSelectedFileAst((prev) =>
      prev && prev.filePath === activeFileKey
        ? { ...prev, loading: true }
        : {
            filePath: activeFileKey,
            diagnostics: diagnosticsByFile.get(activeFileKey) || [],
            loading: true,
          }
    );
    fetch(
      `${apiBase}/api/analyzer/workspace/${encodeURIComponent(effectivePid)}/file-ast?file_path=${encodeURIComponent(activeFileKey)}`
    )
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (cancelled || !isMountedRef.current || !d) {
          if (!cancelled && isMountedRef.current) {
            setSelectedFileAst({
              filePath: activeFileKey,
              diagnostics: diagnosticsByFile.get(activeFileKey) || [],
              loading: false,
            });
          }
          return;
        }
        const payload: SelectedFileAstPayload = {
          filePath: activeFileKey,
          diagnostics: Array.isArray(d.diagnostics) ? d.diagnostics : diagnosticsByFile.get(activeFileKey) || [],
          syntacticDiagnostics: Array.isArray(d.syntactic_diagnostics) ? d.syntactic_diagnostics : undefined,
          semanticDiagnostics: Array.isArray(d.semantic_diagnostics) ? d.semantic_diagnostics : undefined,
          rawContent: typeof d.raw_content === 'string' ? d.raw_content : undefined,
          hasDiff: Boolean(d.has_diff),
          parsed100Pct: typeof d.parsed_100pct === 'boolean' ? d.parsed_100pct : undefined,
          accuracyPct: typeof d.accuracy_pct === 'number' ? d.accuracy_pct : undefined,
          varianceKinds: Array.isArray(d.variance_kinds) ? d.variance_kinds : undefined,
          loading: false,
        };
        fileAstCacheRef.current.set(cacheKey, payload);
        setSelectedFileAst(payload);
      })
      .catch(() => {
        if (!cancelled && isMountedRef.current) {
          setSelectedFileAst({
            filePath: activeFileKey,
            diagnostics: diagnosticsByFile.get(activeFileKey) || [],
            loading: false,
          });
        }
      });
    return () => { cancelled = true; };
  }, [apiBase, effectivePid, activeFileKey, workspaceVersion, diagnosticsByFile]);

  // Isolated AST diagnostics strictly for the currently selected file ONLY
  const selectedFileDiagnostics = useMemo<CompilerDiagnostic[]>(() => {
    if (!activeFileKey) return [];
    if (selectedFileAst && selectedFileAst.filePath === activeFileKey && !selectedFileAst.loading) {
      return selectedFileAst.diagnostics;
    }
    return diagnosticsByFile.get(activeFileKey) || [];
  }, [activeFileKey, selectedFileAst, diagnosticsByFile]);

  // Raw OCR content for Monaco DiffView (prefers backend /file-ast raw_content, falls back to diffFiles reconstruction)
  const activeFileRawContent = useMemo(() => {
    if (!activeFile) return '';
    if (selectedFileAst && selectedFileAst.filePath === activeFileKey && selectedFileAst.rawContent !== undefined) {
      return selectedFileAst.rawContent;
    }
    const df = diffFiles.find((d) => normalizeRelPath(d.file_path) === activeFileKey);
    if (df && Array.isArray(df.changed_lines) && df.changed_lines.length > 0) {
      const rebuilt = (activeFile.content || '').split('\n');
      for (const ch of df.changed_lines) {
        const idx = (ch.file_line || 1) - 1;
        if (idx >= 0 && idx < rebuilt.length && typeof ch.before === 'string') {
          rebuilt[idx] = ch.before;
        }
      }
      return rebuilt.join('\n');
    }
    return activeFile.content || '';
  }, [activeFile, activeFileKey, selectedFileAst, diffFiles]);

  const activeFileMetrics = useMemo(() => {
    if (!activeFile) {
      return { parsed100Pct: true, accuracyPct: 100, varianceKinds: [] as string[] };
    }
    if (
      selectedFileAst &&
      selectedFileAst.filePath === activeFileKey &&
      selectedFileAst.parsed100Pct !== undefined
    ) {
      return {
        parsed100Pct: selectedFileAst.parsed100Pct,
        accuracyPct: selectedFileAst.accuracyPct ?? 100,
        varianceKinds: selectedFileAst.varianceKinds ?? [],
      };
    }
    const m = computeVfsFileMetrics(activeFile, selectedFileDiagnostics.length);
    return { parsed100Pct: m.parsed100Pct, accuracyPct: m.accuracyPct, varianceKinds: m.varianceKinds };
  }, [activeFile, activeFileKey, selectedFileAst, selectedFileDiagnostics.length]);

  const emitFileLineSync = useCallback(
    (
      file: VfsFileEntry,
      targetLine: number,
      bundleLineOverride: number | null,
      source: 'analyzer_reproduced_md' | 'analyzer_editor' = 'analyzer_editor'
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
      setEditorContent(file.content || '');
      setIsDirty(false);
    }
    return nextPath;
  }, [activeFileRef, isDirtyRef]);

  const scrollTreePathIntoView = (path: string) => {
    window.requestAnimationFrame(() => {
      const treeItem = document.querySelector(
        `[data-vfs-tree-path="${CSS.escape(normalizeRelPath(path))}"]`
      ) as HTMLElement | null;
      treeItem?.scrollIntoView({ block: 'nearest' });
    });
  };

  const ensureFileVisibleInVfsScope = useCallback((file: VfsFileEntry) => {
    if (!isVfsFileParsed100Pct(file)) {
      setVfsScopeFilter((curr) => (curr === 'parsed_100' ? 'all' : curr));
    }
  }, []);

  const handleSelectFile = useCallback(
    (
      file: VfsFileEntry,
      targetLine = 1,
      nextViewMode?: CenterMode | 'editor',
      bundleLineOverride: number | null = null,
      emitSync = true,
      openDiff?: boolean
    ) => {
      ensureFileVisibleInVfsScope(file);
      loadTargetFileIntoEditor(file);
      setFocusedFileLine(targetLine);
      setSelectedBundleLine(bundleLineOverride);
      if (openDiff !== undefined) setMonacoDiffMode(openDiff);
      if (nextViewMode) setCenterViewMode(normalizeCenterMode(nextViewMode));
      setSyncScrollToken((t) => t + 1);
      if (emitSync) {
        setUserFileSelectToken((t) => t + 1);
        emitFileLineSync(
          file,
          targetLine,
          bundleLineOverride,
          nextViewMode === 'bridge' ? 'analyzer_reproduced_md' : 'analyzer_editor'
        );
      }
    },
    [ensureFileVisibleInVfsScope, loadTargetFileIntoEditor, emitFileLineSync]
  );

  // Cross-surface navigation targets (from Explorer, OCR Inspector, DAG)
  useEffect(() => {
    if (!initialTarget) return;
    if (initialTarget.projectId && initialTarget.projectId !== effectivePid) return;
    if (initialTarget.viewMode) setCenterViewMode(normalizeCenterMode(initialTarget.viewMode));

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
        scrollTreePathIntoView(matchedPath);
      }
    }
    onClearInitialTargetRef.current?.();
  }, [apiBase, effectivePid, isLoadingWorkspace, initialTarget, vfsFiles, fileSearchQuery, handleSelectFile, onClearInitialTargetRef]);

  // Bidirectional line selection sync from OCR Line Inspector -> selects file in VFS tree & emphasizes line in Monaco Minimap!
  useEffect(() => {
    if (!syncedLineSelection || syncedLineSelection.source !== 'ocr_inspector') return;
    if (syncedLineSelection.seq <= lastAppliedSyncSeqRef.current || vfsFiles.length === 0) return;

    lastAppliedSyncSeqRef.current = syncedLineSelection.seq;

    const applySyncedFileTarget = (targetFile: VfsFileEntry, resolvedFileLine: number, resolvedBundleLine: number | null) => {
      ensureFileVisibleInVfsScope(targetFile);
      const nextPath = loadTargetFileIntoEditor(targetFile);
      const clampedLine = Math.max(1, resolvedFileLine);
      setFocusedFileLine(clampedLine);
      setSelectedBundleLine(resolvedBundleLine);
      setSyncScrollToken((t) => t + 1);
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
  }, [syncedLineSelection, vfsFiles, hierarchicalLineMap, effectivePid, apiBase, ensureFileVisibleInVfsScope, loadTargetFileIntoEditor]);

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
              setEditorContent((prev) => {
                const nextLines = prev.split('\n');
                if (relIdx >= nextLines.length) return prev;
                nextLines[relIdx] = data.re_transcribed_text;
                return nextLines.join('\n');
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

  const handleMonacoCursorLineChange = useCallback(
    (fileLn: number) => {
      const curFile = activeFileRef.current;
      if (!curFile) return;
      const rec = activeFileLineMap[String(fileLn)];
      const globalLn = rec?.bundle_line || ((curFile.start_md_line || curFile.tag_start_md_line || 1) + fileLn);
      setFocusedFileLine(fileLn);
      setSelectedBundleLine(globalLn > 0 ? globalLn : null);
      onLineSelectionChangeRef.current?.({
        source: 'analyzer_editor',
        projectId: effectivePid,
        frameId: rec?.frame_id || undefined,
        partNumber: rec?.part_number ?? curFile.part_number,
        partProjectId: (rec as any)?.part_project_id || undefined,
        gutterLine: rec?.image_gutter_line || rec?.part_line || Math.max(1, globalLn - activePartOffset),
        bundleLine: rec?.bundle_line || globalLn,
        filePath: activeFileKey || undefined,
        fileLine: fileLn,
      });
    },
    [activeFileLineMap, activeFileKey, activeFileRef, activePartOffset, effectivePid, onLineSelectionChangeRef]
  );

  const handleOpenPathInView = useCallback(
    (fp: string, fln = 1, mode: CenterMode | 'editor') => {
      const target = findVfsFile(vfsFiles, fp, undefined, { fuzzy: true });
      if (target) handleSelectFile(target, fln, mode);
    },
    [vfsFiles, handleSelectFile]
  );

  const handleOpenDatasetRowInSandbox = useCallback(
    (row: BundleDatasetFileRow) => {
      const target = findVfsFile(vfsFiles, row.normalized_path || row.path, row.start_md_line || undefined, { fuzzy: true });
      if (target) {
        handleSelectFile(target, 1, 'sandbox', row.start_md_line || null, true, false);
        setShowVfsTree(true);
        scrollTreePathIntoView(target.normalized_path || target.path);
      } else {
        setSelectedFilePath(row.normalized_path || row.path);
        setCenterViewMode('sandbox');
        setShowVfsTree(true);
      }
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
        loadedDatasetKeyRef.current = '';
        applyWorkspacePayload(data);
        void fetchBundleDataset(true);
        setPreviewKey((k) => k + 1);
      }
    } finally {
      setIsRunningAnalyzerDag(false);
    }
  };

  const handleSaveFile = async (overrideContent?: string) => {
    if (!activeFile) return;
    setIsSavingFile(true);
    const nextText = overrideContent !== undefined ? overrideContent : editorContent;
    try {
      const res = await fetch(`${apiBase}/api/analyzer/workspace/${encodeURIComponent(effectivePid)}/file`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: activeFile.normalized_path || activeFile.path, content: nextText }),
      });
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data.vfs_files)) setVfsFiles(data.vfs_files);
        if (Array.isArray(data.diagnostics)) setDiagnostics(data.diagnostics);
        if (data.file_diagnostics_counts && typeof data.file_diagnostics_counts === 'object') {
          setFileDiagCounts(data.file_diagnostics_counts);
        }
        if (data.compilation_summary) setCompilationSummary(data.compilation_summary);
        fileAstCacheRef.current.clear();
        loadedDatasetKeyRef.current = '';
        setWorkspaceVersion((v) => v + 1);
        void fetchBundleDataset(true);
        setIsDirty(false);
        setPreviewKey((k) => k + 1);
        onDocumentUpdated?.();
      }
    } finally {
      setIsSavingFile(false);
    }
  };

  // Free-text token extracted from VFS search bar -> highlights matches inside Monaco & Minimap!
  const vfsFreeSearchTerm = useMemo(() => {
    const tokens = tokenizeSearchQuery(fileSearchQuery);
    return tokens.find((t) => !t.includes(':') && !/[><=]/.test(t)) || '';
  }, [fileSearchQuery]);

  const sandboxSrcDoc = useMemo(
    () => buildSandboxPreviewHtml({ vfsFiles, editorLines, activeFile, errorCount: selectedFileDiagnostics.length }),
    [vfsFiles, editorLines, activeFile, selectedFileDiagnostics.length]
  );

  const diffChangedCount = ocrScores?.counts?.changed_lines ?? diffFiles.reduce((a, b) => a + b.changed_lines_count, 0);
  const showLeftTreePane = showVfsTree && centerViewMode !== 'table';

  return (
    <div className="analyzer-sandbox-workspace" data-testid="analyzer-sandbox-workspace">
      {/* Left Pane: Nested VFS Branch Hierarchy Tree (hidden in full-width Table View) */}
      {showLeftTreePane && (
        <div className="analyzer-vfs-tree-column" style={{ width: compactMode ? '238px' : '296px', flexShrink: 0 }}>
          <VfsBranchHierarchyTree
            vfsFiles={vfsFiles}
            datasetRows={datasetRows}
            diagnosticsByFile={diagnosticsByFile}
            fileDiagCounts={fileDiagCounts}
            diffCountsByPath={diffCountsByPath}
            selectedFilePath={selectedFilePath}
            searchQuery={fileSearchQuery}
            onChangeSearchQuery={setFileSearchQuery}
            scopeFilter={vfsScopeFilter}
            onChangeScopeFilter={setVfsScopeFilter}
            isLoading={isLoadingWorkspace}
            isRunningPreFix={isRunningAnalyzerDag}
            onSelectFile={(file, opts) => {
              handleSelectFile(
                file,
                1,
                opts?.openDiff ? 'sandbox' : undefined,
                null,
                true,
                opts?.openDiff !== undefined ? opts.openDiff : undefined
              );
            }}
            onRunPreFix={handleRunAnalyzerPipeline}
            onCollapseTree={() => setShowVfsTree(false)}
            projectId={effectivePid}
          />
        </div>
      )}

      {/* Center Pane: Dual Score Dashboard + Sandbox / Table Switcher + Monaco / Table / Bridge / Diff / Lineage */}
      <main className="analyzer-center-pane">
        <DualScoreDashboardBar
          scores={ocrScores}
          activeCategoryFilter={activeCategoryFilter}
          onSelectCategoryFilter={setActiveCategoryFilter}
          onJumpToDiff={() => setCenterViewMode('diff')}
        />

        <div className="panel-header analyzer-center-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap', minWidth: 0 }}>
            {centerViewMode !== 'table' && (
              <button
                type="button"
                className="ui-icon-btn"
                onClick={() => setShowVfsTree((v) => !v)}
                data-testid="analyzer-toggle-vfs-tree-btn"
                style={showVfsTree ? { color: 'var(--color-cyan)', borderColor: 'rgba(56, 189, 248, 0.4)', background: 'rgba(56, 189, 248, 0.1)' } : undefined}
                title={showVfsTree ? 'Hide VFS Branch Hierarchy tree' : `Show VFS Branch Hierarchy (${vfsFiles.length} files)`}
              >
                <FolderTree size={11} />
                <span>VFS ({vfsFiles.length})</span>
              </button>
            )}

            {/* Primary View Switch: Sandbox (VFS + Monaco) <-> Bundle Table View */}
            <div className="analyzer-primary-view-switch" role="tablist" aria-label="Sandbox or Table View">
              <button
                type="button"
                role="tab"
                aria-selected={centerViewMode === 'sandbox'}
                className={`analyzer-mode-tab primary-mode ${centerViewMode === 'sandbox' ? 'active' : ''}`}
                onClick={() => setCenterViewMode('sandbox')}
                data-testid="analyzer-view-sandbox"
                title="VFS Branch Hierarchy Tree + Monaco Editor with Minimap line emphasis & selected-file AST errors"
              >
                <Code2 size={11} />
                <span>{compactMode ? 'Sandbox' : 'Sandbox (VFS + Monaco)'}</span>
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={centerViewMode === 'table'}
                className={`analyzer-mode-tab primary-mode ${centerViewMode === 'table' ? 'active' : ''}`}
                onClick={() => setCenterViewMode('table')}
                data-testid="analyzer-view-table"
                title="Bundle Markdown Table View: search hydration attributes, filter, sort, group & roll up variances"
              >
                <Table2 size={11} />
                <span>Table View</span>
                <span className="analyzer-tab-count cyan">{datasetRows.length}</span>
              </button>
            </div>

            {/* Secondary Correlation / Diff / Lineage Tools */}
            <div className="analyzer-mode-tabs" role="tablist" aria-label="Analyzer Secondary Views">
              {([
                { id: 'bridge', label: 'Bridge', icon: Link2, count: rootCauseAnalyses.length || null, countCls: 'amber' },
                { id: 'diff', label: 'Diff', icon: GitCompare, count: diffFiles.length > 0 ? diffChangedCount : null, countCls: 'emerald' },
                { id: 'lineage', label: 'Lineage', icon: Network, count: (hierarchicalLineMap?.bundle?.total_parts ?? 0) > 0 ? `${hierarchicalLineMap?.bundle?.total_parts}P` : null, countCls: 'purple' },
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
            {centerViewMode !== 'table' && !compactMode && (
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
            {centerViewMode !== 'table' && (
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
            )}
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
                  ? { color: selectedFileDiagnostics.length > 0 ? '#fca5a5' : 'var(--color-primary)', borderColor: selectedFileDiagnostics.length > 0 ? 'rgba(248, 113, 113, 0.45)' : 'var(--color-primary-border)', background: selectedFileDiagnostics.length > 0 ? 'rgba(248, 113, 113, 0.12)' : 'var(--color-primary-soft)' }
                  : selectedFileDiagnostics.length > 0
                    ? { color: '#fca5a5', borderColor: 'rgba(248, 113, 113, 0.35)' }
                    : undefined
              }
              title={`Selected file AST errors: ${selectedFileDiagnostics.length} (Project total: ${diagnostics.length}). Click to toggle AST & Live Preview side panel.`}
            >
              <Terminal size={11} />
              <span>File AST ({selectedFileDiagnostics.length})</span>
            </button>
            {centerViewMode !== 'table' && (
              <button
                type="button"
                className="btn btn-sm btn-primary"
                onClick={() => handleSaveFile()}
                disabled={!activeFile || isSavingFile}
                style={{ padding: '2px 8px', fontSize: '10.5px', height: '22px' }}
                title="Save edits to Sandbox VFS + state.document_lines and run incremental TypeScript AST check"
              >
                <Save size={11} />
                <span>{isSavingFile ? 'Validating...' : 'Save'}</span>
              </button>
            )}
          </div>
        </div>

        {showLoupe && !showInlineMdScanPanel && activeFile && centerViewMode !== 'table' && (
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

        {centerViewMode === 'table' ? (
          <AnalyzerBundleTableView
            bundleName={bundleDisplayName}
            parts={datasetParts}
            rows={datasetRows}
            selectedFilePath={selectedFilePath}
            isLoading={isLoadingDataset && datasetRows.length === 0}
            onOpenFileInSandbox={handleOpenDatasetRowInSandbox}
            onInspectSourceGutter={onInspectSourceGutter}
          />
        ) : centerViewMode === 'bridge' ? (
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
            onOpenFileInEditor={(fp, fln) => handleOpenPathInView(fp, fln, 'sandbox')}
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
          <MonacoSandboxEditor
            activeFile={activeFile}
            content={editorContent}
            rawContent={activeFileRawContent}
            isDirty={isDirty}
            isSaving={isSavingFile}
            focusedFileLine={focusedFileLine}
            syncScrollToken={syncScrollToken}
            activePartNumber={activePartNumber}
            resolvedGutterLine={resolvedActiveGutterLine}
            resolvedBundleLine={currentGlobalMdLine}
            resolvedFrameId={resolvedActiveFrameId}
            activeFileLineMap={activeFileLineMap}
            selectedFileDiagnostics={selectedFileDiagnostics}
            isLoadingFileAst={Boolean(selectedFileAst?.loading)}
            parsed100Pct={activeFileMetrics.parsed100Pct}
            varianceKinds={activeFileMetrics.varianceKinds}
            externalSearchTerm={vfsFreeSearchTerm}
            diffMode={monacoDiffMode}
            onToggleDiffMode={setMonacoDiffMode}
            onChangeContent={(nextText) => {
              setEditorContent(nextText);
              setIsDirty(true);
            }}
            onCursorLineChange={handleMonacoCursorLineChange}
            onSave={(override) => handleSaveFile(override)}
            onInspectSourceGutter={onInspectSourceGutter}
          />
        )}

        {showInlineMdScanPanel && activeFile && centerViewMode !== 'table' && (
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

      {/* Right Pane: Isolated File / All Compiler Diagnostics & Live Sandbox Preview */}
      {showDiagnosticsPane && (
        <SandboxRightPane
          tab={rightPaneTab}
          compactMode={compactMode}
          onTabChange={setRightPaneTab}
          selectedFileDiagnostics={selectedFileDiagnostics}
          allDiagnostics={diagnostics}
          activeFileName={activeFileKey ? activeFileKey.split('/').pop() || activeFileKey : ''}
          compilationSummary={compilationSummary}
          vfsFilesCount={vfsFiles.length}
          previewKey={previewKey}
          sandboxSrcDoc={sandboxSrcDoc}
          onReloadPreview={() => setPreviewKey((k) => k + 1)}
          onSelectDiagnostic={(diag) => {
            const targetFile = findVfsFile(vfsFiles, diag.file, undefined, { fuzzy: true });
            if (targetFile) handleSelectFile(targetFile, diag.line || 1, 'sandbox', null, true, false);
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
