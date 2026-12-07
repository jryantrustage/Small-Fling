import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import {
  FolderTree, FileCode, Search, CheckCircle2, AlertTriangle, XCircle,
  Save, RotateCw, Eye, Play, Sparkles, Terminal, ExternalLink, Layers,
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
import {
  DualScoreDashboardBar,
  OcrDiffViewPanel,
  HierarchicalLineageMapPanel,
} from './OcrDiffAndLineagePanels';
import { ReproducedMdVfsBridgePanel } from './ReproducedMdVfsBridgePanel';
import { InlineMdAndScanSplitPanel } from '../common/InlineMdAndScanSplitPanel';
import { loadAnalyzerSandboxState, saveAnalyzerSandboxState } from '../../utils/workspaceStateStore';

export interface AnalyzerSandboxWorkspaceProps {
  apiBase: string;
  projectId?: string;
  isActive?: boolean;
  onDocumentUpdated?: () => void;
  initialTarget?: CrossSurfaceAnalyzerTarget | null;
  onClearInitialTarget?: () => void;
  onScoresUpdated?: (scores: OcrAndCorrectionScores | null) => void;
  onInspectSourceGutter?: (frameId: string, lineNumber: number, sourceLabel?: string) => void;
  syncedLineSelection?: CrossSurfaceLineSync | null;
  onLineSelectionChange?: (payload: Omit<CrossSurfaceLineSync, 'seq'>) => void;
}

interface VfsFileEntry {
  index?: number;
  path: string;
  normalized_path: string;
  ext: string;
  size?: number;
  expected_size?: number;
  actual_size?: number;
  size_delta?: number;
  size_matches?: boolean;
  expected_lines: number;
  actual_lines: number;
  line_count_delta?: number;
  lines_matches?: boolean;
  line_count_matches?: boolean;
  expected_chars?: number;
  actual_chars?: number;
  chars_delta?: number;
  chars_matches?: boolean;
  has_start_marker?: boolean;
  has_end_marker?: boolean;
  markers_paired?: boolean;
  all_metrics_match?: boolean;
  distinct_verification?: {
    size?: { expected: number; actual: number; delta: number; matches: boolean };
    lines?: { expected: number; actual: number; delta: number; matches: boolean };
    chars?: { expected: number; actual: number; delta: number; matches: boolean };
    markers?: {
      start_md_line: number;
      end_md_line: number;
      has_start_marker: boolean;
      has_end_marker: boolean;
      paired: boolean;
    };
    all_match?: boolean;
    mismatch_reasons?: string[];
  };
  mismatch_reasons?: string[];
  content: string;
  tag_start_md_line?: number;
  start_md_line: number;
  end_md_line: number;
  source_frame_ids: string[];
  tag_status: string;
  renamed_from?: string | null;
  part_number?: number;
  total_parts?: number;
  part_start_line?: number;
  part_end_line?: number;
  pre_compile_fixes_count?: number;
  col0_risk_lines?: number[];
}

interface CompilerDiagnostic {
  file: string;
  line: number;
  column: number;
  code: number;
  category: string;
  message: string;
  global_md_line: number;
  frame_id?: string;
  snippet?: string;
}

interface LineLoupeData {
  status: string;
  global_md_line: number;
  frame_id: string;
  ink_pixels: number;
  blank_locked: boolean;
  current_ocr_text: string;
  rapidocr_text: string;
  vlm_re_transcription: string;
  re_transcribed_text: string;
  symbol_repair_candidates: string[];
  cropped_data_url: string;
}

export const AnalyzerSandboxWorkspace: React.FC<AnalyzerSandboxWorkspaceProps> = ({
  apiBase,
  projectId,
  isActive = true,
  onDocumentUpdated,
  initialTarget,
  onClearInitialTarget,
  onScoresUpdated,
  onInspectSourceGutter,
  syncedLineSelection,
  onLineSelectionChange,
}) => {
  const effectivePid = projectId || 'default';
  const savedInit = useMemo(() => loadAnalyzerSandboxState(effectivePid), [effectivePid]);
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

  const [centerViewMode, setCenterViewMode] = useState<'bridge' | 'editor' | 'diff' | 'lineage'>(
    () => savedInit.centerViewMode ?? 'bridge'
  );
  const [activeCategoryFilter, setActiveCategoryFilter] = useState<string | null>(
    () => savedInit.activeCategoryFilter ?? null
  );

  const [selectedFilePath, setSelectedFilePath] = useState<string>(() => savedInit.selectedFilePath ?? '');
  const [editorLines, setEditorLines] = useState<string[]>([]);
  const [isDirty, setIsDirty] = useState(false);
  const [focusedFileLine, setFocusedFileLine] = useState<number>(() => savedInit.focusedFileLine ?? 1);
  const [selectedBundleLine, setSelectedBundleLine] = useState<number | null>(
    () => savedInit.selectedBundleLine ?? null
  );
  const [syncScrollToken, setSyncScrollToken] = useState<number>(0);
  const [userFileSelectToken, setUserFileSelectToken] = useState<number>(0);
  const [fileSearchQuery, setFileSearchQuery] = useState<string>(() => savedInit.fileSearchQuery ?? '');

  const [isLoadingWorkspace, setIsLoadingWorkspace] = useState(false);
  const [isRunningAnalyzerDag, setIsRunningAnalyzerDag] = useState(false);
  const [isSavingFile, setIsSavingFile] = useState(false);

  // Original Screen Capture Loupe & Inline Reproduced MD + Scanned Line Split Dock state
  const [showLoupe, setShowLoupe] = useState<boolean>(() => savedInit.showLoupe ?? true);
  const [showInlineMdScanPanel, setShowInlineMdScanPanel] = useState<boolean>(
    () => savedInit.showInlineMdScanPanel ?? false
  );
  const [inlineMdScanPanelHeight, setInlineMdScanPanelHeight] = useState<number>(
    () => savedInit.inlineMdScanPanelHeight ?? 250
  );
  const [inlineScanViewMode, setInlineScanViewMode] = useState<'context' | 'full'>(
    () => savedInit.inlineScanViewMode ?? 'context'
  );
  const [loupeData, setLoupeData] = useState<LineLoupeData | null>(null);
  const [isLoadingLoupe, setIsLoadingLoupe] = useState(false);

  // Right pane split / preview state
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

  // Stabilize callback props & mutable editor refs so parent polling re-renders
  // NEVER re-trigger workspace or loupe fetches (prevents browser socket exhaustion),
  // while remaining 100% safe under React <StrictMode> dev double-mount!
  const isMountedRef = useRef(true);
  const onScoresUpdatedRef = useRef(onScoresUpdated);
  const onDocumentUpdatedRef = useRef(onDocumentUpdated);
  const onClearInitialTargetRef = useRef(onClearInitialTarget);
  const onLineSelectionChangeRef = useRef(onLineSelectionChange);
  const activeFileRef = useRef<VfsFileEntry | null>(null);
  const isDirtyRef = useRef(false);
  const workspaceAbortRef = useRef<AbortController | null>(null);
  const loupeAbortRef = useRef<AbortController | null>(null);
  const loadedWorkspaceKeyRef = useRef<string>('');
  const inFlightWorkspaceKeyRef = useRef<string>('');
  const loadedLoupeKeyRef = useRef<string>('');
  const inFlightLoupeKeyRef = useRef<string>('');

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    onScoresUpdatedRef.current = onScoresUpdated;
  }, [onScoresUpdated]);
  useEffect(() => {
    onDocumentUpdatedRef.current = onDocumentUpdated;
  }, [onDocumentUpdated]);
  useEffect(() => {
    onClearInitialTargetRef.current = onClearInitialTarget;
  }, [onClearInitialTarget]);
  useEffect(() => {
    onLineSelectionChangeRef.current = onLineSelectionChange;
  }, [onLineSelectionChange]);
  useEffect(() => {
    isDirtyRef.current = isDirty;
  }, [isDirty]);

  // Restore saved UI state when switching between real projects (without wiping live state on initial default -> projectId hydration)
  useEffect(() => {
    const prevPid = prevEffectivePidRef.current;
    if (prevPid === effectivePid) return;
    prevEffectivePidRef.current = effectivePid;

    const restored = loadAnalyzerSandboxState(effectivePid);
    const hasSavedForProject = Object.keys(restored).length > 0;
    const isRealProjectSwitch = prevPid !== 'default' && effectivePid !== 'default' && prevPid !== effectivePid;

    if (!isRealProjectSwitch && !hasSavedForProject) {
      return;
    }

    if (isRealProjectSwitch || restored.centerViewMode !== undefined) setCenterViewMode(restored.centerViewMode ?? 'bridge');
    if (isRealProjectSwitch || restored.activeCategoryFilter !== undefined) setActiveCategoryFilter(restored.activeCategoryFilter ?? null);
    if (isRealProjectSwitch || restored.selectedFilePath !== undefined) setSelectedFilePath(restored.selectedFilePath ?? '');
    if (isRealProjectSwitch || restored.focusedFileLine !== undefined) setFocusedFileLine(restored.focusedFileLine ?? 1);
    if (isRealProjectSwitch || restored.selectedBundleLine !== undefined) setSelectedBundleLine(restored.selectedBundleLine ?? null);
    if (isRealProjectSwitch || restored.fileSearchQuery !== undefined) setFileSearchQuery(restored.fileSearchQuery ?? '');
    if (isRealProjectSwitch || restored.showLoupe !== undefined) setShowLoupe(restored.showLoupe ?? true);
    if (isRealProjectSwitch || restored.showInlineMdScanPanel !== undefined) {
      setShowInlineMdScanPanel(restored.showInlineMdScanPanel ?? false);
    }
    if (isRealProjectSwitch || restored.inlineMdScanPanelHeight !== undefined) {
      setInlineMdScanPanelHeight(restored.inlineMdScanPanelHeight ?? 250);
    }
    if (isRealProjectSwitch || restored.inlineScanViewMode !== undefined) {
      setInlineScanViewMode(restored.inlineScanViewMode ?? 'context');
    }
    if (isRealProjectSwitch || restored.vfsTreeScrollTop !== undefined) savedVfsTreeScrollTopRef.current = restored.vfsTreeScrollTop ?? 0;
    if (isRealProjectSwitch || restored.editorScrollTop !== undefined) savedEditorScrollTopRef.current = restored.editorScrollTop ?? 0;
  }, [effectivePid]);

  // Persist Analyzer Sandbox UI state across tab switches and reloads
  useEffect(() => {
    if (!projectId) return;
    saveAnalyzerSandboxState(effectivePid, {
      centerViewMode,
      activeCategoryFilter,
      selectedFilePath,
      focusedFileLine,
      selectedBundleLine,
      fileSearchQuery,
      showLoupe,
      showInlineMdScanPanel,
      inlineMdScanPanelHeight,
      inlineScanViewMode,
    });
  }, [
    effectivePid,
    projectId,
    centerViewMode,
    activeCategoryFilter,
    selectedFilePath,
    focusedFileLine,
    selectedBundleLine,
    fileSearchQuery,
    showLoupe,
    showInlineMdScanPanel,
    inlineMdScanPanelHeight,
    inlineScanViewMode,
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
    setBundleAttributeAudit(
      data.bundle_attribute_audit?.extracted_files_count !== undefined
        ? data.bundle_attribute_audit
        : null
    );
    setRootCauseAnalyses(Array.isArray(data.root_cause_analyses) ? data.root_cause_analyses : []);
    const scoresObj: OcrAndCorrectionScores | null =
      data.ocr_and_correction_scores?.raw_ocr_score_pct !== undefined
        ? data.ocr_and_correction_scores
        : null;
    setOcrScores(scoresObj);
    onScoresUpdatedRef.current?.(scoresObj);
    setWorkspaceVersion((v) => v + 1);

    if (files.length > 0) {
      setSelectedFilePath((curr) => {
        const match = files.find((f) => f.normalized_path === curr || f.path === curr);
        const chosen = match || files[0];
        if (!isDirtyRef.current || !match) {
          setEditorLines((chosen.content || '').split('\n'));
          setIsDirty(false);
        }
        return chosen.normalized_path || chosen.path;
      });
    }
  }, []);

  const fetchWorkspace = useCallback(
    async (force = false) => {
      const wsKey = `${apiBase}::${effectivePid}`;
      if (!force) {
        if (loadedWorkspaceKeyRef.current === wsKey) {
          setIsLoadingWorkspace(false);
          return;
        }
        if (inFlightWorkspaceKeyRef.current === wsKey) {
          return;
        }
      }
      // Only abort a previous request if switching keys or explicitly refreshing
      workspaceAbortRef.current?.abort();
      const controller = new AbortController();
      workspaceAbortRef.current = controller;
      inFlightWorkspaceKeyRef.current = wsKey;

      setIsLoadingWorkspace(true);
      try {
        const res = await fetch(
          `${apiBase}/api/analyzer/workspace/${encodeURIComponent(effectivePid)}`,
          { signal: controller.signal }
        );
        if (res.ok && !controller.signal.aborted && isMountedRef.current) {
          const data = await res.json();
          if (!controller.signal.aborted && isMountedRef.current) {
            loadedWorkspaceKeyRef.current = wsKey;
            applyWorkspacePayload(data);
          }
        }
      } catch {
        // Ignore aborts / transient network errors (loadedWorkspaceKeyRef stays unset for retry)
      } finally {
        if (inFlightWorkspaceKeyRef.current === wsKey) {
          inFlightWorkspaceKeyRef.current = '';
        }
        if (workspaceAbortRef.current === controller && isMountedRef.current) {
          setIsLoadingWorkspace(false);
        }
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

  const activeFile = useMemo(() => {
    return (
      vfsFiles.find((f) => f.normalized_path === selectedFilePath || f.path === selectedFilePath) ||
      vfsFiles[0] ||
      null
    );
  }, [vfsFiles, selectedFilePath]);

  useEffect(() => {
    activeFileRef.current = activeFile;
  }, [activeFile]);

  const emitFileLineSync = useCallback(
    (
      file: VfsFileEntry,
      targetLine: number,
      bundleLineOverride: number | null,
      source: 'analyzer_reproduced_md' | 'analyzer_editor' = 'analyzer_reproduced_md'
    ) => {
      const cleanPath = (file.normalized_path || file.path).replace(/^\/+/, '');
      const lineRec = hierarchicalLineMap?.by_file?.[cleanPath]?.[String(targetLine)];
      const parts = hierarchicalLineMap?.parts || [];
      const partNum = lineRec?.part_number ?? file.part_number ?? 1;
      const partEntry = parts.find((p) => p.part_number === partNum);
      const partOffset = partEntry ? Math.max(0, (partEntry.bundle_start_line || 1) - 1) : 0;
      const contentStart = (file.start_md_line || file.tag_start_md_line || 1) + 1;
      const resolvedBundleLn =
        bundleLineOverride ||
        lineRec?.bundle_line ||
        (contentStart + Math.max(1, targetLine) - 1);
      const resolvedGutterLn =
        lineRec?.image_gutter_line ||
        lineRec?.part_line ||
        Math.max(1, resolvedBundleLn - partOffset);

      let resolvedFrameId = lineRec?.frame_id || '';
      if (!resolvedFrameId && resolvedBundleLn > 0) {
        const l2f = lineToFrameMap[String(resolvedBundleLn)];
        if (typeof l2f === 'string') resolvedFrameId = l2f;
        else if (l2f && typeof l2f === 'object' && l2f.frame_id) resolvedFrameId = String(l2f.frame_id);
      }
      if (!resolvedFrameId && Array.isArray(file.source_frame_ids) && file.source_frame_ids.length > 0) {
        for (const sfid of file.source_frame_ids) {
          const m = /^frame_(\d+)_(\d+)/.exec(sfid);
          if (m) {
            const lo = Number(m[1]);
            const hi = Number(m[2]);
            if (resolvedGutterLn >= lo && resolvedGutterLn <= hi) {
              resolvedFrameId = sfid;
              break;
            }
          }
        }
        if (!resolvedFrameId) {
          resolvedFrameId = file.source_frame_ids[0];
        }
      }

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
    [effectivePid, hierarchicalLineMap, lineToFrameMap]
  );

  const handleSelectFile = useCallback(
    (
      file: VfsFileEntry,
      targetLine = 1,
      nextViewMode?: 'bridge' | 'editor' | 'diff' | 'lineage',
      bundleLineOverride: number | null = null,
      emitSync = true
    ) => {
      const nextPath = file.normalized_path || file.path;
      const isSameFile =
        activeFileRef.current &&
        (activeFileRef.current.normalized_path || activeFileRef.current.path) === nextPath;
      setSelectedFilePath(nextPath);
      if (!isSameFile || !isDirtyRef.current) {
        setEditorLines((file.content || '').split('\n'));
        setIsDirty(false);
      }
      setFocusedFileLine(targetLine);
      setSelectedBundleLine(bundleLineOverride);
      if (nextViewMode) {
        setCenterViewMode(nextViewMode);
      }
      if (emitSync) {
        setUserFileSelectToken((t) => t + 1);
        emitFileLineSync(
          file,
          targetLine,
          bundleLineOverride,
          nextViewMode === 'editor' ? 'analyzer_editor' : 'analyzer_reproduced_md'
        );
      }
      const edRowH = 24;
      const targetScrollTop = Math.max(0, (targetLine - 8) * edRowH);
      savedEditorScrollTopRef.current = targetScrollTop;
      setEditorScrollTop(targetScrollTop);
      setTimeout(() => {
        if (editorContainerRef.current) {
          editorContainerRef.current.scrollTop = targetScrollTop;
        }
        window.requestAnimationFrame(() => {
          const rowEl = document.getElementById(`monaco-line-${targetLine}`);
          rowEl?.scrollIntoView({ behavior: 'auto', block: 'center' });
        });
      }, 45);
    },
    [emitFileLineSync]
  );

  // Respond to cross-surface navigation targets (from FlowDag Phase 2->3 bridge or OCR Line Inspector)
  useEffect(() => {
    if (!initialTarget) return;
    if (initialTarget.viewMode) {
      setCenterViewMode(initialTarget.viewMode);
    }
    if (initialTarget.filePath && vfsFiles.length > 0) {
      const clean = initialTarget.filePath.replace(/^\/+/, '');
      const found = vfsFiles.find(
        (f) => f.normalized_path.replace(/^\/+/, '') === clean || f.path.replace(/^\/+/, '') === clean
      );
      if (found) {
        handleSelectFile(
          found,
          initialTarget.fileLine || 1,
          initialTarget.viewMode,
          initialTarget.bundleLine ?? null,
          false
        );
        setSyncScrollToken((t) => t + 1);
      }
    }
    onClearInitialTargetRef.current?.();
  }, [initialTarget, vfsFiles, handleSelectFile]);

  // Respond to bidirectional line selection sync coming from OCR Line Inspector
  useEffect(() => {
    if (!syncedLineSelection) return;
    if (syncedLineSelection.source !== 'ocr_inspector') return;
    if (syncedLineSelection.seq <= lastAppliedSyncSeqRef.current) return;
    if (vfsFiles.length === 0) return;

    lastAppliedSyncSeqRef.current = syncedLineSelection.seq;

    const applySyncedFileTarget = (
      targetFile: VfsFileEntry,
      resolvedFileLine: number,
      resolvedBundleLine: number | null
    ) => {
      const nextPath = targetFile.normalized_path || targetFile.path;
      const isSameFile =
        activeFileRef.current &&
        (activeFileRef.current.normalized_path || activeFileRef.current.path) === nextPath;
      setSelectedFilePath(nextPath);
      if (!isSameFile || !isDirtyRef.current) {
        setEditorLines((targetFile.content || '').split('\n'));
        setIsDirty(false);
      }
      setFocusedFileLine(Math.max(1, resolvedFileLine));
      setSelectedBundleLine(resolvedBundleLine);
      setSyncScrollToken((t) => t + 1);
      pendingEditorSyncLineRef.current = Math.max(1, resolvedFileLine);

      // Keep the matched file visible in the left VFS tree
      window.requestAnimationFrame(() => {
        const treeItem = vfsTreeRef.current?.querySelector(
          `[data-vfs-tree-path="${CSS.escape(nextPath.replace(/^\/+/, ''))}"]`
        ) as HTMLElement | null;
        treeItem?.scrollIntoView({ block: 'nearest' });
      });
    };

    const parts = hierarchicalLineMap?.parts || [];
    const matchedPart =
      (syncedLineSelection.partNumber
        ? parts.find((p) => p.part_number === syncedLineSelection.partNumber)
        : undefined) ||
      (syncedLineSelection.partProjectId
        ? parts.find((p) => p.project_id === syncedLineSelection.partProjectId)
        : undefined) ||
      parts.find((p) => p.project_id === effectivePid) ||
      parts[0];

    const resolvedPartNum = syncedLineSelection.partNumber || matchedPart?.part_number || 1;
    const partOffset = matchedPart ? Math.max(0, (matchedPart.bundle_start_line || 1) - 1) : 0;
    const gutterLn = syncedLineSelection.gutterLine || 0;
    const resolvedBundleLn =
      syncedLineSelection.bundleLine || (gutterLn > 0 ? partOffset + gutterLn : 0);

    let matchedFile: VfsFileEntry | undefined;
    if (syncedLineSelection.filePath) {
      const cleanFp = syncedLineSelection.filePath.replace(/^\/+/, '');
      matchedFile = vfsFiles.find(
        (f) => f.normalized_path.replace(/^\/+/, '') === cleanFp || f.path.replace(/^\/+/, '') === cleanFp
      );
    }

    if (!matchedFile && resolvedBundleLn > 0) {
      matchedFile = vfsFiles.find((f) => {
        const lo = Math.max(1, (f.tag_start_md_line ?? f.start_md_line) - 2);
        const hi = (f.end_md_line || f.start_md_line + f.actual_lines) + 1;
        return resolvedBundleLn >= lo && resolvedBundleLn <= hi;
      });
    }

    if (!matchedFile && gutterLn > 0) {
      matchedFile = vfsFiles.find((f) => {
        if ((f.part_number ?? 1) !== resolvedPartNum) return false;
        if (f.part_start_line != null && f.part_end_line != null) {
          return gutterLn >= Math.max(1, f.part_start_line - 2) && gutterLn <= f.part_end_line + 1;
        }
        return false;
      });
    }

    if (!matchedFile && syncedLineSelection.frameId) {
      matchedFile = vfsFiles.find((f) =>
        Array.isArray(f.source_frame_ids) && f.source_frame_ids.includes(syncedLineSelection.frameId!)
      );
    }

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

    // Fallback: ask backend /line-correlation when line wasn't matched locally
    if (gutterLn > 0 || resolvedBundleLn > 0) {
      const params = new URLSearchParams();
      if (resolvedBundleLn > 0) {
        params.set('bundle_line', String(resolvedBundleLn));
      } else {
        params.set('part_number', String(resolvedPartNum));
        params.set('part_line', String(gutterLn));
      }
      fetch(
        `${apiBase}/api/analyzer/workspace/${encodeURIComponent(effectivePid)}/line-correlation?${params.toString()}`
      )
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {
          const rec = d?.correlation;
          if (!isMountedRef.current || !rec?.file_path) return;
          const clean = String(rec.file_path).replace(/^\/+/, '');
          const found = vfsFiles.find(
            (f) => f.normalized_path.replace(/^\/+/, '') === clean || f.path.replace(/^\/+/, '') === clean
          );
          if (found) {
            applySyncedFileTarget(
              found,
              Number(rec.file_line || 1),
              Number(rec.bundle_line || resolvedBundleLn || 0) || null
            );
          }
        })
        .catch(() => {});
    }
  }, [syncedLineSelection, vfsFiles, hierarchicalLineMap, effectivePid, apiBase]);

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
          const rowEl = document.getElementById(`monaco-line-${ln}`);
          rowEl?.scrollIntoView({ behavior: 'auto', block: 'center' });
        } else if (editorContainerRef.current && savedEditorScrollTopRef.current > 0) {
          editorContainerRef.current.scrollTop = savedEditorScrollTopRef.current;
        }
      }
    });
    return () => window.cancelAnimationFrame(raf);
  }, [isActive, centerViewMode]);

  // Fetch Original Screen Capture Loupe for currently focused line (StrictMode-safe, deduplicated)
  const fetchLoupeForLine = useCallback(
    async (globalMdLine: number, runVlm = false, applyPatch = false, forceRefresh = false) => {
      if (!globalMdLine || globalMdLine <= 0) return;
      const loupeKey = `${effectivePid}:${globalMdLine}`;
      if (!forceRefresh && !runVlm && !applyPatch) {
        if (loadedLoupeKeyRef.current === loupeKey || inFlightLoupeKeyRef.current === loupeKey) {
          return;
        }
      }

      loupeAbortRef.current?.abort();
      const controller = new AbortController();
      loupeAbortRef.current = controller;
      inFlightLoupeKeyRef.current = loupeKey;

      setIsLoadingLoupe(true);
      try {
        const res = await fetch(
          `${apiBase}/api/analyzer/workspace/${encodeURIComponent(effectivePid)}/verify-line-from-frame`,
          {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            signal: controller.signal,
            body: JSON.stringify({
              global_md_line: globalMdLine,
              run_vlm: runVlm,
              apply_patch: applyPatch,
            }),
          }
        );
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
        if (inFlightLoupeKeyRef.current === loupeKey) {
          inFlightLoupeKeyRef.current = '';
        }
        if (loupeAbortRef.current === controller && isMountedRef.current) {
          setIsLoadingLoupe(false);
        }
      }
    },
    [apiBase, effectivePid]
  );

  // On-demand per-file hierarchical lineage lookup (~5-15 KB per selected file)
  const [fetchedFileLineMap, setFetchedFileLineMap] = useState<Record<string, HierarchicalLineRecord>>({});
  const activeFileKey = (activeFile?.normalized_path || activeFile?.path || '').replace(/^\/+/, '');
  const hasInlineFileMap = Boolean(activeFileKey && hierarchicalLineMap?.by_file?.[activeFileKey]);

  useEffect(() => {
    if (!activeFileKey) {
      setFetchedFileLineMap({});
      return;
    }
    if (hasInlineFileMap) {
      setFetchedFileLineMap(hierarchicalLineMap?.by_file?.[activeFileKey] || {});
      return;
    }
    let cancelled = false;
    fetch(
      `${apiBase}/api/analyzer/workspace/${encodeURIComponent(effectivePid)}/frame-correlations?file_path=${encodeURIComponent(activeFileKey)}`
    )
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (!cancelled && isMountedRef.current && d?.file_lines) {
          setFetchedFileLineMap(d.file_lines);
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [apiBase, effectivePid, activeFileKey, hasInlineFileMap, workspaceVersion]);

  const activeFileLineMap = useMemo<Record<string, HierarchicalLineRecord>>(() => {
    if (!activeFileKey) return {};
    return hierarchicalLineMap?.by_file?.[activeFileKey] || fetchedFileLineMap || {};
  }, [activeFileKey, hierarchicalLineMap, fetchedFileLineMap]);

  const currentLineRecord: HierarchicalLineRecord | null =
    activeFileLineMap[String(focusedFileLine)] || null;

  const currentGlobalMdLine =
    selectedBundleLine ||
    currentLineRecord?.bundle_line ||
    (activeFile ? activeFile.start_md_line + focusedFileLine : 0);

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
    if (loupeData && loupeData.global_md_line === currentGlobalMdLine && loupeData.frame_id) {
      return loupeData.frame_id;
    }
    if (currentLineRecord?.frame_id) return currentLineRecord.frame_id;
    const l2f = lineToFrameMap[String(currentGlobalMdLine)];
    if (typeof l2f === 'string' && l2f) return l2f;
    if (l2f && typeof l2f === 'object' && l2f.frame_id) return String(l2f.frame_id);
    const srcFrames = activeFile?.source_frame_ids || [];
    for (const sfid of srcFrames) {
      const m = /^frame_(\d+)_(\d+)/.exec(sfid);
      if (m) {
        const lo = Number(m[1]);
        const hi = Number(m[2]);
        if (resolvedActiveGutterLine >= lo && resolvedActiveGutterLine <= hi) {
          return sfid;
        }
      }
    }
    return loupeData?.frame_id || srcFrames[0] || '';
  }, [loupeData, currentGlobalMdLine, currentLineRecord?.frame_id, lineToFrameMap, activeFile?.source_frame_ids, resolvedActiveGutterLine]);

  // Fast reverse lookup: gutter/part line -> VFS file line for inline Reproduced MD row badges
  const gutterToFileLineMap = useMemo(() => {
    const map = new Map<number, number>();
    for (const [flKey, rec] of Object.entries(activeFileLineMap)) {
      const fl = Number(flKey);
      const gl = rec?.image_gutter_line || rec?.part_line;
      if (fl > 0 && gl && gl > 0) {
        map.set(gl, fl);
      }
    }
    if (map.size === 0 && activeFile) {
      const contentStart = (activeFile.start_md_line || activeFile.tag_start_md_line || 1) + 1;
      const total = Math.max(activeFile.actual_lines || 0, editorLines.length);
      const winStart = Math.max(1, focusedFileLine - 40);
      const winEnd = Math.min(total, focusedFileLine + 40);
      for (let fl = winStart; fl <= winEnd; fl++) {
        const bLn = contentStart + fl - 1;
        const gLn = Math.max(1, bLn - activePartOffset);
        map.set(gLn, fl);
      }
    }
    return map;
  }, [activeFileLineMap, activeFile, editorLines.length, focusedFileLine, activePartOffset]);

  // Select a line directly from the inline Reproduced MD <-> Scanned Line dock without switching views
  const handleSelectInlineDockGutterLine = useCallback(
    (clickedGutterLn: number, clickedFrameId: string) => {
      const targetBundleLn = activePartOffset + clickedGutterLn;
      setSelectedBundleLine(targetBundleLn);
      const mappedFl = gutterToFileLineMap.get(clickedGutterLn);
      const curFile = activeFileRef.current;
      let resolvedFl: number | null = mappedFl ?? null;
      if (resolvedFl === null && curFile) {
        const contentStart = (curFile.start_md_line || curFile.tag_start_md_line || 1) + 1;
        const maxFl = Math.max(curFile.actual_lines || 0, editorLines.length);
        const rel = targetBundleLn - contentStart + 1;
        if (rel >= 1 && rel <= maxFl) {
          resolvedFl = rel;
        }
      }
      if (resolvedFl !== null) {
        setFocusedFileLine(resolvedFl);
        setSyncScrollToken((t) => t + 1);
        window.setTimeout(() => {
          const rowEl = document.getElementById(`monaco-line-${resolvedFl}`);
          rowEl?.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }, 30);
      } else {
        setSyncScrollToken((t) => t + 1);
      }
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
    [activePartOffset, gutterToFileLineMap, editorLines.length, effectivePid, activePartNumber, activePartEntry?.project_id, activeFileKey]
  );

  useEffect(() => {
    if (isActive && (showLoupe || showInlineMdScanPanel) && currentGlobalMdLine > 0) {
      const t = window.setTimeout(() => {
        fetchLoupeForLine(currentGlobalMdLine, false, false, false);
      }, 150);
      return () => window.clearTimeout(t);
    }
  }, [isActive, showLoupe, showInlineMdScanPanel, currentGlobalMdLine, fetchLoupeForLine]);

  // Emit cross-surface line selection sync back to OCR Line Inspector when Reproduced Markdown selection changes
  const handleReproducedMdRowSelect = useCallback(
    (row: ReproducedMarkdownRow, filePath: string) => {
      setSelectedBundleLine(row.bundle_line > 0 ? row.bundle_line : null);
      if (row.file_line != null && row.file_line > 0) {
        setFocusedFileLine(row.file_line);
      }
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
    [effectivePid]
  );

  // Emit cross-surface line selection sync when user explicitly clicks a line in VFS Editor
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
    [effectivePid, activeFileKey]
  );

  // Run Phase III (Nodes 10 Pre-Compile OCR & Lineage -> 11 TS AST Compile -> 12 Sandbox & Dual Scores)
  const handleRunAnalyzerPipeline = async () => {
    setIsRunningAnalyzerDag(true);
    try {
      const res = await fetch(
        `${apiBase}/api/analyzer/workspace/${encodeURIComponent(effectivePid)}/run-pre-compile-fixes`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ project_id: effectivePid }),
        }
      );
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

  // Save file edits back to Sandbox VFS + state.document_lines + incremental TS AST validation
  const handleSaveFile = async (overrideLines?: string[]) => {
    if (!activeFile) return;
    const linesToSave = overrideLines || editorLines;
    const newContent = linesToSave.join('\n');
    setIsSavingFile(true);
    try {
      const res = await fetch(
        `${apiBase}/api/analyzer/workspace/${encodeURIComponent(effectivePid)}/file`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            path: activeFile.normalized_path || activeFile.path,
            content: newContent,
          }),
        }
      );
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

  // Per-file diagnostics lookup
  const diagnosticsByFile = useMemo(() => {
    const map = new Map<string, CompilerDiagnostic[]>();
    for (const d of diagnostics) {
      const key = (d.file || '').replace(/^\/+/, '');
      const list = map.get(key) || [];
      list.push(d);
      map.set(key, list);
    }
    return map;
  }, [diagnostics]);

  const activeFileDiagnosticsByLine = useMemo(() => {
    const map = new Map<number, CompilerDiagnostic[]>();
    if (!activeFile) return map;
    const key = (activeFile.normalized_path || activeFile.path).replace(/^\/+/, '');
    const list = diagnosticsByFile.get(key) || [];
    for (const d of list) {
      const ln = d.line || 1;
      const arr = map.get(ln) || [];
      arr.push(d);
      map.set(ln, arr);
    }
    return map;
  }, [activeFile, diagnosticsByFile]);

  const filteredVfsFiles = useMemo(() => {
    const q = fileSearchQuery.trim().toLowerCase();
    if (!q) return vfsFiles;
    return vfsFiles.filter((f) => (f.normalized_path || f.path).toLowerCase().includes(q));
  }, [vfsFiles, fileSearchQuery]);

  // Build live sandbox preview HTML srcDoc for the right-hand iframe
  const sandboxSrcDoc = useMemo(() => {
    const cssContent = vfsFiles
      .filter((f) => f.ext === 'css')
      .map((f) => f.content)
      .join('\n');
    const selectedCode = editorLines.join('\n');
    const fileLabel = activeFile ? activeFile.normalized_path || activeFile.path : 'No file selected';
    const errCount = diagnostics.length;

    return `<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  body {
    margin: 0;
    padding: 14px;
    background: #0d1117;
    color: #e6edf3;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, monospace;
    font-size: 12px;
  }
  .sb-card {
    background: #161b22;
    border: 1px solid #30363d;
    border-radius: 8px;
    padding: 12px;
    margin-bottom: 10px;
  }
  .sb-badge {
    display: inline-block;
    padding: 2px 7px;
    border-radius: 999px;
    font-size: 10px;
    font-weight: 700;
    background: ${errCount === 0 ? 'rgba(0,255,157,0.15)' : 'rgba(248,81,73,0.18)'};
    color: ${errCount === 0 ? '#00ff9d' : '#f85149'};
    border: 1px solid ${errCount === 0 ? 'rgba(0,255,157,0.4)' : 'rgba(248,81,73,0.4)'};
  }
  pre {
    margin: 8px 0 0;
    padding: 8px;
    background: #090d13;
    border: 1px solid #21262d;
    border-radius: 6px;
    overflow-x: auto;
    font-size: 11px;
    color: #79c0ff;
  }
  ${cssContent}
</style>
</head>
<body>
  <div class="sb-card">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
      <strong style="color:#58a6ff;">Sandbox VFS Runtime</strong>
      <span class="sb-badge">${errCount === 0 ? '✔ AST COMPILABLE' : `${errCount} TS DIAGNOSTIC(S)`}</span>
    </div>
    <div style="color:#8b949e;font-size:11px;">Active Module: <code style="color:#00ff9d;">${fileLabel}</code> (${editorLines.length} lines)</div>
    <div style="color:#8b949e;font-size:11px;margin-top:3px;">VFS Bundle: ${vfsFiles.length} file(s) mounted in memory &amp; disk</div>
    <pre>${selectedCode.slice(0, 600).replace(/</g, '&lt;').replace(/>/g, '&gt;')}</pre>
  </div>
</body>
</html>`;
  }, [vfsFiles, editorLines, activeFile, diagnostics.length, previewKey]);

  return (
    <div className="analyzer-sandbox-workspace" data-testid="analyzer-sandbox-workspace">
      {/* Left Pane (260px): VFS File Tree with Status Badges & Search Filter */}
      <aside className="analyzer-left-pane" style={{ width: '260px', flexShrink: 0 }}>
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
          <div
            style={{
              padding: '6px 10px',
              background: 'rgba(56, 189, 248, 0.06)',
              borderBottom: '1px solid #21262d',
              fontSize: '10px',
              color: '#8b949e',
              display: 'flex',
              flexDirection: 'column',
              gap: '4px',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span title="Tracked <!-- CODESCAN_FILE_START --> and <!-- CODESCAN_FILE_END --> markers">
                Markers:{' '}
                <strong style={{ color: '#58a6ff' }}>
                  {tagParseReport.markers_summary?.paired_markers_count ?? tagParseReport.total_files ?? 0}/
                  {tagParseReport.markers_summary?.total_start_markers ?? tagParseReport.total_files ?? 0}
                </strong>{' '}
                paired
              </span>
              <span>
                Healed: <strong style={{ color: '#00ff9d' }}>{tagParseReport.repaired_tags_count ?? 0}</strong>
              </span>
            </div>
            {tagParseReport.distinct_metrics_summary && (
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '9.5px' }}>
                <span title="Distinct Size (UTF-8 bytes) matches against CODESCAN_FILE_START">
                  Size:{' '}
                  <strong style={{ color: '#00ff9d' }}>
                    {tagParseReport.distinct_metrics_summary.size_matched_count}/
                    {tagParseReport.distinct_metrics_summary.total_files}
                  </strong>
                </span>
                <span title="Distinct Line Count matches against CODESCAN_FILE_START">
                  Lines:{' '}
                  <strong style={{ color: '#00ff9d' }}>
                    {tagParseReport.distinct_metrics_summary.lines_matched_count}/
                    {tagParseReport.distinct_metrics_summary.total_files}
                  </strong>
                </span>
                <span title="Distinct Character Count matches against CODESCAN_FILE_START">
                  Chars:{' '}
                  <strong style={{ color: '#00ff9d' }}>
                    {tagParseReport.distinct_metrics_summary.chars_matched_count}/
                    {tagParseReport.distinct_metrics_summary.total_files}
                  </strong>
                </span>
              </div>
            )}
          </div>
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
            <div style={{ padding: '24px 12px', textAlign: 'center', color: '#8b949e', fontSize: '11px' }}>
              Loading VFS workspace...
            </div>
          ) : filteredVfsFiles.length === 0 ? (
            <div style={{ padding: '24px 14px', textAlign: 'center', color: '#8b949e', fontSize: '11.5px' }}>
              <p style={{ marginBottom: '8px' }}>No VFS files parsed yet.</p>
              <button
                type="button"
                className="btn btn-sm btn-primary"
                onClick={handleRunAnalyzerPipeline}
                disabled={isRunningAnalyzerDag}
                style={{ margin: '0 auto' }}
              >
                <Sparkles size={11} />
                <span>Extract VFS from Markdown</span>
              </button>
            </div>
          ) : (
            filteredVfsFiles.map((file) => {
              const normPath = (file.normalized_path || file.path).replace(/^\/+/, '');
              const isSelected = normPath === selectedFilePath.replace(/^\/+/, '');
              const fileDiags = diagnosticsByFile.get(normPath) || [];
              const hasErrors = fileDiags.length > 0;
              const isTagHealed =
                file.tag_status && file.tag_status !== 'valid' && file.tag_status !== 'ok';

              return (
                <div
                  key={normPath}
                  data-vfs-tree-path={normPath}
                  className={`vfs-file-item ${isSelected ? 'active' : ''}`}
                  onClick={() => handleSelectFile(file, 1)}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', minWidth: 0, flex: 1 }}>
                    <FileCode size={13} color={hasErrors ? '#f85149' : isSelected ? '#00ff9d' : '#58a6ff'} />
                    <span
                      style={{
                        fontSize: '11.5px',
                        fontFamily: 'var(--font-mono)',
                        color: isSelected ? '#fff' : '#c9d1d9',
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap',
                      }}
                      title={normPath}
                    >
                      {normPath}
                    </span>
                  </div>

                  {/* Distinct Verification, Pre-Compile Fixes & Status Badge */}
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px', flexShrink: 0 }}>
                    {(file.pre_compile_fixes_count ?? 0) > 0 && (
                      <span
                        className="dag-phase-telemetry-chip emerald"
                        style={{ padding: '0 4px', fontSize: '8.5px' }}
                        title={`${file.pre_compile_fixes_count} pre-compile OCR fix(es) applied${file.renamed_from ? ` • Renamed from ${file.renamed_from}` : ''}`}
                        onClick={(e) => {
                          e.stopPropagation();
                          handleSelectFile(file, 1, 'diff');
                        }}
                      >
                        Δ{file.pre_compile_fixes_count}
                      </span>
                    )}
                    {file.tag_status !== 'generated' && (file.expected_lines > 0 || (file.expected_size ?? 0) > 0) && (
                      <span
                        style={{
                          fontSize: '9px',
                          fontFamily: 'var(--font-mono)',
                          padding: '1px 4px',
                          borderRadius: '4px',
                          background: file.all_metrics_match
                            ? 'rgba(0, 255, 157, 0.1)'
                            : 'rgba(227, 179, 65, 0.12)',
                          color: file.all_metrics_match ? '#00ff9d' : '#e3b341',
                          border: `1px solid ${file.all_metrics_match ? 'rgba(0,255,157,0.28)' : 'rgba(227,179,65,0.32)'}`,
                        }}
                        title={
                          `Distinct CODESCAN_FILE_START verification:\n` +
                          `• Size: ${file.actual_size ?? 0} / ${file.expected_size ?? file.size ?? 0}B (${file.size_matches ? '✔ Match' : `Δ ${file.size_delta ?? 0}B`})\n` +
                          `• Lines: ${file.actual_lines} / ${file.expected_lines} (${file.lines_matches ? '✔ Match' : `Δ ${file.line_count_delta ?? 0}`})\n` +
                          `• Chars: ${file.actual_chars ?? 0} / ${file.expected_chars ?? 0} (${file.chars_matches ? '✔ Match' : `Δ ${file.chars_delta ?? 0}`})\n` +
                          `• Markers: Ln ${file.tag_start_md_line ?? file.start_md_line} → Ln ${file.end_md_line} (${file.markers_paired !== false ? 'Paired ✔' : 'Unclosed ⚠️'})`
                        }
                      >
                        S{file.size_matches ? '✓' : '!'} L{file.lines_matches ? '✓' : '!'} C{file.chars_matches ? '✓' : '!'}
                      </span>
                    )}
                    {hasErrors ? (
                      <span className="vfs-status-badge error" title={`${fileDiags.length} TS Compiler Error(s)`}>
                        <XCircle size={10} />
                        <span>❌ {fileDiags.length}</span>
                      </span>
                    ) : isTagHealed ? (
                      <span className="vfs-status-badge healed" title={`Tag status: ${file.tag_status}`}>
                        <AlertTriangle size={10} />
                        <span>⚠️ {file.tag_status === 'metric_mismatch' ? 'Δ Metric' : 'Healed'}</span>
                      </span>
                    ) : (
                      <span className="vfs-status-badge valid" title="Valid VFS file & AST">
                        <CheckCircle2 size={10} />
                        <span>✔ Valid</span>
                      </span>
                    )}
                  </div>
                </div>
              );
            })
          )}
        </div>
      </aside>

      {/* Center Pane (Flex 1): Dual Score Dashboard + 3-Tab Switcher (VFS Editor | OCR Diff | Lineage Map) + Capture Loupe */}
      <main className="analyzer-center-pane">
        {/* Dual Score Dashboard (Raw OCR Score + OCR Correction Score + Combined + Category Chips) */}
        <DualScoreDashboardBar
          scores={ocrScores}
          activeCategoryFilter={activeCategoryFilter}
          onSelectCategoryFilter={setActiveCategoryFilter}
          onJumpToDiff={() => setCenterViewMode('diff')}
        />

        <div className="panel-header analyzer-center-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', minWidth: 0 }}>
            {/* 4-Tab Center Surface Mode Switcher */}
            <div className="analyzer-mode-tabs" role="tablist" aria-label="Analyzer Views">
              <button
                type="button"
                role="tab"
                aria-selected={centerViewMode === 'bridge'}
                className={`analyzer-mode-tab ${centerViewMode === 'bridge' ? 'active' : ''}`}
                onClick={() => setCenterViewMode('bridge')}
                data-testid="analyzer-tab-bridge"
              >
                <Link2 size={11} />
                <span>MD ↔ VFS Bridge</span>
                {rootCauseAnalyses.length > 0 && (
                  <span className="analyzer-tab-count amber">{rootCauseAnalyses.length}</span>
                )}
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={centerViewMode === 'editor'}
                className={`analyzer-mode-tab ${centerViewMode === 'editor' ? 'active' : ''}`}
                onClick={() => setCenterViewMode('editor')}
                data-testid="analyzer-tab-editor"
              >
                <Code2 size={11} />
                <span>VFS Editor</span>
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={centerViewMode === 'diff'}
                className={`analyzer-mode-tab ${centerViewMode === 'diff' ? 'active' : ''}`}
                onClick={() => setCenterViewMode('diff')}
                data-testid="analyzer-tab-diff"
              >
                <GitCompare size={11} />
                <span>OCR Diff</span>
                {diffFiles.length > 0 && (
                  <span className="analyzer-tab-count emerald">
                    {ocrScores?.counts?.changed_lines ?? diffFiles.reduce((a, b) => a + b.changed_lines_count, 0)}
                  </span>
                )}
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={centerViewMode === 'lineage'}
                className={`analyzer-mode-tab ${centerViewMode === 'lineage' ? 'active' : ''}`}
                onClick={() => setCenterViewMode('lineage')}
                data-testid="analyzer-tab-lineage"
              >
                <Network size={11} />
                <span>Lineage Map</span>
                {(hierarchicalLineMap?.bundle?.total_parts ?? 0) > 0 && (
                  <span className="analyzer-tab-count purple">
                    {hierarchicalLineMap?.bundle?.total_parts}P
                  </span>
                )}
              </button>
            </div>

            {centerViewMode === 'editor' && (
              <>
                <span style={{ color: '#f0f6fc', textTransform: 'none', fontSize: '12px', fontFamily: 'var(--font-mono)' }}>
                  {activeFile ? activeFile.normalized_path || activeFile.path : 'No file selected'}
                </span>
                {activeFile?.renamed_from && (
                  <span className="ocr-renamed-pill" title={`Auto-repaired from OCR filename ${activeFile.renamed_from}`}>
                    from {activeFile.renamed_from}
                  </span>
                )}
                {activeFile && (
                  <span style={{ fontSize: '10.5px', color: '#8b949e', textTransform: 'none' }}>
                    (P{activeFile.part_number ?? 1} · MD Ln {activeFile.tag_start_md_line ?? activeFile.start_md_line}–{activeFile.end_md_line} · {editorLines.length}L)
                  </span>
                )}
                {activeFile && activeFile.tag_status !== 'generated' && (
                  <div style={{ display: 'flex', alignItems: 'center', gap: '5px', flexWrap: 'wrap' }}>
                    <span
                      style={{
                        fontSize: '9.5px',
                        fontFamily: 'var(--font-mono)',
                        padding: '1px 5px',
                        borderRadius: '4px',
                        background: activeFile.markers_paired !== false ? 'rgba(56, 189, 248, 0.12)' : 'rgba(248, 81, 73, 0.15)',
                        color: activeFile.markers_paired !== false ? '#38bdf8' : '#f85149',
                        border: '1px solid rgba(56, 189, 248, 0.28)',
                      }}
                      title="Tracked <!-- CODESCAN_FILE_START --> and <!-- CODESCAN_FILE_END --> markdown line boundaries"
                    >
                      START L{activeFile.tag_start_md_line ?? activeFile.start_md_line} →{' '}
                      {activeFile.markers_paired !== false ? `END L${activeFile.end_md_line} ✔` : 'UNCLOSED ⚠️'}
                    </span>
                    <span
                      style={{
                        fontSize: '9.5px',
                        fontFamily: 'var(--font-mono)',
                        padding: '1px 5px',
                        borderRadius: '4px',
                        background: activeFile.lines_matches ? 'rgba(0, 255, 157, 0.1)' : 'rgba(227, 179, 65, 0.14)',
                        color: activeFile.lines_matches ? '#00ff9d' : '#e3b341',
                        border: `1px solid ${activeFile.lines_matches ? 'rgba(0,255,157,0.3)' : 'rgba(227,179,65,0.35)'}`,
                      }}
                      title={`Size: ${activeFile.actual_size ?? 0}/${activeFile.expected_size ?? activeFile.size ?? 0}B • Lines: ${activeFile.actual_lines}/${activeFile.expected_lines} • Chars: ${activeFile.actual_chars ?? 0}/${activeFile.expected_chars ?? 0}`}
                    >
                      L:{activeFile.actual_lines}/{activeFile.expected_lines} {activeFile.lines_matches ? '✔' : 'Δ'}
                    </span>
                  </div>
                )}
                {isDirty && (
                  <span style={{ fontSize: '10px', color: '#e3b341', fontWeight: 700 }}>● Modified</span>
                )}
              </>
            )}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexShrink: 0 }}>
            <button
              type="button"
              className={`btn btn-sm ${showInlineMdScanPanel ? 'btn-primary' : 'btn-outline'}`}
              onClick={() => setShowInlineMdScanPanel((v) => !v)}
              data-testid="toggle-inline-md-scan-btn"
              style={{
                padding: '2px 8px',
                fontSize: '10.5px',
                borderColor: showInlineMdScanPanel ? undefined : 'rgba(0, 255, 157, 0.45)',
                color: showInlineMdScanPanel ? undefined : '#00ff9d',
              }}
              title="View Reproduced Markdown & Associated Scanned Line side-by-side inline without switching views"
            >
              <ScanLine size={11} />
              <span>MD + Scanned</span>
            </button>
            <button
              type="button"
              className={`btn btn-sm ${showLoupe && !showInlineMdScanPanel ? 'btn-primary' : 'btn-outline'}`}
              onClick={() => {
                if (showInlineMdScanPanel) {
                  setShowInlineMdScanPanel(false);
                  setShowLoupe(true);
                } else {
                  setShowLoupe((v) => !v);
                }
              }}
              style={{ padding: '2px 8px', fontSize: '10.5px' }}
              title="Toggle compact Original Screen Capture Loupe for currently focused line"
            >
              <Eye size={11} />
              <span>Capture Loupe</span>
            </button>
            <button
              type="button"
              className="btn btn-sm btn-primary"
              onClick={() => handleSaveFile()}
              disabled={!activeFile || isSavingFile}
              style={{ padding: '2px 10px', fontSize: '10.5px' }}
              title="Save edits to Sandbox VFS + state.document_lines and run incremental TypeScript AST check"
            >
              <Save size={11} />
              <span>{isSavingFile ? 'Validating...' : 'Save & Check AST'}</span>
            </button>
          </div>
        </div>

        {/* Compact Toggleable Original Screen Capture Loupe (auto-yields when full Inline MD + Scanned dock is open) */}
        {showLoupe && !showInlineMdScanPanel && activeFile && (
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
                {currentLineRecord?.col0_risk && (
                  <span className="col0-risk-chip">COL-0 RISK</span>
                )}
                {isLoadingLoupe && <RotateCw size={11} className="spin" color="#58a6ff" />}
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <button
                  type="button"
                  className="btn btn-sm btn-outline"
                  onClick={() => setShowInlineMdScanPanel(true)}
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
                  onClick={() => fetchLoupeForLine(currentGlobalMdLine, true, false)}
                  disabled={isLoadingLoupe}
                  style={{ padding: '2px 8px', fontSize: '10px', color: '#58a6ff', borderColor: '#58a6ff44' }}
                >
                  <RotateCw size={10} />
                  <span>Re-OCR Crop</span>
                </button>
                {loupeData?.re_transcribed_text &&
                  loupeData.re_transcribed_text !== editorLines[focusedFileLine - 1] && (
                    <button
                      type="button"
                      className="btn btn-sm btn-primary"
                      onClick={() => fetchLoupeForLine(currentGlobalMdLine, false, true)}
                      style={{ padding: '2px 8px', fontSize: '10px' }}
                    >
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
                  onClick={() => setShowInlineMdScanPanel(true)}
                  title="Click to expand inline Reproduced Markdown + Scanned Frame context"
                  style={{
                    height: '32px',
                    maxWidth: '460px',
                    objectFit: 'contain',
                    borderRadius: '4px',
                    border: '1px solid #30363d',
                    background: '#010409',
                    cursor: 'pointer',
                  }}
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
        )}

        {/* Center View Body: 1) MD <-> VFS Bridge | 2) VFS Editor | 3) OCR Diff View | 4) Hierarchical Lineage Map */}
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
            onSelectFilePath={(fp, fln = 1) => {
              const target = vfsFiles.find(
                (f) => f.normalized_path.replace(/^\/+/, '') === fp.replace(/^\/+/, '') || f.path === fp
              );
              if (target) handleSelectFile(target, fln, 'bridge');
            }}
            onOpenFileInDiff={(fp, fln = 1) => {
              const target = vfsFiles.find(
                (f) => f.normalized_path.replace(/^\/+/, '') === fp.replace(/^\/+/, '') || f.path === fp
              );
              if (target) handleSelectFile(target, fln, 'diff');
            }}
            onInspectLoupe={(mdLn, fp, fln) => {
              const target = vfsFiles.find(
                (f) => f.normalized_path.replace(/^\/+/, '') === fp.replace(/^\/+/, '') || f.path === fp
              );
              if (target) {
                const nextPath = target.normalized_path || target.path;
                const isSame =
                  activeFileRef.current &&
                  (activeFileRef.current.normalized_path || activeFileRef.current.path) === nextPath;
                setSelectedFilePath(nextPath);
                if (!isSame || !isDirtyRef.current) {
                  setEditorLines((target.content || '').split('\n'));
                }
                setFocusedFileLine(fln);
              }
              setShowLoupe(true);
              fetchLoupeForLine(mdLn, false, false);
            }}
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
            onOpenFileInEditor={(fp, fln) => {
              const target = vfsFiles.find(
                (f) => f.normalized_path.replace(/^\/+/, '') === fp.replace(/^\/+/, '') || f.path === fp
              );
              if (target) handleSelectFile(target, fln, 'editor');
            }}
            onInspectLoupe={(mdLn, fp, fln) => {
              const target = vfsFiles.find(
                (f) => f.normalized_path.replace(/^\/+/, '') === fp.replace(/^\/+/, '') || f.path === fp
              );
              if (target) {
                const nextPath = target.normalized_path || target.path;
                const isSame =
                  activeFileRef.current &&
                  (activeFileRef.current.normalized_path || activeFileRef.current.path) === nextPath;
                setSelectedFilePath(nextPath);
                if (!isSame || !isDirtyRef.current) {
                  setEditorLines((target.content || '').split('\n'));
                }
                setFocusedFileLine(fln);
              }
              setShowLoupe(true);
              fetchLoupeForLine(mdLn, false, false);
            }}
            onInspectSourceGutter={onInspectSourceGutter}
          />
        ) : centerViewMode === 'lineage' ? (
          <HierarchicalLineageMapPanel
            hierarchicalLineMap={hierarchicalLineMap}
            scores={ocrScores}
            onOpenFile={(fp, fln, mode) => {
              const target = vfsFiles.find(
                (f) => f.normalized_path.replace(/^\/+/, '') === fp.replace(/^\/+/, '') || f.path === fp
              );
              if (target) handleSelectFile(target, fln, mode);
            }}
            onInspectSourceGutter={onInspectSourceGutter}
          />
        ) : (
          /* Monaco Virtual File Code Editor (virtualized for large 1,000–10,000+ line files) */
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
              <div style={{ padding: '40px', textAlign: 'center', color: '#8b949e' }}>
                Select a file from the VFS tree to inspect and edit in Monaco.
              </div>
            ) : (() => {
              const isVirtualizedEditor = editorLines.length > 350;
              const edRowH = 24;
              const edStart = isVirtualizedEditor
                ? Math.max(0, Math.floor(editorScrollTop / edRowH) - 35)
                : 0;
              const edEnd = isVirtualizedEditor
                ? Math.min(editorLines.length - 1, Math.ceil((editorScrollTop + 780) / edRowH) + 35)
                : editorLines.length - 1;
              const topPadPx = isVirtualizedEditor ? edStart * edRowH : 0;
              const botPadPx = isVirtualizedEditor
                ? Math.max(0, (editorLines.length - 1 - edEnd) * edRowH)
                : 0;
              const sliceLines = isVirtualizedEditor
                ? editorLines.slice(edStart, edEnd + 1)
                : editorLines;

              return (
                <>
                  {topPadPx > 0 && <div aria-hidden="true" style={{ height: `${topPadPx}px` }} />}
                  {sliceLines.map((lineText, localIdx) => {
                    const idx = edStart + localIdx;
                    const fileLn = idx + 1;
                    const rec = activeFileLineMap[String(fileLn)];
                    const globalLn = rec?.bundle_line || (activeFile.start_md_line + fileLn);
                    const isFocused = focusedFileLine === fileLn;
                    const lineDiags = activeFileDiagnosticsByLine.get(fileLn) || [];
                    const hasErr = lineDiags.length > 0;
                    const recFixCount = rec
                      ? (rec.fix_count ?? (Array.isArray(rec.fixes_applied) ? rec.fixes_applied.length : Number(rec.fixes_applied || 0)))
                      : 0;
                    const recFixRules = rec?.fix_rules || (Array.isArray(rec?.fixes_applied) ? rec.fixes_applied : []);
                    const hasPreFix = recFixCount > 0;
                    const isCol0 = Boolean(rec?.col0_risk);

                    return (
                      <div key={fileLn} id={`monaco-line-${fileLn}`} className="monaco-line-block">
                        <div
                          className={`monaco-line-row ${isFocused ? 'focused' : ''} ${hasErr ? 'has-error' : ''} ${hasPreFix ? 'has-ocr-fix' : ''}`}
                          onClick={() => handleUserSelectEditorLine(fileLn, rec, globalLn)}
                        >
                          <span className="monaco-gutter-file-ln" title={`File Line ${fileLn}`}>
                            {fileLn}
                          </span>
                          <span
                            className="monaco-gutter-md-ln"
                            title={`Part ${rec?.part_number ?? activeFile.part_number ?? 1}:Ln ${rec?.part_line ?? fileLn} • Bundle L${globalLn} • Gutter L${rec?.image_gutter_line ?? globalLn}`}
                          >
                            L{globalLn}
                          </span>
                          <span className="monaco-gutter-badges">
                            {hasPreFix && (
                              <span
                                className="monaco-fix-dot"
                                title={`Auto-fixed (${recFixCount}): ${recFixRules.join(', ')}`}
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setCenterViewMode('diff');
                                }}
                              >
                                ⚡
                              </span>
                            )}
                            {isCol0 && (
                              <span className="monaco-col0-dot" title="Column-0 Lost-Indentation Risk Line">
                                C0
                              </span>
                            )}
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
                            onKeyDown={(e) => {
                              if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
                                e.preventDefault();
                                handleSaveFile();
                              }
                            }}
                            spellCheck={false}
                          />
                        </div>
                        {hasErr &&
                          lineDiags.map((d, dIdx) => (
                            <div key={dIdx} className="monaco-inline-diagnostic">
                              <AlertTriangle size={11} color="#f85149" />
                              <span>
                                [TS{d.code}] Ln {d.line}:{d.column} — {d.message}
                              </span>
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
        {/* Inline Resizable Reproduced Markdown <-> Associated Scanned Line Split Dock (no view switching needed!) */}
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
            canApplyReOcrPatch={Boolean(
              loupeData?.re_transcribed_text &&
                loupeData.re_transcribed_text !== editorLines[focusedFileLine - 1]
            )}
            onJumpToOcrInspector={
              onInspectSourceGutter
                ? () =>
                    onInspectSourceGutter(
                      resolvedActiveFrameId,
                      resolvedActiveGutterLine,
                      `${activeFile.normalized_path || activeFile.path}:${focusedFileLine}`
                    )
                : undefined
            }
            onClose={() => setShowInlineMdScanPanel(false)}
          />
        )}
      </main>

      {/* Right Pane (340px): Compiler Diagnostics List + Live Sandbox Preview Iframe */}
      <aside className="analyzer-right-pane" style={{ width: '340px', flexShrink: 0 }}>
        {/* Top Half: Compiler Diagnostics List */}
        <div className="analyzer-diagnostics-section">
          <div className="panel-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <Terminal size={13} color={diagnostics.length === 0 ? '#00ff9d' : '#f85149'} />
              <span>TS Compiler Diagnostics ({diagnostics.length})</span>
            </div>
            {compilationSummary && (
              <span style={{ fontSize: '10px', color: '#00ff9d' }}>
                {compilationSummary.compilable_files ?? 0}/{compilationSummary.total_files ?? vfsFiles.length} OK
              </span>
            )}
          </div>

          <div className="diagnostics-list pane-scrollable-with-buffer">
            {diagnostics.length === 0 ? (
              <div style={{ padding: '20px 14px', textAlign: 'center', color: '#00ff9d', fontSize: '11.5px', fontFamily: 'var(--font-mono)' }}>
                ✔ Zero TypeScript syntactic or semantic diagnostics!
              </div>
            ) : (
              diagnostics.map((diag, idx) => (
                <div
                  key={`${diag.file}-${diag.line}-${diag.code}-${idx}`}
                  className="diagnostic-card-item"
                  onClick={() => {
                    const targetFile = vfsFiles.find(
                      (f) =>
                        f.normalized_path.replace(/^\/+/, '') === diag.file.replace(/^\/+/, '') ||
                        f.path.replace(/^\/+/, '') === diag.file.replace(/^\/+/, '')
                    );
                    if (targetFile) {
                      handleSelectFile(targetFile, diag.line || 1, 'editor');
                    }
                    setShowLoupe(true);
                    if (diag.global_md_line) {
                      fetchLoupeForLine(diag.global_md_line, false, false);
                    }
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '3px', gap: '6px' }}>
                    <span
                      style={{
                        color: '#f85149',
                        fontWeight: 700,
                        fontSize: '10.5px',
                        fontFamily: 'var(--font-mono)',
                        minWidth: 0,
                        flex: 1,
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap',
                      }}
                      title={`${String(diag.code).startsWith('TS') ? diag.code : `TS${diag.code}`} • ${diag.file}:${diag.line}:${diag.column}`}
                    >
                      {String(diag.code).startsWith('TS') ? diag.code : `TS${diag.code}`} • {diag.file.split('/').pop()}:{diag.line}:{diag.column}
                    </span>
                    {onInspectSourceGutter && diag.global_md_line ? (
                      <span style={{ flexShrink: 0 }}>
                        <SurfaceFlowConnector
                          variant="surface-jump"
                          fromLabel="TS"
                          toLabel={`G${(diag as any).image_gutter_line || diag.global_md_line}`}
                          accentColor="#f85149"
                          onClick={(e) => {
                            e.stopPropagation();
                            onInspectSourceGutter(
                              diag.frame_id || '',
                              (diag as any).image_gutter_line || diag.global_md_line,
                              `${String(diag.code).startsWith('TS') ? diag.code : `TS${diag.code}`} ${diag.file}:${diag.line}`
                            );
                          }}
                        />
                      </span>
                    ) : (
                      <span style={{ fontSize: '10px', color: '#58a6ff', fontFamily: 'var(--font-mono)', flexShrink: 0 }}>
                        G{(diag as any).image_gutter_line || diag.global_md_line}
                      </span>
                    )}
                  </div>
                  <div style={{ fontSize: '11px', color: '#c9d1d9', lineHeight: 1.35 }}>{diag.message}</div>
                  {diag.snippet && (
                    <code
                      style={{
                        display: 'block',
                        marginTop: '4px',
                        padding: '2px 6px',
                        background: '#0d1117',
                        borderRadius: '3px',
                        fontSize: '10px',
                        color: '#8b949e',
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap',
                      }}
                    >
                      {diag.snippet}
                    </code>
                  )}
                </div>
              ))
            )}
          </div>
        </div>

        {/* Bottom Half: Live Sandbox / Storybook Component Preview Iframe */}
        <div className="analyzer-sandbox-preview-section">
          <div className="panel-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <Layers size={13} color="#10b981" />
              <span>Live Sandbox Preview</span>
            </div>
            <button
              type="button"
              className="btn btn-sm btn-outline"
              onClick={() => setPreviewKey((k) => k + 1)}
              style={{ padding: '1px 6px', fontSize: '10px' }}
              title="Refresh Sandbox Iframe"
            >
              <RotateCw size={10} />
              <ExternalLink size={10} />
            </button>
          </div>
          <div style={{ flex: 1, position: 'relative', background: '#0d1117', overflow: 'hidden' }}>
            <iframe
              key={previewKey}
              title="Sandbox Live Preview"
              srcDoc={sandboxSrcDoc}
              sandbox="allow-scripts"
              style={{ width: '100%', height: '100%', border: 'none', display: 'block' }}
              data-testid="sandbox-preview-iframe"
            />
          </div>
        </div>
      </aside>
    </div>
  );
};

export default AnalyzerSandboxWorkspace;
