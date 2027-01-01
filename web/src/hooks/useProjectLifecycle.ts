import { useState, useRef, useCallback, useEffect } from 'react';
import type { Dispatch, MutableRefObject, SetStateAction } from 'react';
import type {
  AlignmentData,
  BundleMapSummary,
  CodescanIndexEntry,
  CodescanIndexSummary,
  DeviceInfoData,
  FrameData,
  LineData,
  MultipartBundleState,
  ProjectData,
  TokenStats,
} from '../types';
import type { DagStatusData } from '../types/dag';
import type { TelemetryData, TelemetryEvent } from '../TelemetryToaster';
import type { ProjectInitProgressState } from './useBackendPolling';
import type { ClearActiveWorkspaceOptions } from './useStudioWebSocket';
import type { SequentialRescanStatus } from '../components/workspace/CaptureWorkspacePanes';
import type { WorkspaceMode } from '../components/workspace/StudioNavbar';
import { api, apiJson, getActiveApiBase } from '../utils/apiClient';
import { bundleStemsMatchUI, normalizeBundleStemUI } from '../utils/bundleNaming';
import { getCurrentSessionId } from '../utils/sessionClient';
import { triggerFileDownload } from '../utils/formatters';
import {
  loadExplorerTreeState,
  loadOcrInspectorState,
  loadProjectSelectionChain,
  saveExplorerTreeState,
  type ProjectChainedSelection,
} from '../utils/workspaceStateStore';
import { useLatestRef } from './useLatestRef';

export interface SelectedBundleMapState {
  bundleId: string;
  bundleName: string;
  mapFileName: string;
}

export interface UseProjectLifecycleParams {
  projects: ProjectData[];
  setProjects: Dispatch<SetStateAction<ProjectData[]>>;
  activeProject: ProjectData | null;
  setActiveProject: Dispatch<SetStateAction<ProjectData | null>>;
  activeProjectRef: MutableRefObject<ProjectData | null>;
  deletedProjectIdsRef: MutableRefObject<Set<string>>;
  frames: FrameData[];
  setFrames: Dispatch<SetStateAction<FrameData[]>>;
  documentData: { total_lines: number; issue_count: number; min_line: number; max_line: number; lines: LineData[] };
  setDocumentData: Dispatch<SetStateAction<{ total_lines: number; issue_count: number; min_line: number; max_line: number; lines: LineData[] }>>;
  setTokenStats: Dispatch<SetStateAction<TokenStats>>;
  telemetry: TelemetryData;
  setTelemetry: Dispatch<SetStateAction<TelemetryData>>;
  multipartState: MultipartBundleState;
  setMultipartState: Dispatch<SetStateAction<MultipartBundleState>>;
  multipartStateRef: MutableRefObject<MultipartBundleState>;
  setAlignmentData: Dispatch<SetStateAction<AlignmentData>>;
  deviceInfo: DeviceInfoData | null;
  workspaceMode: WorkspaceMode;
  headlessMode: boolean;
  setHeadlessMode: Dispatch<SetStateAction<boolean>>;
  setForceWebUiInHeadless: Dispatch<SetStateAction<boolean>>;
  isCaptureLoopRunning: boolean;
  setIsCaptureLoopRunning: Dispatch<SetStateAction<boolean>>;
  traceFrameId: string | null;
  setTraceFrameId: Dispatch<SetStateAction<string | null>>;
  setSelectedFrameId: Dispatch<SetStateAction<string | null>>;
  setSelectedFrameIds: Dispatch<SetStateAction<Set<string>>>;
  setSelectedLineNumbers: Dispatch<SetStateAction<Set<number>>>;
  setInspectorMode: Dispatch<SetStateAction<'live' | 'single' | 'ocr_inspect'>>;
  setOcrInspectImageId: Dispatch<SetStateAction<string>>;
  setShowDag: Dispatch<SetStateAction<boolean>>;
  setSelectedDag: Dispatch<SetStateAction<'all' | 'markdown_file_change' | 'initialize' | 'capture_entire_markdown' | 'position_navigation' | 'verify_assemble' | 'post_capture_analyzer'>>;
  setProjectInitProgress: Dispatch<SetStateAction<ProjectInitProgressState | null>>;
  setSequentialRescanStatus: Dispatch<SetStateAction<SequentialRescanStatus>>;
  setStreamKey: Dispatch<SetStateAction<number>>;
  setBundleMapSummaries: Dispatch<SetStateAction<Record<string, BundleMapSummary>>>;
  lazyWindowSize: number;
  fetchLazyLines: (from?: number, to?: number, follow?: boolean, explicitProjectId?: string) => Promise<void>;
  fetchData: () => Promise<void>;
  addTelemetryEvent: (category: TelemetryEvent['category'], message: string, data?: any, dag?: TelemetryEvent['dag']) => void;
  confirm: (opts: {
    title: string;
    subtitle?: string;
    message: string;
    details?: string;
    variant?: 'info' | 'warning' | 'danger';
    confirmText?: string;
    cancelText?: string;
    autoFocus?: 'confirm' | 'cancel';
  }) => Promise<boolean>;
  showAlert: (opts: { title: string; message: string; variant?: 'info' | 'warning' | 'danger' }) => Promise<unknown>;
  projectImportInputRef: MutableRefObject<HTMLInputElement | null>;
  analyzingProjectIdRef?: MutableRefObject<string | null>;
  onProjectSelectionRestored?: (
    project: ProjectData,
    chain: ProjectChainedSelection,
    restoredFrameId: string | null
  ) => void;
}

const EMPTY_DOC = { total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [] as LineData[] };

export function useProjectLifecycle(p: UseProjectLifecycleParams) {
  const [isAutoCreatingProject, setIsAutoCreatingProject] = useState(false);
  const [isExportingMarkdown, setIsExportingMarkdown] = useState(false);
  const [isExportingProject, setIsExportingProject] = useState(false);
  const [isImportingProject, setIsImportingProject] = useState(false);
  const [deletingProjectId, setDeletingProjectId] = useState<string | null>(null);
  const [isDeletingAllProjects, setIsDeletingAllProjects] = useState(false);
  const [isPreparingScreen, setIsPreparingScreen] = useState(false);
  const [isTransitioningNextPart, setIsTransitioningNextPart] = useState(false);
  const [isScanningFolderBundle, setIsScanningFolderBundle] = useState(false);
  const [isDagP0Active, setIsDagP0Active] = useState(false);
  const [isAnyDagRunning, setIsAnyDagRunning] = useState(false);
  const [isScanHaltedOrPaused, setIsScanHaltedOrPaused] = useState(false);
  const [runningDagGroupCodes, setRunningDagGroupCodes] = useState<string[]>([]);
  const [analyzingProjectId, setAnalyzingProjectIdState] = useState<string | null>(null);
  const [capturingProjectId, setCapturingProjectIdState] = useState<string | null>(null);
  const [expandedBundleIds, setExpandedBundleIds] = useState<Set<string>>(() => {
    try {
      return new Set(loadExplorerTreeState().expandedBundleIds);
    } catch {
      return new Set();
    }
  });
  const [expandedPartKeys, setExpandedPartKeys] = useState<Set<string>>(() => {
    try {
      return new Set(loadExplorerTreeState().expandedPartKeys);
    } catch {
      return new Set();
    }
  });
  const [dagP0PartsByNum, setDagP0PartsByNum] = useState<Record<number, any>>({});
  const [selectedBundleMap, setSelectedBundleMap] = useState<SelectedBundleMapState | null>(null);
  const [verifyingCodescanProjectId, setVerifyingCodescanProjectId] = useState<string | null>(null);
  const [loadingValidationProjectId, setLoadingValidationProjectId] = useState<string | null>(null);

  const isCreatingProjectRef = useRef(false);
  const activatePartAbortRef = useRef<AbortController | null>(null);
  const internalAnalyzingProjectIdRef = useRef<string | null>(null);
  const capturingProjectIdRef = useRef<string | null>(null);
  const keepCapturingChoiceRef = useRef<string | null>(null);
  const isDagP0ActiveRef = useRef(false);
  const isAnyDagRunningRef = useRef(false);
  const isAutoCreatingProjectRef = useRef(false);
  const isScanningFolderBundleRef = useRef(false);
  const manuallyCollapsedBundleIdsRef = useRef<Set<string>>(new Set());
  const autoExpandedBundleIdsRef = useRef<Set<string>>(new Set(loadExplorerTreeState().expandedBundleIds));
  const manuallyCollapsedPartKeysRef = useRef<Set<string>>(new Set());
  const autoExpandedPartKeysRef = useRef<Set<string>>(new Set(loadExplorerTreeState().expandedPartKeys));
  const lastP0SummaryRefreshKeyRef = useRef('');
  const validationFetchTsRef = useRef<Record<string, number>>({});
  const pRef = useLatestRef(p);

  useEffect(() => { isDagP0ActiveRef.current = isDagP0Active; }, [isDagP0Active]);
  useEffect(() => { isAnyDagRunningRef.current = isAnyDagRunning; }, [isAnyDagRunning]);
  useEffect(() => { isAutoCreatingProjectRef.current = isAutoCreatingProject; }, [isAutoCreatingProject]);
  useEffect(() => { isScanningFolderBundleRef.current = isScanningFolderBundle; }, [isScanningFolderBundle]);

  // Persist Explorer tree expansion state across switches and reloads
  useEffect(() => {
    saveExplorerTreeState({ expandedBundleIds: Array.from(expandedBundleIds) });
  }, [expandedBundleIds]);

  useEffect(() => {
    saveExplorerTreeState({ expandedPartKeys: Array.from(expandedPartKeys) });
  }, [expandedPartKeys]);

  const setAnalyzingProjectIdSynced = useCallback((pid: string | null) => {
    internalAnalyzingProjectIdRef.current = pid;
    if (pRef.current.analyzingProjectIdRef) {
      pRef.current.analyzingProjectIdRef.current = pid;
    }
    setAnalyzingProjectIdState(pid);
  }, [pRef]);

  const setCapturingProjectIdSynced = useCallback((pid: string | null) => {
    capturingProjectIdRef.current = pid;
    setCapturingProjectIdState(pid);
  }, []);

  // Track the single actively capturing project ID while any capture/DAG group is running
  const isPipelineActivelyCapturing = Boolean(
    p.isCaptureLoopRunning || isDagP0Active || isAnyDagRunning || isAutoCreatingProject || isScanningFolderBundle
  );

  useEffect(() => {
    if (isPipelineActivelyCapturing) {
      const serverActivePid = p.projects.find((pr) => pr.is_active)?.id || null;
      if (!capturingProjectIdRef.current) {
        const inferred = serverActivePid || (!internalAnalyzingProjectIdRef.current ? p.activeProject?.id : null) || null;
        if (inferred) setCapturingProjectIdSynced(inferred);
      } else if (serverActivePid && serverActivePid !== capturingProjectIdRef.current) {
        // Follow automatic multi-part chaining (e.g. Part 1 -> Part 2) on the backend
        setCapturingProjectIdSynced(serverActivePid);
      }
    } else {
      keepCapturingChoiceRef.current = null;
      if (capturingProjectIdRef.current !== null) {
        setCapturingProjectIdSynced(null);
      }
    }
  }, [isPipelineActivelyCapturing, p.projects, p.activeProject?.id, setCapturingProjectIdSynced]);

  const isAnalyzingDuringCapture = Boolean(
    analyzingProjectId &&
      isPipelineActivelyCapturing &&
      (!capturingProjectId || analyzingProjectId !== capturingProjectId)
  );

  const resetTransientPipelineUiState = useCallback((dagSnapshot?: any) => {
    isCreatingProjectRef.current = false;
    setIsAutoCreatingProject(false);
    setIsScanningFolderBundle(false);
    setIsDagP0Active(false);
    setIsAnyDagRunning(false);
    setIsScanHaltedOrPaused(false);
    setRunningDagGroupCodes([]);
    pRef.current.setIsCaptureLoopRunning(false);
    pRef.current.setProjectInitProgress(null);
    pRef.current.setSequentialRescanStatus((prev) => ({ ...prev, is_running: false }));
    try {
      window.dispatchEvent(new CustomEvent('rehydrate:dag-state-reset', { detail: { dag: dagSnapshot } }));
    } catch {}
  }, [pRef]);

  const clearActiveWorkspaceState = useCallback((opts?: ClearActiveWorkspaceOptions) => {
    const cur = pRef.current;
    cur.setFrames([]);
    cur.setSelectedFrameId(null);
    cur.setSelectedFrameIds(new Set());
    cur.setSelectedLineNumbers(new Set());
    cur.setDocumentData({ ...EMPTY_DOC });
    cur.setInspectorMode('live');
    cur.setOcrInspectImageId('');
    if (opts?.clearAlignment) {
      cur.setAlignmentData((prev) => ({ ...prev, file_name: '', part_number: undefined, total_parts: undefined, is_multipart: false }));
    }
    if (opts?.clearMultipart) {
      cur.setMultipartState((prev) => ({
        ...prev,
        is_multipart: false,
        bundle_id: undefined,
        folder_name: '',
        base_prefix: '',
        map_file_name: '',
        map_file: undefined,
        map_files: [],
        bundle_map_summary: undefined,
        current_part: undefined,
        total_parts: undefined,
        next_part_number: null,
        next_file_name: null,
        available_parts: [],
        predetermined_parts: [],
        exported_parts: [],
        bundle_totals: undefined,
      }));
    }
    if (opts?.clearTelemetry) {
      cur.setTelemetry((prev) => ({
        ...prev,
        codescan_hierarchy: undefined,
        active_codescan_file: null,
        part_header_metadata: undefined,
        ocr_steering_guide: undefined,
        process_accuracy: undefined,
      }));
    }
  }, [pRef]);

  const exportResource = useCallback(async (opts: {
    endpoint: string;
    fallbackFilename: string;
    errorFallback: string;
    alertErrorFallback: string;
    headerName: 'x-markdown-download-count' | 'x-project-download-count';
    countField: 'markdown_download_count' | 'project_download_count';
    matchMode: 'project' | 'bundle';
    matchId?: string;
    kind: 'markdown' | 'project';
    successMessage: (filename: string) => string;
    logLabel: string;
  }) => {
    const setBusy = opts.kind === 'markdown' ? setIsExportingMarkdown : setIsExportingProject;
    setBusy(true);
    try {
      const { filename, response: res } = await triggerFileDownload(opts.endpoint, opts.fallbackFilename, {
        errorFallback: opts.errorFallback,
      });
      const headerCount = Number(res.headers.get(opts.headerName));
      const bump = (curCount?: number) => (Number.isFinite(headerCount) && headerCount > 0 ? headerCount : ((curCount ?? 0) + 1));
      if (opts.matchId) {
        pRef.current.setProjects((prev) =>
          prev.map((proj) => {
            const matched = opts.matchMode === 'project' ? proj.id === opts.matchId : proj.bundle_id === opts.matchId;
            return matched ? { ...proj, [opts.countField]: bump(proj[opts.countField]) } : proj;
          })
        );
        if (opts.matchMode === 'project') {
          pRef.current.setActiveProject((prev) =>
            prev && prev.id === opts.matchId ? { ...prev, [opts.countField]: bump(prev[opts.countField]) } : prev
          );
        }
      }
      pRef.current.addTelemetryEvent('SYSTEM', opts.successMessage(filename), undefined, 'system');
    } catch (e: any) {
      console.error(`[App] ${opts.logLabel} error:`, e);
      await pRef.current.showAlert({ title: 'Export Failed', message: e.message || opts.alertErrorFallback, variant: 'danger' });
    } finally {
      setBusy(false);
    }
  }, [pRef]);

  const handleExportMarkdown = useCallback(async (projectIdOrEvent?: string | React.MouseEvent, projectName?: string) => {
    const cur = pRef.current;
    const targetPid = typeof projectIdOrEvent === 'string' && projectIdOrEvent.trim() ? projectIdOrEvent.trim() : cur.activeProject?.id;
    const targetName = projectName || (targetPid ? cur.projects.find((pr) => pr.id === targetPid)?.name : undefined) || cur.activeProject?.name || 'document';
    const base = getActiveApiBase();
    const endpoint = targetPid
      ? `${base}/api/projects/${encodeURIComponent(targetPid)}/export-markdown`
      : `${base}/api/document/export-markdown`;
    await exportResource({
      endpoint,
      fallbackFilename: `${targetName}.md`,
      errorFallback: 'Failed to export markdown file',
      alertErrorFallback: 'Could not export markdown file.',
      headerName: 'x-markdown-download-count',
      countField: 'markdown_download_count',
      matchMode: 'project',
      matchId: targetPid,
      kind: 'markdown',
      successMessage: (fn) => `Verified lines saved as markdown: ${fn} ✔`,
      logLabel: 'handleExportMarkdown',
    });
  }, [exportResource, pRef]);

  const handleExportProject = useCallback(async (projectId: string, projectName?: string, includeBundle: boolean = true) => {
    await exportResource({
      endpoint: `${getActiveApiBase()}/api/projects/${encodeURIComponent(projectId)}/export?include_bundle=${includeBundle}`,
      fallbackFilename: `${projectName || projectId}.zip`,
      errorFallback: 'Failed to export project archive',
      alertErrorFallback: 'Could not export project archive.',
      headerName: 'x-project-download-count',
      countField: 'project_download_count',
      matchMode: 'project',
      matchId: projectId,
      kind: 'project',
      successMessage: (fn) => `Project archive exported: ${fn} ✔`,
      logLabel: 'handleExportProject',
    });
  }, [exportResource]);

  const handleExportBundle = useCallback(async (bundleId: string, bundleName?: string) => {
    await exportResource({
      endpoint: `${getActiveApiBase()}/api/projects/bundle/${encodeURIComponent(bundleId)}/export`,
      fallbackFilename: `${bundleName || bundleId}_bundle.zip`,
      errorFallback: 'Failed to export project bundle archive',
      alertErrorFallback: 'Could not export bundle archive.',
      headerName: 'x-project-download-count',
      countField: 'project_download_count',
      matchMode: 'bundle',
      matchId: bundleId,
      kind: 'project',
      successMessage: (fn) => `Bundle archive exported: ${fn} ✔`,
      logLabel: 'handleExportBundle',
    });
  }, [exportResource]);

  const handleExportBundleMarkdown = useCallback(async (bundleId: string, bundleName?: string) => {
    await exportResource({
      endpoint: `${getActiveApiBase()}/api/projects/bundle/${encodeURIComponent(bundleId)}/export-markdown`,
      fallbackFilename: `${bundleName || bundleId}_bundle.md`,
      errorFallback: 'Failed to export bundle markdown',
      alertErrorFallback: 'Could not export bundle markdown.',
      headerName: 'x-markdown-download-count',
      countField: 'markdown_download_count',
      matchMode: 'bundle',
      matchId: bundleId,
      kind: 'markdown',
      successMessage: (fn) => `Bundle markdown saved: ${fn} ✔`,
      logLabel: 'handleExportBundleMarkdown',
    });
  }, [exportResource]);

  const applyHydratedProjectView = useCallback((
    data: any,
    opts?: { isReadOnlyAnalysis?: boolean; skipRestoreSelection?: boolean }
  ): ProjectData | null => {
    const cur = pRef.current;
    const isReadOnly = Boolean(opts?.isReadOnlyAnalysis);
    const targetProj: ProjectData | null = data?.project || null;

    if (targetProj) {
      cur.setActiveProject(targetProj);
      if (targetProj.bundle_id && targetProj.id) {
        const prevTree = loadExplorerTreeState();
        if (prevTree.lastPartProjectByBundle[targetProj.bundle_id] !== targetProj.id) {
          saveExplorerTreeState({
            lastPartProjectByBundle: {
              ...prevTree.lastPartProjectByBundle,
              [targetProj.bundle_id]: targetProj.id,
            },
          });
        }
      }
    }
    if (Array.isArray(data?.projects)) {
      cur.setProjects(data.projects.filter((pr: any) => pr && !cur.deletedProjectIdsRef.current.has(pr.id)));
    }
    if (data?.capturing?.is_capturing && data?.capturing?.project_id) {
      setCapturingProjectIdSynced(String(data.capturing.project_id));
    }

    const hasFramesPayload = Array.isArray(data?.frames);
    const nextFrames: FrameData[] = hasFramesPayload ? data.frames : [];
    if (hasFramesPayload) {
      cur.setFrames(nextFrames);
      cur.setSelectedFrameIds(new Set());
    }

    if (!opts?.skipRestoreSelection) {
      const savedChain = targetProj?.id ? loadProjectSelectionChain(targetProj.id) : {};
      const savedOcr = targetProj?.id ? loadOcrInspectorState(targetProj.id) : {};
      const sortedNext = [...nextFrames].sort(
        (a, b) =>
          (a.page_index || 0) - (b.page_index || 0) ||
          (a.created_at || '').localeCompare(b.created_at || '') ||
          (a.top_line || 0) - (b.top_line || 0)
      );
      const preferredFrameId = savedChain.selectedFrameId || savedOcr.selectedFrameId || null;
      const restoredFrame =
        (preferredFrameId ? sortedNext.find((f) => f.frame_id === preferredFrameId) : null) ||
        sortedNext[0] ||
        null;
      const restoredFrameId = restoredFrame ? restoredFrame.frame_id : null;

      cur.setSelectedFrameId(restoredFrameId);
      cur.setOcrInspectImageId(restoredFrameId || 'dag_node3_capture_temp');
      if (savedChain.selectedLineNumber && savedChain.selectedLineNumber > 0) {
        cur.setSelectedLineNumbers(new Set([savedChain.selectedLineNumber]));
      } else {
        cur.setSelectedLineNumbers(new Set());
      }

      if (isReadOnly) {
        // Keep top-right Capture viewport in live mode while another project is actively capturing
        if (cur.traceFrameId) cur.setTraceFrameId(restoredFrame ? restoredFrame.frame_id : null);
      } else if (restoredFrame) {
        const nextMode = savedChain.inspectorMode || 'single';
        cur.setInspectorMode((curr) => (curr === 'ocr_inspect' ? 'ocr_inspect' : nextMode));
        if (cur.traceFrameId) cur.setTraceFrameId(restoredFrame.frame_id);
      } else {
        cur.setInspectorMode('live');
        if (cur.traceFrameId) cur.setTraceFrameId(null);
      }

      if (targetProj) {
        cur.onProjectSelectionRestored?.(targetProj, savedChain, restoredFrameId);
      }
    }

    if (data?.document) {
      cur.setDocumentData({
        total_lines: data.document.total_lines ?? 0,
        issue_count: data.document.issue_count ?? 0,
        min_line: data.document.min_line ?? 0,
        max_line: data.document.max_line ?? 0,
        lines: Array.isArray(data.document.lines) ? data.document.lines : [],
      });
      if (data.document.token_stats) cur.setTokenStats(data.document.token_stats);
    }

    // NEVER clobber capturing project's live DAG/Capture telemetry or multipart manifest while analyzing another project read-only
    if (!isReadOnly) {
      if (data?.telemetry) cur.setTelemetry((prev) => ({ ...prev, ...data.telemetry }));
      if (data?.token_stats) cur.setTokenStats(data.token_stats);
      if (data?.multipart_state) cur.setMultipartState((prev) => ({ ...prev, ...data.multipart_state }));
    }

    return targetProj;
  }, [pRef, setCapturingProjectIdSynced]);

  const resolveCaptureNavigationGuard = useCallback(async (
    targetProjectId: string | null,
    targetLabel: string
  ): Promise<{
    mode: 'normal_switch' | 'readonly_analyze' | 'return_to_capturing' | 'abort_and_switch';
    capturingProjectId: string | null;
    capturingName: string;
  }> => {
    const cur = pRef.current;
    const isCapturingNow = Boolean(
      cur.isCaptureLoopRunning ||
        isDagP0ActiveRef.current ||
        isAnyDagRunningRef.current ||
        isAutoCreatingProjectRef.current ||
        isScanningFolderBundleRef.current
    );
    const activeCapPid =
      capturingProjectIdRef.current ||
      cur.projects.find((pr) => pr.is_active)?.id ||
      (!internalAnalyzingProjectIdRef.current ? cur.activeProjectRef.current?.id : null) ||
      null;
    const capProjObj = activeCapPid ? cur.projects.find((pr) => pr.id === activeCapPid) : null;
    const capName = capProjObj?.bundle_name || capProjObj?.name || activeCapPid || 'the active project';

    if (!isCapturingNow) {
      return { mode: 'normal_switch', capturingProjectId: null, capturingName: '' };
    }
    if (activeCapPid && !capturingProjectIdRef.current) {
      setCapturingProjectIdSynced(activeCapPid);
    }
    if (activeCapPid && targetProjectId && targetProjectId === activeCapPid) {
      return { mode: 'return_to_capturing', capturingProjectId: activeCapPid, capturingName: capName };
    }

    // User already answered "No — Keep Capturing & Analyze" for this active capture run:
    // never interrupt, never redirect DAG, and never re-prompt!
    const runKey = activeCapPid || '__active_capture__';
    if (keepCapturingChoiceRef.current === runKey) {
      return { mode: 'readonly_analyze', capturingProjectId: activeCapPid, capturingName: capName };
    }

    const shouldAbort = await cur.confirm({
      title: 'Active Capture in Progress — Abort Capture?',
      subtitle: `Capturing: ${capName}`,
      message:
        `A live capture and DAG pipeline is currently running on "${capName}".\n\n` +
        `Do you want to ABORT the capture of "${capName}" before switching to "${targetLabel}"?\n\n` +
        `Choose "No — Keep Capturing & Analyze" to leave "${capName}" capturing uninterrupted while all your navigations analyze other projects safely.`,
      details: `Target: ${targetLabel} • Running capture: ${capName}`,
      variant: 'warning',
      confirmText: 'Yes — Abort Capture',
      cancelText: 'No — Keep Capturing & Analyze',
      autoFocus: 'cancel',
    });

    if (shouldAbort) {
      keepCapturingChoiceRef.current = null;
      return { mode: 'abort_and_switch', capturingProjectId: activeCapPid, capturingName: capName };
    }

    keepCapturingChoiceRef.current = runKey;
    return { mode: 'readonly_analyze', capturingProjectId: activeCapPid, capturingName: capName };
  }, [pRef, setCapturingProjectIdSynced]);

  const handleSwitchProject = useCallback(async (
    id: string,
    opts?: { skipRestoreSelection?: boolean; forceReadOnly?: boolean }
  ): Promise<{ mode: string; project: ProjectData | null }> => {
    const cur = pRef.current;
    setSelectedBundleMap(null);
    const targetObj = cur.projects.find((pr) => pr.id === id);
    const targetLabel = targetObj?.part_file_name || targetObj?.name || id;

    const guard = opts?.forceReadOnly
      ? { mode: 'readonly_analyze' as const, capturingProjectId: capturingProjectIdRef.current, capturingName: '' }
      : await resolveCaptureNavigationGuard(id, targetLabel);

    try {
      if (guard.mode === 'readonly_analyze') {
        setAnalyzingProjectIdSynced(id);
        const res = await api(`/api/projects/${encodeURIComponent(id)}/inspect-view`);
        if (res.ok) {
          const data = await res.json().catch(() => null);
          const proj = applyHydratedProjectView(data, {
            isReadOnlyAnalysis: true,
            skipRestoreSelection: opts?.skipRestoreSelection,
          });
          void cur.fetchLazyLines(1, Math.max(60, cur.lazyWindowSize), false, id);
          cur.addTelemetryEvent(
            'SYSTEM',
            `Analyzing "${targetLabel}" (read-only) — "${guard.capturingName || 'active capture'}" continues uninterrupted`,
            { analyzing_project_id: id, capturing_project_id: guard.capturingProjectId },
            'system'
          );
          return { mode: 'readonly_analyze', project: proj };
        }
        return { mode: 'readonly_analyze', project: null };
      }

      if (guard.mode === 'return_to_capturing') {
        setAnalyzingProjectIdSynced(null);
        // Use read-only inspect-view when returning to the live capturing project so we NEVER
        // re-activate, wipe multipart_bundle_state, or interrupt the running DAG / Teams capture!
        const res = await api(`/api/projects/${encodeURIComponent(id)}/inspect-view`);
        let proj: ProjectData | null = null;
        if (res.ok) {
          const data = await res.json().catch(() => null);
          proj = applyHydratedProjectView(data, {
            isReadOnlyAnalysis: true,
            skipRestoreSelection: opts?.skipRestoreSelection,
          });
          void cur.fetchLazyLines(1, Math.max(60, cur.lazyWindowSize), false, id);
        }
        await cur.fetchData();
        cur.addTelemetryEvent('SYSTEM', `Returned to live capturing project "${targetLabel}" (uninterrupted)`, undefined, 'system');
        return { mode: 'return_to_capturing', project: proj };
      }

      const isAborting = guard.mode === 'abort_and_switch';
      setAnalyzingProjectIdSynced(null);
      if (isAborting) {
        setCapturingProjectIdSynced(null);
      }

      const res = await api(`/api/projects/${encodeURIComponent(id)}/activate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          abort_active_capture: isAborting,
          read_only_analyze: false,
        }),
      });
      if (res.ok) {
        const data = await res.json().catch(() => null);
        const backendProtected = Boolean(data?.read_only);
        if (backendProtected) {
          setAnalyzingProjectIdSynced(id);
        } else if (isAborting) {
          resetTransientPipelineUiState();
        }
        const proj = applyHydratedProjectView(data, {
          isReadOnlyAnalysis: backendProtected,
          skipRestoreSelection: opts?.skipRestoreSelection,
        });
        void cur.fetchLazyLines(1, Math.max(60, cur.lazyWindowSize), false, backendProtected ? id : undefined);
        if (!backendProtected) {
          await cur.fetchData();
        }
        return { mode: backendProtected ? 'readonly_analyze' : guard.mode, project: proj };
      }
    } catch (e) {
      console.error('[App] handleSwitchProject error:', e);
    }
    if (!internalAnalyzingProjectIdRef.current) {
      await cur.fetchData();
    }
    return { mode: guard.mode, project: null };
  }, [
    applyHydratedProjectView,
    pRef,
    resetTransientPipelineUiState,
    resolveCaptureNavigationGuard,
    setAnalyzingProjectIdSynced,
    setCapturingProjectIdSynced,
  ]);

  const handleActivateBundlePart = useCallback(async (
    partNumber: number,
    fileName?: string,
    bundleId?: string,
    bundleName?: string,
    totalParts?: number,
    opts?: { skipRestoreSelection?: boolean }
  ) => {
    const cur = pRef.current;
    setSelectedBundleMap(null);

    // Find any already-captured DB project matching this (bundle, partNumber)
    const normBname = String(bundleName || '').trim().toLowerCase();
    const normFn = String(fileName || '').trim().toLowerCase();
    const existingPartProj = cur.projects.find((pr) => {
      if (Number(pr.part_number || 0) !== Number(partNumber || 0)) return false;
      if (bundleId && pr.bundle_id && pr.bundle_id === bundleId) return true;
      if (normBname && pr.bundle_name && pr.bundle_name.trim().toLowerCase() === normBname) return true;
      if (normFn && (pr.part_file_name || pr.name || '').trim().toLowerCase() === normFn) return true;
      return false;
    });

    const targetLabel = fileName || existingPartProj?.part_file_name || `${bundleName || 'Bundle'} Part ${partNumber}`;
    const guard = await resolveCaptureNavigationGuard(existingPartProj?.id || null, targetLabel);

    // Non-disruptive read-only analysis or returning to live capturing project
    if (guard.mode === 'readonly_analyze' || guard.mode === 'return_to_capturing') {
      if (existingPartProj?.id) {
        await handleSwitchProject(existingPartProj.id, {
          forceReadOnly: guard.mode === 'readonly_analyze',
          skipRestoreSelection: opts?.skipRestoreSelection,
        });
        return;
      }
      // Queued/uncaptured part while another project is capturing — NEVER stop or hijack capture!
      cur.addTelemetryEvent(
        'SYSTEM',
        `Part ${partNumber} ("${targetLabel}") has not been captured yet — keeping "${guard.capturingName || 'active capture'}" running uninterrupted.`,
        undefined,
        'system'
      );
      return;
    }

    const isAborting = guard.mode === 'abort_and_switch';
    setAnalyzingProjectIdSynced(null);
    if (isAborting) {
      setCapturingProjectIdSynced(null);
    }

    activatePartAbortRef.current?.abort();
    const controller = new AbortController();
    activatePartAbortRef.current = controller;
    const timeoutId = window.setTimeout(() => controller.abort(), 12000);
    let hydratedDirectly = false;
    try {
      // NEVER hijack the Android/Teams desktop file or force-resume scan on sidebar Explorer click!
      const res = await api('/api/dag/multipart/activate-part', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal: controller.signal,
        body: JSON.stringify({
          part_number: partNumber,
          file_name: fileName,
          bundle_id: bundleId,
          bundle_name: bundleName,
          total_parts: totalParts,
          serial: cur.deviceInfo?.active_serial,
          switch_device_file: false,
          resume_scan_if_running: false,
          abort_active_capture: isAborting,
          read_only_analyze: false,
        }),
      });
      if (controller.signal.aborted) return;
      if (res.ok) {
        const data = await res.json().catch(() => null);
        if (controller.signal.aborted) return;
        const backendProtected = Boolean(data?.read_only);
        if (backendProtected && data?.project?.id) {
          setAnalyzingProjectIdSynced(data.project.id);
        } else if (isAborting) {
          resetTransientPipelineUiState();
        }
        hydratedDirectly = Boolean(data?.project);
        const proj = applyHydratedProjectView(data, {
          isReadOnlyAnalysis: backendProtected,
          skipRestoreSelection: opts?.skipRestoreSelection,
        });
        if (proj?.id) {
          void cur.fetchLazyLines(1, Math.max(60, cur.lazyWindowSize), false, backendProtected ? proj.id : undefined);
        }
        if (data?.message) cur.addTelemetryEvent('SYSTEM', data.message, null, 'markdown_file_change');
      }
    } catch (e: any) {
      if (e?.name !== 'AbortError') console.error('[App] handleActivateBundlePart error:', e);
    } finally {
      window.clearTimeout(timeoutId);
      if (activatePartAbortRef.current === controller) activatePartAbortRef.current = null;
    }
    if (!hydratedDirectly && !controller.signal.aborted && !internalAnalyzingProjectIdRef.current) {
      await cur.fetchData();
    }
  }, [
    applyHydratedProjectView,
    handleSwitchProject,
    pRef,
    resetTransientPipelineUiState,
    resolveCaptureNavigationGuard,
    setAnalyzingProjectIdSynced,
    setCapturingProjectIdSynced,
  ]);

  const handleReturnToCapturingProject = useCallback(async () => {
    const cur = pRef.current;
    const capPid = capturingProjectIdRef.current || cur.projects.find((pr) => pr.is_active)?.id || null;
    if (!capPid) {
      setAnalyzingProjectIdSynced(null);
      await cur.fetchData();
      return;
    }
    await handleSwitchProject(capPid);
  }, [handleSwitchProject, pRef, setAnalyzingProjectIdSynced]);

  const handleAutoCreateProjectAndRunFullDag = useCallback(async (options?: { headlessMode?: boolean }) => {
    const cur = pRef.current;
    if (isCreatingProjectRef.current || isAutoCreatingProject) return;
    isCreatingProjectRef.current = true;
    setIsAutoCreatingProject(true);
    setIsScanHaltedOrPaused(false);
    setSelectedBundleMap(null);
    // Strictly detach any currently active/halted project in the UI BEFORE starting the new scan
    // so an existing project (e.g. DIXUI_impact) can never visually or logically bleed into the new scan!
    cur.setActiveProject(null);
    clearActiveWorkspaceState({ clearMultipart: true, clearTelemetry: true, clearAlignment: true });
    cur.setInspectorMode('live');
    cur.setOcrInspectImageId('');
    cur.setShowDag(true);
    cur.setSelectedDag('all');
    cur.setProjectInitProgress({
      active: true,
      percent: 10,
      stage: 'Aborted previous scan & detached cleanly — locating _map.md to start new scan...',
      status: 'running',
    });
    try {
      const activeSer = cur.deviceInfo?.active_serial || cur.deviceInfo?.target_serial;
      const effHeadless = typeof options?.headlessMode === 'boolean' ? options.headlessMode : cur.headlessMode;
      const res = await api('/api/projects/auto-create-and-run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          async_run: true,
          serial: activeSer,
          headless_mode: effHeadless,
          abort_active_scan: true,
          strict_new_project: true,
        }),
      });
      if (res.ok) {
        const d = await res.json();
        if (d.status === 'already_running' || d.status === 'started') {
          cur.addTelemetryEvent(
            'SYSTEM',
            d.message || (d.status === 'already_running'
              ? 'Full DAG pipeline is already running — following live progress...'
              : 'Auto-detecting bundle name, creating project without prompting, and running full DAG pipeline (P0 → P1 → P2 → P3)...'),
            d,
            'markdown_file_change'
          );
          await cur.fetchData();
          return;
        }
        if (d.status === 'error') {
          const errMsg = d.error || d.message || 'Failed to auto-detect bundle & start DAG pipeline';
          cur.addTelemetryEvent('ERROR', `Auto New Project failed: ${errMsg}`, d, 'markdown_file_change');
          cur.setProjectInitProgress({ active: true, percent: 0, stage: errMsg, status: 'error', error: errMsg });
          setIsAutoCreatingProject(false);
          return;
        }
        if (d.project) {
          if (d.project.id) cur.deletedProjectIdsRef.current.delete(d.project.id);
          cur.setActiveProject(d.project);
        }
        if (Array.isArray(d.projects)) {
          d.projects.forEach((pr: any) => { if (pr?.id) cur.deletedProjectIdsRef.current.delete(pr.id); });
          cur.setProjects(d.projects);
        }
        cur.setProjectInitProgress(null);
        setIsAutoCreatingProject(false);
        await cur.fetchData();
      } else {
        const errData = await res.json().catch(() => ({ detail: 'Failed to start auto project creation pipeline' }));
        const errMsg = errData?.detail?.message || errData?.detail || errData?.error || `HTTP ${res.status}`;
        cur.addTelemetryEvent('ERROR', `Auto New Project failed: ${errMsg}`, errData, 'markdown_file_change');
        cur.setProjectInitProgress({ active: true, percent: 0, stage: errMsg, status: 'error', error: errMsg });
        setIsAutoCreatingProject(false);
      }
    } catch (e: any) {
      const errMsg = e?.message || 'Network error starting auto project pipeline';
      cur.addTelemetryEvent('ERROR', `Auto New Project failed: ${errMsg}`, null, 'markdown_file_change');
      cur.setProjectInitProgress({ active: true, percent: 0, stage: errMsg, status: 'error', error: errMsg });
      setIsAutoCreatingProject(false);
    } finally {
      isCreatingProjectRef.current = false;
    }
  }, [isAutoCreatingProject, pRef]);

  const handleDeleteProject = useCallback(async (id: string, name?: string) => {
    const cur = pRef.current;
    const projName = name || cur.projects.find((pr) => pr.id === id)?.name || id;
    const ok = await cur.confirm({
      title: 'Delete Project',
      message: `Permanently delete project "${projName}" and all of its captured frames and ledger data?`,
      variant: 'danger',
      confirmText: 'Delete Project',
    });
    if (!ok) return;

    const deletedProjObj = cur.projects.find((pr) => pr.id === id);
    const deletedBundleId = deletedProjObj?.bundle_id || '';
    const wasActiveBeforeDelete = cur.activeProjectRef.current?.id === id;
    cur.deletedProjectIdsRef.current.add(id);
    setDeletingProjectId(id);
    if (deletedBundleId) {
      setSelectedBundleMap((prev) => (prev && prev.bundleId === deletedBundleId ? null : prev));
      const hasOtherParts = cur.projects.some((pr) => pr.id !== id && pr.bundle_id === deletedBundleId);
      if (!hasOtherParts) {
        cur.setBundleMapSummaries((prev) => {
          if (!prev || !(deletedBundleId in prev)) return prev;
          const next = { ...prev };
          delete next[deletedBundleId];
          return next;
        });
      }
    }
    const remainingAfterProjDelete = cur.projects.filter((pr) => pr.id !== id);
    cur.setProjects((prev) => prev.filter((pr) => pr.id !== id));
    if (wasActiveBeforeDelete) {
      cur.setActiveProject(remainingAfterProjDelete.find((pr) => pr.is_active) || remainingAfterProjDelete[0] || null);
    }
    if (wasActiveBeforeDelete) {
      resetTransientPipelineUiState();
      clearActiveWorkspaceState();
    }

    try {
      const res = await api(`/api/projects/${id}`, { method: 'DELETE' });
      if (res.ok || res.status === 404) {
        const delData = await res.json().catch(() => null);
        const stoppedBg = Boolean(delData?.stopped_processes?.stopped_any || delData?.stopped_processes?.stopped_global);
        if (Array.isArray(delData?.projects)) {
          const filtered = delData.projects.filter((pr: any) => pr && !cur.deletedProjectIdsRef.current.has(pr.id));
          cur.setProjects(filtered);
          const nextAct = (delData.active_project && !cur.deletedProjectIdsRef.current.has(delData.active_project.id))
            ? delData.active_project
            : (filtered.find((pr: any) => pr.is_active) || filtered[0] || null);
          cur.setActiveProject(nextAct);
          if (stoppedBg || !nextAct || wasActiveBeforeDelete) resetTransientPipelineUiState(delData?.dag);
          if (delData?.multipart_state) cur.setMultipartState(delData.multipart_state);
          if (delData?.telemetry) cur.setTelemetry(delData.telemetry);
          if (!nextAct) {
            clearActiveWorkspaceState({
              clearAlignment: true,
              clearMultipart: !delData?.multipart_state,
              clearTelemetry: true,
            });
          }
        } else if (stoppedBg || wasActiveBeforeDelete) {
          resetTransientPipelineUiState(delData?.dag);
        }
        cur.addTelemetryEvent('SYSTEM', `Deleted project "${projName}" (${id})`);
      } else {
        cur.deletedProjectIdsRef.current.delete(id);
        await cur.fetchData();
        const err = await res.json().catch(() => ({ detail: 'Failed to delete project' }));
        await cur.showAlert({ title: 'Delete Failed', message: err.detail || 'Failed to delete project.', variant: 'danger' });
      }
    } catch (e: any) {
      cur.deletedProjectIdsRef.current.delete(id);
      await cur.fetchData();
      await cur.showAlert({ title: 'Delete Error', message: e.message || 'Network error deleting project.', variant: 'danger' });
    } finally {
      setDeletingProjectId(null);
    }
  }, [clearActiveWorkspaceState, pRef, resetTransientPipelineUiState]);

  const handleDeleteBundle = useCallback(async (bundleId: string, bundleName?: string, partIds: string[] = []) => {
    const cur = pRef.current;
    const label = bundleName || bundleId;
    const ok = await cur.confirm({
      title: 'Delete Project Bundle',
      message: `Permanently delete bundle "${label}" and all of its ${partIds.length || ''} markdown parts and captured frames?`,
      variant: 'danger',
      confirmText: 'Delete Bundle',
    });
    if (!ok) return;

    partIds.forEach((pid) => cur.deletedProjectIdsRef.current.add(pid));
    setSelectedBundleMap((prev) => (prev && prev.bundleId === bundleId ? null : prev));
    cur.setBundleMapSummaries((prev) => {
      if (!prev || !(bundleId in prev)) return prev;
      const next = { ...prev };
      delete next[bundleId];
      return next;
    });
    const wasActiveInBundle = Boolean(cur.activeProjectRef.current && partIds.includes(cur.activeProjectRef.current.id));
    const remainingAfterBundleDelete = cur.projects.filter((pr) => pr.bundle_id !== bundleId && !partIds.includes(pr.id));
    cur.setProjects((prev) => prev.filter((pr) => pr.bundle_id !== bundleId && !partIds.includes(pr.id)));
    if (wasActiveInBundle) {
      cur.setActiveProject(remainingAfterBundleDelete.find((pr) => pr.is_active) || remainingAfterBundleDelete[0] || null);
    }
    if (wasActiveInBundle) {
      resetTransientPipelineUiState();
      clearActiveWorkspaceState();
    }

    try {
      const res = await api(`/api/projects/bundle/${encodeURIComponent(bundleId)}`, { method: 'DELETE' });
      if (res.ok || res.status === 404) {
        const delData = await res.json().catch(() => null);
        const stoppedBg = Boolean(delData?.stopped_processes?.stopped_any || delData?.stopped_processes?.stopped_global);
        if (Array.isArray(delData?.projects)) {
          const filtered = delData.projects.filter((pr: any) => pr && !cur.deletedProjectIdsRef.current.has(pr.id));
          cur.setProjects(filtered);
          const nextAct = delData.active_project || filtered.find((pr: any) => pr.is_active) || filtered[0] || null;
          cur.setActiveProject(nextAct);
          if (stoppedBg || !nextAct || wasActiveInBundle) resetTransientPipelineUiState(delData?.dag);
          if (delData?.multipart_state) cur.setMultipartState(delData.multipart_state);
          if (delData?.telemetry) cur.setTelemetry(delData.telemetry);
          if (!nextAct || wasActiveInBundle) {
            clearActiveWorkspaceState({
              clearAlignment: !nextAct,
              clearMultipart: !delData?.multipart_state,
              clearTelemetry: !delData?.telemetry,
            });
          }
        } else if (stoppedBg || wasActiveInBundle) {
          resetTransientPipelineUiState(delData?.dag);
        }
        cur.addTelemetryEvent('SYSTEM', `Deleted project bundle "${label}"`);
      } else {
        partIds.forEach((pid) => cur.deletedProjectIdsRef.current.delete(pid));
        await cur.fetchData();
      }
    } catch {
      partIds.forEach((pid) => cur.deletedProjectIdsRef.current.delete(pid));
      await cur.fetchData();
    }
  }, [clearActiveWorkspaceState, pRef, resetTransientPipelineUiState]);

  const handleDeleteAllSessionProjects = useCallback(async () => {
    const cur = pRef.current;
    const sid = getCurrentSessionId();
    const ok = await cur.confirm({
      title: 'Delete All Stage Projects',
      message: `Permanently delete ALL projects, captured frames, OCR lines, _map.md artifacts, dynamic backend tables, and persisted workflow telemetry for this stage (${sid})?`,
      variant: 'danger',
      confirmText: 'Delete All Projects',
    });
    if (!ok) return;

    setIsDeletingAllProjects(true);
    try {
      const res = await api(`/api/sessions/${encodeURIComponent(sid)}/projects`, { method: 'DELETE' });
      if (res.ok) {
        const data = await res.json().catch(() => null);
        const delIds: string[] = Array.isArray(data?.deleted_projects?.deleted_project_ids)
          ? data.deleted_projects.deleted_project_ids
          : [];
        delIds.forEach((pid) => cur.deletedProjectIdsRef.current.add(pid));
        setSelectedBundleMap(null);
        cur.setBundleMapSummaries({});
        const remaining = Array.isArray(data?.projects)
          ? data.projects.filter((pr: any) => pr && !cur.deletedProjectIdsRef.current.has(pr.id))
          : [];
        cur.setProjects(remaining);
        cur.setActiveProject(null);
        resetTransientPipelineUiState();
        clearActiveWorkspaceState({
          clearAlignment: true,
          clearMultipart: true,
          clearTelemetry: true,
        });
        cur.addTelemetryEvent('SYSTEM', `Cleared all projects (${delIds.length}) for session ${sid}`);
      } else {
        const err = await res.json().catch(() => ({ detail: 'Failed to delete session projects' }));
        await cur.showAlert({
          title: 'Clear Failed',
          message: err.detail || 'Failed to delete all projects for this session.',
          variant: 'danger',
        });
      }
    } catch (e: any) {
      await cur.showAlert({
        title: 'Clear Error',
        message: e?.message || 'Network error clearing session projects.',
        variant: 'danger',
      });
    } finally {
      setIsDeletingAllProjects(false);
    }
  }, [clearActiveWorkspaceState, pRef, resetTransientPipelineUiState]);

  const handleImportProject = useCallback(async (file: File) => {
    const cur = pRef.current;
    if (!file.name.toLowerCase().endsWith('.zip')) {
      await cur.showAlert({ title: 'Invalid File', message: 'Please select a .zip project or bundle archive.', variant: 'warning' });
      return;
    }
    setIsImportingProject(true);
    try {
      const formData = new FormData();
      formData.append('file', file);
      const res = await fetch(`${getActiveApiBase()}/api/projects/import`, { method: 'POST', body: formData });
      const data = await res.json();
      if (res.ok) {
        cur.addTelemetryEvent(
          'SYSTEM',
          data.is_bundle
            ? `Project bundle imported: ${data.bundle_name || data.project?.name} (${data.parts_imported || 1} parts, ${data.frames_imported} frames, ${data.lines_imported} lines) ✔`
            : `Project imported successfully: ${data.project?.name} (${data.frames_imported} frames, ${data.lines_imported} lines) ✔`,
          undefined,
          'system'
        );
        if (Array.isArray(data.projects)) {
          data.projects.forEach((pr: any) => { if (pr?.id) cur.deletedProjectIdsRef.current.delete(pr.id); });
        }
        if (data.project?.id) cur.deletedProjectIdsRef.current.delete(data.project.id);
        if (Array.isArray(data.all_projects)) {
          cur.setProjects(data.all_projects.filter((pr: any) => pr && !cur.deletedProjectIdsRef.current.has(pr.id)));
        }
        if (data.project?.id) await handleSwitchProject(data.project.id);
        else await cur.fetchData();
      } else {
        await cur.showAlert({ title: 'Import Failed', message: data.detail || 'Failed to import project archive.', variant: 'danger' });
      }
    } catch (e: any) {
      await cur.showAlert({ title: 'Import Error', message: e.message || 'Network error importing project.', variant: 'danger' });
    } finally {
      setIsImportingProject(false);
      if (cur.projectImportInputRef.current) cur.projectImportInputRef.current.value = '';
    }
  }, [handleSwitchProject, pRef]);

  const handleToggleHeadlessMode = useCallback(async () => {
    const cur = pRef.current;
    try {
      const res = await fetch(`${getActiveApiBase()}/api/dag/config/headless-mode`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ headless_mode: !cur.headlessMode }),
      });
      if (res.ok) {
        const d = await res.json();
        if (d && typeof d.headless_mode === 'boolean') {
          cur.setHeadlessMode(d.headless_mode);
          if (d.headless_mode) cur.setForceWebUiInHeadless(false);
        }
      }
    } catch (e) {
      console.error('Failed to toggle headless mode', e);
    }
  }, [pRef]);

  const handlePrepareMarkdownEditor = useCallback(async () => {
    const cur = pRef.current;
    setIsPreparingScreen(true);
    try {
      const activeSer = cur.deviceInfo?.active_serial || cur.deviceInfo?.target_serial;
      const res = await api('/api/device/prepare-markdown-editor', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ serial: activeSer }),
      });
      if (res.ok) {
        const d = await res.json();
        if (d.alignment) cur.setAlignmentData(d.alignment);
        if (d.multipart_state) cur.setMultipartState(d.multipart_state);
        cur.setStreamKey(Date.now());
      }
    } catch (e) {
      console.error('Failed to prepare markdown editor', e);
    } finally {
      setIsPreparingScreen(false);
    }
  }, [pRef]);

  const handleToggleAutoChainMultipart = useCallback(async (enabled: boolean) => {
    try {
      const res = await api('/api/dag/multipart/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ auto_chain_enabled: enabled }),
      });
      if (res.ok) {
        const d = await res.json();
        if (d.multipart_state) pRef.current.setMultipartState(d.multipart_state);
      }
    } catch (e) {
      console.error('Failed to update multipart config', e);
    }
  }, [pRef]);

  const handleTransitionNextPart = useCallback(async (autoStartLoop: boolean = true) => {
    const cur = pRef.current;
    setIsTransitioningNextPart(true);
    try {
      const activeSer = cur.deviceInfo?.active_serial || cur.deviceInfo?.target_serial;
      const res = await api('/api/dag/multipart/transition-next', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ serial: activeSer, auto_start_loop: autoStartLoop }),
      });
      if (res.ok) {
        const d = await res.json();
        if (d.multipart_state) cur.setMultipartState(d.multipart_state);
        if (d.project) cur.setActiveProject(d.project);
        cur.setStreamKey(Date.now());
      }
    } catch (e) {
      console.error('Failed to transition to next markdown part', e);
    } finally {
      setIsTransitioningNextPart(false);
    }
  }, [pRef]);

  const handlePredetermineFolderBundle = useCallback(async (reopenEditor: boolean = false) => {
    const cur = pRef.current;
    setIsScanningFolderBundle(true);
    try {
      const activeSer = cur.deviceInfo?.active_serial || cur.deviceInfo?.target_serial;
      const res = await api('/api/dag/groups/markdown_file_change/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          mode: 'scan_folder',
          async_run: true,
          serial: activeSer,
          reopen_editor: reopenEditor,
          reopen_target_part: false,
          force_rescan: true,
          inspect_part_contents: true,
        }),
      });
      if (res.ok) {
        const d = await res.json();
        if (d.status === 'started' || d.status === 'already_running') {
          cur.addTelemetryEvent(
            'SYSTEM',
            d.status === 'already_running'
              ? 'DAG Group 0 (Bundle & Map Detect) is already running — following live progress...'
              : 'DAG Group 0 (Bundle & Map Detect) started: opening _map.md in Fullscreen + Edit + Dark Mode...',
            d,
            'markdown_file_change'
          );
          await cur.fetchData();
          return;
        }
        if (d.multipart_state) cur.setMultipartState(d.multipart_state);
        if (Array.isArray(d.projects)) {
          d.projects.forEach((pr: any) => { if (pr?.id) cur.deletedProjectIdsRef.current.delete(pr.id); });
          cur.setProjects(d.projects);
        }
        if (d.project) {
          if (d.project.id) cur.deletedProjectIdsRef.current.delete(d.project.id);
          cur.setActiveProject(d.project);
          const bid = d.project.bundle_id || (
            (d.base_prefix || d.folder_name || d.project.name)
              ? `bundle_${String(d.base_prefix || d.folder_name || d.project.name).trim().toLowerCase().replace(/[^a-z0-9]+/g, '_')}`
              : ''
          );
          if (bid) autoExpandBundleOnce(bid);
        }
        const partsCount = d.predetermined_parts?.length || d.multipart_state?.predetermined_parts?.length || 0;
        const bt = d.bundle_totals || d.multipart_state?.bundle_totals || {};
        if (partsCount > 0) {
          const btSuffix = bt.total_project_files
            ? ` • Total Project Files: ${bt.total_project_files} | Size: ${bt.total_bundle_size_kb ?? 0} KB | Lines: ${(bt.total_bundle_lines ?? 0).toLocaleString()} | Chars: ${(bt.total_bundle_chars ?? 0).toLocaleString()}`
            : '';
          cur.addTelemetryEvent('SYSTEM', `DAG Node 0 (Bundle & Map Detect): Hydrated ${partsCount} markdown part(s) (MD 1 / ${partsCount})${btSuffix} ✔`, d, 'markdown_file_change');
        }
        cur.setStreamKey(Date.now());
        await cur.fetchData();
      } else {
        const errObj = await res.json().catch(() => ({}));
        const errMsg = errObj?.detail?.message || errObj?.detail || errObj?.error || `HTTP ${res.status}`;
        cur.addTelemetryEvent('ERROR', `DAG Node 0 (Bundle Detect) failed: ${errMsg}`, errObj, 'markdown_file_change');
      }
    } catch (e) {
      console.error('Failed to predetermine folder bundle via markdown_file_change DAG group', e);
    } finally {
      setIsScanningFolderBundle(false);
    }
  }, [pRef]);

  const handleStartStopCaptureLoop = useCallback(async (start: boolean, options?: { forceFreshRun?: boolean }) => {
    const cur = pRef.current;
    try {
      const activeSer = cur.deviceInfo?.active_serial || cur.deviceInfo?.target_serial;
      if (start) {
        const forceFresh = Boolean(options?.forceFreshRun);
        const maxFrameBot = cur.frames.reduce((m, f) => Math.max(m, f.bottom_line || 0), 0);
        const lastBot = Math.max(cur.telemetry?.current_bottom_line || 0, cur.documentData.max_line || 0, maxFrameBot);
        const res = await api('/api/dag/loop/start', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            serial: activeSer,
            headless_mode: cur.headlessMode,
            force_fresh_run: forceFresh,
            resume_from_line: forceFresh ? 1 : (lastBot > 0 ? lastBot + 1 : undefined),
          }),
        });
        if (res.ok) {
          setIsScanHaltedOrPaused(false);
          cur.setIsCaptureLoopRunning(true);
        }
      } else {
        const res = await api('/api/dag/loop/stop', { method: 'POST' });
        if (res.ok) cur.setIsCaptureLoopRunning(false);
      }
    } catch (e) {
      console.error('Failed to toggle capture loop', e);
    }
  }, [pRef]);

  const handleAbortScan = useCallback(async (opts?: { detachProject?: boolean; reason?: string }) => {
    const cur = pRef.current;
    const detachProject = opts?.detachProject !== undefined ? opts.detachProject : true;
    try {
      const res = await api('/api/dag/abort-scan', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          detach_project: detachProject,
          reason: opts?.reason || 'Scan aborted by user',
        }),
      });
      await api('/api/ocr/cancel-rescan-all-frames', { method: 'POST' }).catch(() => {});
      const data = res.ok ? await res.json().catch(() => null) : null;
      resetTransientPipelineUiState(data?.dag);
      if (detachProject) {
        cur.setActiveProject(null);
        clearActiveWorkspaceState({ clearMultipart: true, clearTelemetry: true, clearAlignment: true });
      }
      if (Array.isArray(data?.projects)) {
        cur.setProjects(data.projects.filter((pr: any) => pr && !cur.deletedProjectIdsRef.current.has(pr.id)));
      }
      cur.addTelemetryEvent('SYSTEM', detachProject ? 'Scan aborted and detached cleanly — ready for a new scan' : 'Active scan aborted');
      await cur.fetchData();
    } catch (e) {
      console.error('Failed to abort scan', e);
    }
  }, [clearActiveWorkspaceState, pRef, resetTransientPipelineUiState]);

  const handleStopAllPipelines = useCallback(async () => {
    const cur = pRef.current;
    try {
      await Promise.allSettled([
        api('/api/dag/stop-all', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ reason: 'Stopped all DAG groups from top-right Stop button' }),
        }),
        api('/api/ocr/cancel-rescan-all-frames', { method: 'POST' }),
      ]);
      resetTransientPipelineUiState();
      cur.addTelemetryEvent('SYSTEM', 'Stopped all running DAG groups and pipelines');
      await cur.fetchData();
    } catch (e) {
      console.error('Failed to stop all pipelines', e);
    }
  }, [pRef, resetTransientPipelineUiState]);

  const autoExpandBundleOnce = useCallback((bundleId?: string | null) => {
    const bid = String(bundleId || '').trim();
    if (!bid) return;
    if (manuallyCollapsedBundleIdsRef.current.has(bid) || autoExpandedBundleIdsRef.current.has(bid)) return;
    autoExpandedBundleIdsRef.current.add(bid);
    setExpandedBundleIds((prev) => (prev.has(bid) ? prev : new Set(prev).add(bid)));
  }, []);

  // Sidebar expand / codescan index helpers
  const toggleBundleExpanded = useCallback((bundleId: string, e?: React.MouseEvent) => {
    e?.stopPropagation();
    autoExpandedBundleIdsRef.current.add(bundleId);
    setExpandedBundleIds((prev) => {
      const next = new Set(prev);
      if (next.has(bundleId)) {
        next.delete(bundleId);
        manuallyCollapsedBundleIdsRef.current.add(bundleId);
      } else {
        next.add(bundleId);
        manuallyCollapsedBundleIdsRef.current.delete(bundleId);
      }
      return next;
    });
  }, []);

  const togglePartExpanded = useCallback((partKey: string, e?: React.MouseEvent) => {
    e?.stopPropagation();
    autoExpandedPartKeysRef.current.add(partKey);
    setExpandedPartKeys((prev) => {
      const next = new Set(prev);
      if (next.has(partKey)) {
        next.delete(partKey);
        manuallyCollapsedPartKeysRef.current.add(partKey);
      } else {
        next.add(partKey);
        manuallyCollapsedPartKeysRef.current.delete(partKey);
      }
      return next;
    });
  }, []);

  const autoExpandPartChevrons = useCallback((target: { bundleId?: string | null; partNumber?: number | null; projectId?: string | null }) => {
    const cur = pRef.current;
    const pno = Number(target.partNumber || 0);
    const resolvedBundleId = String(target.bundleId || cur.activeProjectRef.current?.bundle_id || cur.multipartStateRef.current?.bundle_id || '').trim();
    const resolvedProjectId = String(target.projectId || '').trim();
    const candidateKeys: string[] = [];
    if (resolvedBundleId && pno > 0) candidateKeys.push(`bundle_${resolvedBundleId}_part_${pno}`);
    if (resolvedProjectId) candidateKeys.push(`single_${resolvedProjectId}`);
    if (candidateKeys.length === 0) return;

    if (resolvedBundleId) {
      autoExpandBundleOnce(resolvedBundleId);
    }
    setExpandedPartKeys((prev) => {
      let changed = false;
      const next = new Set(prev);
      for (const k of candidateKeys) {
        if (!manuallyCollapsedPartKeysRef.current.has(k) && !autoExpandedPartKeysRef.current.has(k) && !next.has(k)) {
          autoExpandedPartKeysRef.current.add(k);
          next.add(k);
          changed = true;
        }
      }
      return changed ? next : prev;
    });
  }, [autoExpandBundleOnce, pRef]);

  const fetchBundleMapSummaries = useCallback(async () => {
    const data = await apiJson<any>('/api/projects/bundle-maps');
    if (data?.bundle_maps && typeof data.bundle_maps === 'object') {
      pRef.current.setBundleMapSummaries(data.bundle_maps);
    }
  }, [pRef]);

  const syncAutoExpandFromDag = useCallback((dagObj: any) => {
    if (!dagObj || typeof dagObj !== 'object') return;
    const mfcStatus = dagObj?.groups?.markdown_file_change?.status;

    const pmsNode = dagObj?.nodes?.part_metadata_scan || {};
    const dsNode = dagObj?.nodes?.part_directory_structure || {};
    const idxNode = dagObj?.nodes?.part_codescan_index || {};
    const mfcGroup = dagObj?.groups?.markdown_file_change || {};

    const pmsRows: any[] = Array.isArray(mfcGroup.p0_parts_summary) && mfcGroup.p0_parts_summary.length > 0
      ? mfcGroup.p0_parts_summary
      : Array.isArray(pmsNode.p0_parts_summary) && pmsNode.p0_parts_summary.length > 0
        ? pmsNode.p0_parts_summary
        : Array.isArray(pmsNode.parts_metadata)
          ? pmsNode.parts_metadata
          : [];
    const dsRows: any[] = Array.isArray(dsNode.parts_directory_structure) ? dsNode.parts_directory_structure : [];
    const idxRows: any[] = Array.isArray(idxNode.parts_index_summary) ? idxNode.parts_index_summary : [];

    const bmapSummary = mfcGroup.bundle_map_summary || pmsNode.bundle_map_summary;
    const dagBundleId = String(bmapSummary?.bundle_id || mfcGroup.bundle_id || pmsNode.bundle_id || '').trim();
    const dagBundleName = String(bmapSummary?.bundle_name || mfcGroup.bundle_name || pmsNode.bundle_name || '').trim();
    const incomingStem = normalizeBundleStemUI(
      dagBundleName ||
        dagBundleId ||
        pmsRows[0]?.file_name ||
        pmsRows[0]?.base_prefix ||
        dsRows[0]?.file_name ||
        idxRows[0]?.file_name
    );

    if (pmsRows.length > 0 || dsRows.length > 0 || idxRows.length > 0) {
      setDagP0PartsByNum((prev) => {
        const hasConflictingPrev = Boolean(
          incomingStem &&
            Object.values(prev).some((entry: any) => {
              const prevStem = normalizeBundleStemUI(
                entry?.file_name || entry?.base_prefix || entry?.bundle_name || entry?.bundle_id
              );
              return Boolean(prevStem && !bundleStemsMatchUI(prevStem, incomingStem));
            })
        );
        const merged: Record<number, any> = hasConflictingPrev ? {} : { ...prev };
        for (const row of pmsRows) {
          const pno = Number(row?.part_number || 0);
          if (pno > 0) {
            merged[pno] = {
              ...(merged[pno] || {}),
              ...row,
              bundle_id: row?.bundle_id || merged[pno]?.bundle_id || dagBundleId || undefined,
              bundle_name: row?.bundle_name || merged[pno]?.bundle_name || dagBundleName || undefined,
              project_id: row?.project_id || merged[pno]?.project_id || undefined,
              file_name: row?.file_name || merged[pno]?.file_name || undefined,
              base_prefix: row?.base_prefix || merged[pno]?.base_prefix || dagBundleName || undefined,
            };
          }
        }
        for (const dsRow of dsRows) {
          const pno = Number(dsRow?.part_number || 0);
          if (pno > 0) {
            merged[pno] = {
              ...(merged[pno] || {}),
              bundle_id: dsRow?.bundle_id || merged[pno]?.bundle_id || dagBundleId || undefined,
              bundle_name: dsRow?.bundle_name || merged[pno]?.bundle_name || dagBundleName || undefined,
              project_id: dsRow?.project_id || merged[pno]?.project_id || undefined,
              file_name: dsRow?.file_name || merged[pno]?.file_name || undefined,
              base_prefix: dsRow?.base_prefix || merged[pno]?.base_prefix || dagBundleName || undefined,
              directory_structure: {
                ...(merged[pno]?.directory_structure || {}),
                has_directory_structure: Boolean(dsRow.has_directory_structure || dsRow.dir_file_count > 0),
                file_count: Number(dsRow.dir_file_count || dsRow.file_ranges?.length || 0),
                ranged_file_count: Number(dsRow.ranged_file_count || 0),
                raw_tree: dsRow.raw_tree || merged[pno]?.directory_structure?.raw_tree || '',
                file_ranges: Array.isArray(dsRow.file_ranges) && dsRow.file_ranges.length > 0 ? dsRow.file_ranges : merged[pno]?.directory_structure?.file_ranges || [],
                verification_status: dsRow.verification_status || merged[pno]?.directory_structure?.verification_status,
                match_pct: dsRow.match_pct ?? merged[pno]?.directory_structure?.match_pct,
              },
            };
          }
        }
        for (const idxRow of idxRows) {
          const pno = Number(idxRow?.part_number || 0);
          if (pno > 0) {
            merged[pno] = {
              ...(merged[pno] || {}),
              bundle_id: idxRow?.bundle_id || merged[pno]?.bundle_id || dagBundleId || undefined,
              bundle_name: idxRow?.bundle_name || merged[pno]?.bundle_name || dagBundleName || undefined,
              project_id: idxRow?.project_id || merged[pno]?.project_id || undefined,
              file_name: idxRow?.file_name || merged[pno]?.file_name || undefined,
              base_prefix: idxRow?.base_prefix || merged[pno]?.base_prefix || dagBundleName || undefined,
              p0_verification: idxRow.p0_verification || merged[pno]?.p0_verification,
              codescan_index: Array.isArray(idxRow.entries) && idxRow.entries.length > 0 ? idxRow.entries : merged[pno]?.codescan_index,
              map_frames_captured: Number(idxRow.map_frames_captured ?? merged[pno]?.map_frames_captured ?? 0),
            };
          }
        }
        return merged;
      });
    }

    if (bmapSummary?.bundle_id) {
      const refreshKey = `${bmapSummary.bundle_id}_${bmapSummary.captured_at || bmapSummary.total_project_files || 0}_${mfcStatus}`;
      if (lastP0SummaryRefreshKeyRef.current !== refreshKey) {
        lastP0SummaryRefreshKeyRef.current = refreshKey;
        void fetchBundleMapSummaries();
      }
      autoExpandBundleOnce(bmapSummary.bundle_id);
    }

    const cur = pRef.current;
    const activePno = Number(cur.activeProjectRef.current?.part_number || cur.multipartStateRef.current?.current_part || 1);
    const selectedDsRow = dsRows.find((r) => Number(r?.part_number || 0) === activePno) || dsRows[0];
    if (selectedDsRow) {
      const pno = Number(selectedDsRow?.part_number || 0);
      const hasFiles = Number(selectedDsRow?.dir_file_count || 0) > 0 || (Array.isArray(selectedDsRow?.file_ranges) && selectedDsRow.file_ranges.length > 0);
      if (pno > 0 && hasFiles) {
        autoExpandPartChevrons({ bundleId: selectedDsRow.bundle_id, partNumber: pno, projectId: selectedDsRow.project_id });
      }
    }
  }, [autoExpandBundleOnce, autoExpandPartChevrons, fetchBundleMapSummaries, pRef]);

  const handleDagStatusChange = useCallback((status: DagStatusData) => {
    let computedP0Active = Boolean(status?.p0_running);
    let computedAnyActive = Boolean(
      status?.is_any_dag_running ||
        status?.capture_loop_running ||
        status?.p0_running ||
        status?.auto_pipeline_running ||
        (Array.isArray(status?.running_groups) && status.running_groups.length > 0)
    );
    const derivedCodes = new Set<string>(Array.isArray(status?.running_group_codes) ? status.running_group_codes : []);
    if (status?.dag) {
      syncAutoExpandFromDag(status.dag);
      const mfcGrpSt = status.dag.groups?.markdown_file_change?.status;
      const p0NodeActive = ['markdown_file_change', 'part_metadata_scan', 'map_position_verify', 'part_directory_structure', 'part_codescan_index'].some((id) => {
        const n = (status.dag?.nodes as any)?.[id];
        return Boolean(n && (n.is_active || n.status === 'active' || n.status === 'running'));
      });
      computedP0Active = Boolean(mfcGrpSt === 'active' || mfcGrpSt === 'running' || p0NodeActive || status.p0_running);
      if (computedP0Active) derivedCodes.add('G1');
      const groupsObj = status.dag.groups || {};
      for (const [gk, gv] of Object.entries(groupsObj)) {
        if (gv && (gv.status === 'active' || gv.status === 'running')) {
          computedAnyActive = true;
          if (gk.includes('bundle_map') || gk === 'markdown_file_change') derivedCodes.add('G1');
          else if (gk.includes('init')) derivedCodes.add('G2');
          else if (gk.includes('capture')) derivedCodes.add('G3');
          else if (gk.includes('ocr') || gk.includes('verify')) derivedCodes.add('G4');
          else if (gk.includes('troubleshoot')) derivedCodes.add('R');
          else if (gk.includes('analyzer')) derivedCodes.add('G5');
        }
      }
      const nodesObj = status.dag.nodes || {};
      for (const n of Object.values(nodesObj)) {
        if (n && ((n as any).is_active || (n as any).status === 'active' || (n as any).status === 'running')) {
          computedAnyActive = true;
        }
      }
    }
    if (status?.capture_loop_running) derivedCodes.add('G3');
    const ld = status?.loop_diagnosis;
    const isHalted = Boolean(
      ld &&
        ld.status !== 'ABORTED' &&
        !ld.is_complete &&
        ld.status !== 'COMPLETED' &&
        (ld.is_stalled ||
          ld.status === 'STALLED' ||
          (!ld.loop_running &&
            (ld.manual_attention_required ||
              ld.headless_status === 'STOPPED' ||
              ld.orchestration_status === 'PAUSED')))
    );
    const anyRunningNow = Boolean(computedAnyActive || computedP0Active || derivedCodes.size > 0);
    setIsDagP0Active(computedP0Active);
    setIsAnyDagRunning(anyRunningNow);
    setIsScanHaltedOrPaused(isHalted);
    setRunningDagGroupCodes(Array.from(derivedCodes));
    if (!computedP0Active && status?.p0_running === false) {
      setIsScanningFolderBundle(false);
    }
    if (!anyRunningNow && status?.capture_loop_running === false && status?.p0_running === false && status?.auto_pipeline_running === false) {
      setIsScanningFolderBundle(false);
      setIsAutoCreatingProject(false);
      isCreatingProjectRef.current = false;
    } else if (typeof status?.auto_pipeline_running === 'boolean') {
      setIsAutoCreatingProject(status.auto_pipeline_running && !status.capture_loop_running);
    }
  }, [syncAutoExpandFromDag]);

  const mergePreservingCodescanChecks = useCallback(
    (prevIdx?: CodescanIndexEntry[] | null, nextIdx?: CodescanIndexEntry[] | null): CodescanIndexEntry[] | undefined => {
      if (!Array.isArray(nextIdx)) return Array.isArray(prevIdx) ? prevIdx : undefined;
      if (!Array.isArray(prevIdx) || prevIdx.length === 0) return nextIdx;
      const prevByKey = new Map<string, CodescanIndexEntry>();
      for (const item of prevIdx) {
        const key = String(item?.normalized_path || item?.path || '').toLowerCase();
        if (key) prevByKey.set(key, item);
      }
      return nextIdx.map((item) => {
        if (item?.attribute_checks && Object.keys(item.attribute_checks).length > 0) return item;
        const key = String(item?.normalized_path || item?.path || '').toLowerCase();
        const prevItem = key ? prevByKey.get(key) : undefined;
        if (prevItem?.attribute_checks && Object.keys(prevItem.attribute_checks).length > 0) {
          return { ...item, attribute_checks: prevItem.attribute_checks };
        }
        return item;
      });
    },
    []
  );

  const applyCodescanIndexUpdate = useCallback((projectId: string, updatedIdx: CodescanIndexEntry[], updatedSum?: CodescanIndexSummary) => {
    const cur = pRef.current;
    cur.setProjects((prev) => prev.map((pr) => (pr.id === projectId ? { ...pr, codescan_index: updatedIdx, codescan_index_summary: updatedSum ?? pr.codescan_index_summary } : pr)));
    cur.setActiveProject((prev) => (prev && prev.id === projectId ? { ...prev, codescan_index: updatedIdx, codescan_index_summary: updatedSum ?? prev.codescan_index_summary } : prev));
    cur.setTelemetry((prev) => {
      const curActiveId = cur.activeProjectRef.current?.id;
      if (curActiveId && curActiveId !== projectId) return prev;
      return { ...prev, codescan_index: updatedIdx, codescan_index_summary: updatedSum ?? (prev as any).codescan_index_summary, codescan_index_project_id: projectId };
    });
  }, [pRef]);

  const handleVerifyPartCodescanIndex = useCallback(async (projectId: string, e?: React.MouseEvent) => {
    e?.stopPropagation();
    if (!projectId) return;
    setVerifyingCodescanProjectId(projectId);
    try {
      const res = await api(`/api/projects/${encodeURIComponent(projectId)}/codescan-index/verify`, { method: 'POST' });
      if (res.ok) {
        const data = await res.json();
        applyCodescanIndexUpdate(projectId, Array.isArray(data.codescan_index) ? data.codescan_index : [], data.codescan_index_summary);
        validationFetchTsRef.current[projectId] = Date.now();
      }
    } catch {}
    setVerifyingCodescanProjectId(null);
  }, [applyCodescanIndexUpdate]);

  const handleToggleSkipFile = useCallback(async (opts: {
    projectId?: string;
    bundleId?: string;
    partNumber: number;
    entry: CodescanIndexEntry;
    skipped: boolean;
    reason?: string;
  }) => {
    const { projectId, bundleId, partNumber, entry, skipped, reason } = opts;
    const filePath = String(entry.normalized_path || entry.path || entry.short_name || '').trim();
    if (!filePath && !entry.file_number) return;
    const shortName = entry.short_name || filePath.split('/').pop() || filePath;
    const cur = pRef.current;

    const url = projectId
      ? `/api/projects/${encodeURIComponent(projectId)}/files/skip`
      : bundleId && partNumber > 0
      ? `/api/bundles/${encodeURIComponent(bundleId)}/parts/${partNumber}/files/skip`
      : '';
    if (!url) return;

    try {
      const res = await api(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          file_path: filePath,
          normalized_path: entry.normalized_path || entry.path,
          file_number: entry.file_number || 0,
          skipped,
          reason: reason || (skipped ? 'Flagged to skip in sidebar file tree' : ''),
          project_id: projectId,
          bundle_id: bundleId,
          part_number: partNumber,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        cur.addTelemetryEvent('ERROR', `Failed to update skip flag for ${shortName}: ${err.detail || res.statusText}`);
        return;
      }
      const data = await res.json();
      const updatedIdx: CodescanIndexEntry[] = Array.isArray(data.codescan_index) ? data.codescan_index : [];
      const updatedSum: CodescanIndexSummary | undefined = data.codescan_index_summary;
      const effPid = String(data.project_id || projectId || '');

      if (updatedIdx.length > 0) {
        if (effPid) {
          applyCodescanIndexUpdate(effPid, updatedIdx, updatedSum);
        }
        if (partNumber > 0) {
          cur.setMultipartState((prev) =>
            !Array.isArray(prev.predetermined_parts) || prev.predetermined_parts.length === 0
              ? prev
              : {
                  ...prev,
                  predetermined_parts: prev.predetermined_parts.map((pt) =>
                    Number(pt.part_number || 0) === partNumber
                      ? { ...pt, codescan_index: updatedIdx, codescan_index_summary: updatedSum ?? pt.codescan_index_summary }
                      : pt
                  ),
                }
          );
          setDagP0PartsByNum((prev) => {
            const existing = prev[partNumber];
            if (!existing) return prev;
            if (effPid && existing.project_id && String(existing.project_id) !== effPid) return prev;
            const existStem = normalizeBundleStemUI(
              existing.file_name || existing.base_prefix || existing.bundle_name || existing.bundle_id
            );
            const targetStem = normalizeBundleStemUI(bundleId);
            if (existStem && targetStem && !bundleStemsMatchUI(existStem, targetStem)) return prev;
            return {
              ...prev,
              [partNumber]: {
                ...existing,
                codescan_index: updatedIdx,
                codescan_index_summary: updatedSum ?? existing.codescan_index_summary,
              },
            };
          });
        }
      }

      // When unskipping an auto-skipped master file from the sidebar, also mirror the
      // force_recapture override to the Platform Master Registry so scan audits stay synced.
      if (!skipped && entry.auto_skipped_master && entry.platform_project_id) {
        void api(
          `/api/platform/projects/${encodeURIComponent(entry.platform_project_id)}/files/override-skip`,
          {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              normalized_path: entry.platform_normalized_path || entry.normalized_path || entry.path,
              project_id: effPid || projectId,
              force_recapture: true,
            }),
          }
        ).catch(() => {});
      }

      const nextPlan = data.skip_plan;
      const planNote = skipped
        ? nextPlan?.action === 'jump_to_next_file' && nextPlan?.next_start_line
          ? ` — will jump directly to '${nextPlan.next_file_name}' at L${nextPlan.next_start_line}`
          : nextPlan?.all_remaining_skipped
          ? ` — no remaining files in Part ${partNumber}; will advance to next part`
          : ''
        : '';
      cur.addTelemetryEvent(
        'SYSTEM',
        skipped
          ? `⏭️ Flagged ${shortName} (Part ${partNumber}) to SKIP${planNote}`
          : `↩️ Restored ${shortName} (Part ${partNumber}) to active capture`
      );
    } catch (e: any) {
      cur.addTelemetryEvent('ERROR', `Skip toggle error for ${shortName}: ${e?.message || 'network error'}`);
    }
  }, [applyCodescanIndexUpdate, pRef]);

  const handleLoadPartFileValidationDetails = useCallback(async (projectId: string, entry: CodescanIndexEntry) => {
    if (!projectId) return;
    const hasChecksAlready = Boolean(entry.attribute_checks && Object.keys(entry.attribute_checks).length > 0);
    if (hasChecksAlready && Date.now() - (validationFetchTsRef.current[projectId] || 0) < 4000) return;
    setLoadingValidationProjectId(projectId);
    try {
      const res = await api(`/api/projects/${encodeURIComponent(projectId)}/codescan-index`);
      if (res.ok) {
        const data = await res.json();
        const freshIdx: CodescanIndexEntry[] = Array.isArray(data.codescan_index) ? data.codescan_index : [];
        if (freshIdx.length > 0) applyCodescanIndexUpdate(projectId, freshIdx, data.codescan_index_summary);
        validationFetchTsRef.current[projectId] = Date.now();
        const targetNorm = (entry.normalized_path || entry.path || '').toLowerCase();
        const matchedFresh = freshIdx.find((item) => (item.normalized_path || item.path || '').toLowerCase() === targetNorm);
        const freshHasChecks = Boolean(matchedFresh?.attribute_checks && Object.keys(matchedFresh.attribute_checks).length > 0);
        const cur = pRef.current;
        const projObj = cur.projects.find((pr) => pr.id === projectId) || (cur.activeProjectRef.current?.id === projectId ? cur.activeProjectRef.current : null);
        const hasCapturedContent = Boolean((projObj?.frame_count ?? 0) > 0 || (projObj?.line_count ?? 0) > 0);
        if (!freshHasChecks && hasCapturedContent && verifyingCodescanProjectId !== projectId) {
          await handleVerifyPartCodescanIndex(projectId);
        }
      }
    } catch {}
    setLoadingValidationProjectId((prev) => (prev === projectId ? null : prev));
  }, [applyCodescanIndexUpdate, handleVerifyPartCodescanIndex, pRef, verifyingCodescanProjectId]);

  useEffect(() => {
    return () => {
      activatePartAbortRef.current?.abort();
    };
  }, []);

  return {
    isCreatingProjectRef,
    isAutoCreatingProject,
    setIsAutoCreatingProject,
    isExportingMarkdown,
    isExportingProject,
    isImportingProject,
    deletingProjectId,
    isDeletingAllProjects,
    isPreparingScreen,
    isTransitioningNextPart,
    isScanningFolderBundle,
    isDagP0Active,
    isAnyDagRunning,
    isScanHaltedOrPaused,
    runningDagGroupCodes,
    analyzingProjectId,
    setAnalyzingProjectId: setAnalyzingProjectIdSynced,
    capturingProjectId,
    isAnalyzingDuringCapture,
    handleReturnToCapturingProject,
    expandedBundleIds,
    setExpandedBundleIds,
    autoExpandBundleOnce,
    expandedPartKeys,
    dagP0PartsByNum,
    setDagP0PartsByNum,
    selectedBundleMap,
    setSelectedBundleMap,
    verifyingCodescanProjectId,
    loadingValidationProjectId,
    resetTransientPipelineUiState,
    clearActiveWorkspaceState,
    handleExportMarkdown,
    handleExportProject,
    handleExportBundle,
    handleExportBundleMarkdown,
    handleSwitchProject,
    handleActivateBundlePart,
    handleAutoCreateProjectAndRunFullDag,
    handleDeleteProject,
    handleDeleteBundle,
    handleDeleteAllSessionProjects,
    handleImportProject,
    handleToggleHeadlessMode,
    handlePrepareMarkdownEditor,
    handleToggleAutoChainMultipart,
    handleTransitionNextPart,
    handlePredetermineFolderBundle,
    handleStartStopCaptureLoop,
    handleStopAllPipelines,
    handleAbortScan,
    toggleBundleExpanded,
    togglePartExpanded,
    autoExpandPartChevrons,
    fetchBundleMapSummaries,
    syncAutoExpandFromDag,
    handleDagStatusChange,
    mergePreservingCodescanChecks,
    handleVerifyPartCodescanIndex,
    handleToggleSkipFile,
    handleLoadPartFileValidationDetails,
  };
}
