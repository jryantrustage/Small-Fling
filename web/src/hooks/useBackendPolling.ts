import { useState, useEffect, useRef, useCallback } from 'react';
import type { Dispatch, MutableRefObject, SetStateAction } from 'react';
import type {
  AlignmentData,
  BundleMapSummary,
  CodescanIndexEntry,
  DesktopVerificationInfo,
  DeviceInfoData,
  FrameData,
  LineData,
  MultipartBundleState,
  ProjectData,
  RecaptureItem,
  TokenStats,
} from '../types';
import type { TelemetryData, TelemetryEvent } from '../TelemetryToaster';
import {
  api,
  apiJson,
  CONFIGURED_API_BASE,
  getActiveApiBase,
  getDirectBackendBase,
  isViteDevServerAlive,
  POLL_INTERVAL_MS,
  setActiveApiBase,
  withTimeoutInit,
} from '../utils/apiClient';
import { loadOcrInspectorState, loadProjectSelectionChain } from '../utils/workspaceStateStore';
import { useLatestRef } from './useLatestRef';

export const SERVER_RESYNCED_EVENT = 'rehydrate:server-resynced';

export type ConnectionLifecyclePhase =
  | 'establishing'
  | 'connected'
  | 'retry_countdown'
  | 'initializing_sync';

export interface ConnectionSyncState {
  phase: ConnectionLifecyclePhase;
  hasEverConnected: boolean;
  countdownSeconds: number;
  countdownTotalSeconds: number;
  retryAttempt: number;
  syncProgressPct: number;
  syncStageLabel: string;
  syncStepsCompleted: number;
  syncStepsTotal: number;
  reconciledProjectId: string | null;
}

export interface ProjectInitProgressState {
  active: boolean;
  percent: number;
  stage: string;
  status: 'running' | 'completed' | 'error';
  totalLines?: number;
  error?: string;
  projectName?: string;
}

export interface UseBackendPollingParams {
  isDocVisibleRef: MutableRefObject<boolean>;
  activeProjectRef: MutableRefObject<ProjectData | null>;
  analyzingProjectIdRef?: MutableRefObject<string | null>;
  selectedFrameIdRef?: MutableRefObject<string | null>;
  deletedProjectIdsRef: MutableRefObject<Set<string>>;
  isPinDirtyRef: MutableRefObject<boolean>;
  wsReconnectNowRef: MutableRefObject<(() => void) | null>;
  isCaptureLoopRunning: boolean;
  projectInitProgress: ProjectInitProgressState | null;
  mergePreservingCodescanChecks: (
    prevIdx?: CodescanIndexEntry[] | null,
    nextIdx?: CodescanIndexEntry[] | null
  ) => CodescanIndexEntry[] | undefined;
  addTelemetryEvent: (category: TelemetryEvent['category'], message: string, data?: any, dag?: TelemetryEvent['dag']) => void;
  setProjects: Dispatch<SetStateAction<ProjectData[]>>;
  setActiveProject: Dispatch<SetStateAction<ProjectData | null>>;
  setBundleMapSummaries: Dispatch<SetStateAction<Record<string, BundleMapSummary>>>;
  setDocumentData: Dispatch<SetStateAction<{ total_lines: number; issue_count: number; min_line: number; max_line: number; lines: LineData[] }>>;
  setTokenStats: Dispatch<SetStateAction<TokenStats>>;
  setFrames: Dispatch<SetStateAction<FrameData[]>>;
  setSelectedFrameId: Dispatch<SetStateAction<string | null>>;
  setRecaptureQueue: Dispatch<SetStateAction<RecaptureItem[]>>;
  setApiKeyConfigured: Dispatch<SetStateAction<boolean>>;
  setAutoEnterPin: Dispatch<SetStateAction<boolean>>;
  setSavedDevicePin: Dispatch<SetStateAction<string>>;
  setDevicePinInput: Dispatch<SetStateAction<string>>;
  isPhonePinDirtyRef?: MutableRefObject<boolean>;
  setSavedPhoneUnlockPin?: Dispatch<SetStateAction<string>>;
  setPhoneUnlockPinInput?: Dispatch<SetStateAction<string>>;
  setPipelineMode: Dispatch<SetStateAction<'cloud' | 'local'>>;
  setTelemetry: Dispatch<SetStateAction<TelemetryData>>;
  setIsCaptureLoopRunning: Dispatch<SetStateAction<boolean>>;
  setStreamKey: Dispatch<SetStateAction<number>>;
  setDeviceInfo: Dispatch<SetStateAction<DeviceInfoData | null>>;
  setDisableDeviceFallback: Dispatch<SetStateAction<boolean>>;
  setDisabledDevices: Dispatch<SetStateAction<string[]>>;
  setPixel8Ip: Dispatch<SetStateAction<string>>;
  setPixel10Ip: Dispatch<SetStateAction<string>>;
  setDeviceModel: Dispatch<SetStateAction<'pixel_10' | 'pixel_8'>>;
  setAlignmentData: Dispatch<SetStateAction<AlignmentData>>;
  setDesktopModeEnabled: Dispatch<SetStateAction<boolean>>;
  setDesktopKeyboardProhibited: Dispatch<SetStateAction<boolean>>;
  setDesktopVerification: Dispatch<SetStateAction<DesktopVerificationInfo | null>>;
  setProjectInitProgress: Dispatch<SetStateAction<ProjectInitProgressState | null>>;
  setIsAutoCreatingProject: Dispatch<SetStateAction<boolean>>;
  fetchLazyLines?: (from?: number, to?: number, follow?: boolean) => Promise<void>;
  setMultipartState?: Dispatch<SetStateAction<MultipartBundleState>>;
  handleDagStatusChange?: (dagPayload: any) => void;
}

const RETRY_BACKOFF_SECONDS = [5, 6, 8, 10] as const;

const sleep = (ms: number) => new Promise<void>((resolve) => window.setTimeout(resolve, ms));

export function useBackendPolling(params: UseBackendPollingParams) {
  const [latencyMs, setLatencyMs] = useState(0);
  const [backendConnected, setBackendConnected] = useState(true);
  const [backendUnreachableReason, setBackendUnreachableReason] = useState<string>('');
  const [activeApiBase, setActiveApiBaseState] = useState<string>(CONFIGURED_API_BASE);
  const [connectionBannerKind, setConnectionBannerKind] = useState<'none' | 'vite_failover' | 'fastapi_down' | 'both_down'>('none');
  const [backendSupervisorStatus, setBackendSupervisorStatus] = useState<string | null>(null);

  const [connectionSync, setConnectionSync] = useState<ConnectionSyncState>({
    phase: 'establishing',
    hasEverConnected: false,
    countdownSeconds: 0,
    countdownTotalSeconds: 5,
    retryAttempt: 0,
    syncProgressPct: 0,
    syncStageLabel: 'Establishing connection to server...',
    syncStepsCompleted: 0,
    syncStepsTotal: 5,
    reconciledProjectId: null,
  });

  const isFetchingRef = useRef(false);
  const isFetchingDeviceRef = useRef(false);
  const isSyncPipelineRunningRef = useRef(false);
  const isMountedRef = useRef(true);
  const consecutivePollFailuresRef = useRef<number>(0);
  const lastProxyRecoveryProbeRef = useRef<number>(0);
  const pollTickCounterRef = useRef<number>(0);
  const lastPollElapsedMsRef = useRef<number>(0);
  const hasEverConnectedRef = useRef<boolean>(false);
  const retryAttemptRef = useRef<number>(0);
  const phaseRef = useRef<ConnectionLifecyclePhase>('establishing');
  const countdownTimerRef = useRef<number | null>(null);
  const startupGraceTimerRef = useRef<number | null>(null);
  const syncDismissTimerRef = useRef<number | null>(null);
  const priorProjectIdRef = useRef<string | null>(null);
  const priorSelectedFrameIdRef = useRef<string | null>(null);
  const paramsRef = useLatestRef(params);

  const updateSyncState = useCallback(
    (updater: Partial<ConnectionSyncState> | ((prev: ConnectionSyncState) => ConnectionSyncState)) => {
      if (!isMountedRef.current) return;
      setConnectionSync((prev) => {
        const next = typeof updater === 'function' ? updater(prev) : { ...prev, ...updater };
        phaseRef.current = next.phase;
        return next;
      });
    },
    []
  );

  const clearTimers = useCallback(() => {
    if (countdownTimerRef.current !== null) {
      window.clearInterval(countdownTimerRef.current);
      countdownTimerRef.current = null;
    }
    if (startupGraceTimerRef.current !== null) {
      window.clearTimeout(startupGraceTimerRef.current);
      startupGraceTimerRef.current = null;
    }
    if (syncDismissTimerRef.current !== null) {
      window.clearTimeout(syncDismissTimerRef.current);
      syncDismissTimerRef.current = null;
    }
  }, []);

  const snapshotPriorFrontendState = useCallback(() => {
    const p = paramsRef.current;
    if (p.activeProjectRef.current?.id) {
      priorProjectIdRef.current = p.activeProjectRef.current.id;
    }
    if (p.selectedFrameIdRef?.current) {
      priorSelectedFrameIdRef.current = p.selectedFrameIdRef.current;
    }
  }, [paramsRef]);

  const tryDirectBackendFailover = useCallback(
    async (hadHttpProxyError: boolean, hadTimeoutError: boolean, wakeWs: boolean) => {
      const usingSameOriginProxy = getActiveApiBase() === '' && CONFIGURED_API_BASE === '';
      if (usingSameOriginProxy && !hadHttpProxyError && !hadTimeoutError) {
        const viteStillAlive = await isViteDevServerAlive();
        if (!viteStillAlive) {
          const directBase = getDirectBackendBase();
          try {
            const directRes = await fetch(`${directBase}/api/health`, withTimeoutInit(2500));
            if (directRes.ok) {
              setActiveApiBase(directBase);
              setActiveApiBaseState(directBase);
              consecutivePollFailuresRef.current = 0;
              lastProxyRecoveryProbeRef.current = Date.now();
              hasEverConnectedRef.current = true;
              setBackendConnected(true);
              setConnectionBannerKind('vite_failover');
              const portLabel = typeof window !== 'undefined' && window.location.port ? window.location.port : '5173';
              const failoverNote = `Vite dev server (port ${portLabel}) unreachable — connected directly to ${directBase}`;
              setBackendUnreachableReason(failoverNote);
              paramsRef.current.addTelemetryEvent('SYSTEM', failoverNote);
              if (wakeWs) paramsRef.current.wsReconnectNowRef.current?.();
              return { failedOverToDirect: true, directProbeAlsoFailed: false };
            }
            return { failedOverToDirect: false, directProbeAlsoFailed: true };
          } catch {
            return { failedOverToDirect: false, directProbeAlsoFailed: true };
          }
        }
      } else if (getActiveApiBase() !== CONFIGURED_API_BASE) {
        setActiveApiBase(CONFIGURED_API_BASE);
        setActiveApiBaseState(CONFIGURED_API_BASE);
      }
      return { failedOverToDirect: false, directProbeAlsoFailed: false };
    },
    [paramsRef]
  );

  // Hydrate projects, bundle maps, document summary, frames, config, telemetry & device metadata
  const applyHydratedCoreResponses = useCallback(
    async (
      resByKey: Record<string, Response | null>,
      opts?: { reconcilePriorProject?: boolean }
    ): Promise<{ activeProjectId: string | null; reconciledPriorProject: boolean }> => {
      const p = paramsRef.current;
      let resolvedActiveProjectId: string | null = p.activeProjectRef.current?.id || null;
      let reconciledPriorProject = false;

      if (resByKey.bundleMaps?.ok) {
        try {
          const bmJson = await resByKey.bundleMaps.json();
          if (bmJson?.bundle_maps && typeof bmJson.bundle_maps === 'object') p.setBundleMapSummaries(bmJson.bundle_maps);
        } catch {}
      }

      if (resByKey.projects?.ok) {
        try {
          let pList = await resByKey.projects.json();
          if (Array.isArray(pList)) {
            let filtered = pList.filter((item: any) => item && !p.deletedProjectIdsRef.current.has(item.id));

            // Reconcile server-side active project with prior local frontend project selection if drifted on restart
            // NEVER mutate server active project while analyzing another project read-only or while a capture is running!
            const analyzingPid = p.analyzingProjectIdRef?.current || null;
            const priorPid = priorProjectIdRef.current;
            const currentServerActive = filtered.find((item: any) => item.is_active) || filtered[0] || null;
            if (
              opts?.reconcilePriorProject &&
              !analyzingPid &&
              !p.isCaptureLoopRunning &&
              priorPid &&
              !p.deletedProjectIdsRef.current.has(priorPid) &&
              currentServerActive?.id !== priorPid &&
              filtered.some((item: any) => item.id === priorPid)
            ) {
              try {
                const actRes = await api(`/api/projects/${encodeURIComponent(priorPid)}/activate`, {
                  ...withTimeoutInit(4000),
                  method: 'POST',
                });
                if (actRes.ok) {
                  reconciledPriorProject = true;
                  const refreshed = await api('/api/projects', withTimeoutInit(4000));
                  if (refreshed.ok) {
                    const refreshedList = await refreshed.json();
                    if (Array.isArray(refreshedList)) {
                      pList = refreshedList;
                      filtered = pList.filter((item: any) => item && !p.deletedProjectIdsRef.current.has(item.id));
                    }
                  }
                }
              } catch {}
            }

            p.setProjects((prevProjects) => {
              const prevById = new Map(prevProjects.map((pp) => [pp.id, pp]));
              return filtered.map((np: any) => {
                const prevP = prevById.get(np.id);
                if (!prevP?.codescan_index?.length) return np;
                const mergedIdx = p.mergePreservingCodescanChecks(prevP.codescan_index, np.codescan_index);
                return mergedIdx ? { ...np, codescan_index: mergedIdx } : np;
              });
            });

            // When analyzing a non-capturing project read-only, keep activeProject locked on the analyzed project!
            const act =
              (analyzingPid ? filtered.find((item: any) => item.id === analyzingPid) : null) ||
              (reconciledPriorProject && priorPid ? filtered.find((item: any) => item.id === priorPid) : null) ||
              filtered.find((item: any) => item.is_active) ||
              filtered[0] ||
              null;

            resolvedActiveProjectId = act?.id || null;
            if (resolvedActiveProjectId && !analyzingPid) priorProjectIdRef.current = resolvedActiveProjectId;

            p.setActiveProject((prevAct) => {
              if (!act) return null;
              if (prevAct && prevAct.id === act.id && prevAct.codescan_index?.length) {
                const mergedIdx = p.mergePreservingCodescanChecks(prevAct.codescan_index, act.codescan_index);
                return mergedIdx ? { ...act, codescan_index: mergedIdx } : act;
              }
              return act;
            });
            if (!act) {
              p.setFrames([]);
              p.setDocumentData({ total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [] });
            }
          }
        } catch {}
      }

      if (resByKey.document?.ok) {
        try {
          const d = await resByKey.document.json();
          if (d) {
            p.setDocumentData((prev) => ({
              ...prev,
              total_lines: d.total_lines ?? prev.total_lines,
              issue_count: d.issue_count ?? prev.issue_count,
              min_line: d.min_line ?? prev.min_line,
              max_line: d.max_line ?? prev.max_line,
              lines: d.lines && d.lines.length > 0 ? d.lines : prev.lines,
            }));
            if (d.token_stats) p.setTokenStats(d.token_stats);
          }
        } catch {}
      }

      if (resByKey.frames?.ok) {
        try {
          const fList: FrameData[] = await resByKey.frames.json();
          if (Array.isArray(fList)) {
            p.setFrames((prev) => {
              if (
                prev.length === fList.length &&
                prev.length > 0 &&
                prev.every((pf, idx) => {
                  const nf = fList[idx];
                  return (
                    pf.frame_id === nf.frame_id &&
                    pf.status === nf.status &&
                    pf.top_line === nf.top_line &&
                    pf.bottom_line === nf.bottom_line &&
                    pf.extracted_line_count === nf.extracted_line_count &&
                    pf.custom_offset_y === nf.custom_offset_y
                  );
                })
              ) {
                return prev;
              }
              return fList;
            });
            p.setSelectedFrameId((curr) => {
              if (curr && fList.some((f) => f.frame_id === curr)) return curr;
              const preferredPrior = priorSelectedFrameIdRef.current;
              if (preferredPrior && fList.some((f) => f.frame_id === preferredPrior)) return preferredPrior;
              if (curr && curr.startsWith('frame_') && fList.length === 0) return curr;
              const targetPid = resolvedActiveProjectId || p.activeProjectRef.current?.id;
              const chainFid = loadProjectSelectionChain(targetPid).selectedFrameId;
              if (chainFid && fList.some((f) => f.frame_id === chainFid)) return chainFid;
              const savedFid = loadOcrInspectorState(targetPid).selectedFrameId;
              if (savedFid && fList.some((f) => f.frame_id === savedFid)) return savedFid;
              return fList[fList.length - 1]?.frame_id ?? null;
            });
          }
        } catch {}
      }

      if (resByKey.queue?.ok) {
        try {
          const q = await resByKey.queue.json();
          if (Array.isArray(q)) p.setRecaptureQueue(q);
        } catch {}
      }

      if (resByKey.config?.ok) {
        try {
          const c = await resByKey.config.json();
          p.setApiKeyConfigured(Boolean(c.api_key_configured ?? c.gemini_api_key_configured));
          if (typeof c.auto_enter_pin === 'boolean') p.setAutoEnterPin(c.auto_enter_pin);
          const srvPin = String(c.teams_pin || c.device_pin || '').trim();
          if (srvPin) {
            p.setSavedDevicePin(srvPin);
            if (!p.isPinDirtyRef.current && document.activeElement?.id !== 'device-pin-input') {
              p.setDevicePinInput(srvPin);
            }
          }
          const srvPhonePin = String(c.phone_unlock_pin || '').trim();
          if (srvPhonePin && p.setSavedPhoneUnlockPin && p.setPhoneUnlockPinInput) {
            p.setSavedPhoneUnlockPin(srvPhonePin);
            if (!p.isPhonePinDirtyRef?.current && document.activeElement?.id !== 'phone-unlock-pin-input') {
              p.setPhoneUnlockPinInput(srvPhonePin);
            }
          }
        } catch {}
      }

      if (resByKey.mode?.ok) {
        try {
          const m = await resByKey.mode.json();
          p.setPipelineMode(m.pipeline_mode);
        } catch {}
      }

      if (resByKey.telemetry?.ok) {
        try {
          const telJson = await resByKey.telemetry.json();
          const telPayload = telJson?.telemetry ? telJson.telemetry : telJson;
          if (telPayload) {
            p.setTelemetry((prevTel) => {
              const prevPid = (prevTel as any)?.codescan_index_project_id;
              const nextPid = (telPayload as any)?.codescan_index_project_id;
              if (
                Array.isArray((prevTel as any)?.codescan_index) &&
                (prevTel as any).codescan_index.length > 0 &&
                (!prevPid || !nextPid || prevPid === nextPid)
              ) {
                const mergedIdx = p.mergePreservingCodescanChecks((prevTel as any).codescan_index, (telPayload as any).codescan_index);
                return mergedIdx ? { ...telPayload, codescan_index: mergedIdx } : telPayload;
              }
              return telPayload;
            });
          }
          if (typeof telJson?.capture_loop_running === 'boolean') {
            p.setIsCaptureLoopRunning(telJson.capture_loop_running);
          } else if (typeof telJson?.loop_diagnosis?.loop_running === 'boolean') {
            p.setIsCaptureLoopRunning(telJson.loop_diagnosis.loop_running);
          }
        } catch {}
      }

      return { activeProjectId: resolvedActiveProjectId, reconciledPriorProject };
    },
    [paramsRef]
  );

  const pollDeviceMetaNow = useCallback(async () => {
    if (isFetchingDeviceRef.current) return;
    isFetchingDeviceRef.current = true;
    const timedApi = (url: string) => api(url, withTimeoutInit(8000));
    try {
      const [devOutcome, alignOutcome, deskOutcome] = await Promise.allSettled([
        timedApi('/api/device/info'),
        timedApi('/api/device/alignment'),
        timedApi('/api/device/desktop-mode'),
      ]);
      const cur = paramsRef.current;
      const devRes = devOutcome.status === 'fulfilled' ? devOutcome.value : null;
      const alignRes = alignOutcome.status === 'fulfilled' ? alignOutcome.value : null;
      const deskRes = deskOutcome.status === 'fulfilled' ? deskOutcome.value : null;
      if (devRes?.ok) {
        try {
          const devData = await devRes.json();
          cur.setDeviceInfo(devData);
          if (typeof devData?.disable_device_fallback === 'boolean') cur.setDisableDeviceFallback(devData.disable_device_fallback);
          if (Array.isArray(devData?.disabled_devices)) cur.setDisabledDevices(devData.disabled_devices);
          if (devData?.pixel_8_address && !String(devData.pixel_8_address).endsWith(':5555')) {
            cur.setPixel8Ip(devData.pixel_8_address);
            try { localStorage.setItem('mc_pixel_8_address', devData.pixel_8_address); } catch {}
          }
          if (devData?.pixel_10_address && !String(devData.pixel_10_address).endsWith(':5555')) {
            cur.setPixel10Ip(devData.pixel_10_address);
            try { localStorage.setItem('mc_pixel_10_address', devData.pixel_10_address); } catch {}
          }
          if (devData?.active_model) {
            const targetMod = String(devData.active_model).toLowerCase().includes('pixel_8') ? 'pixel_8' : 'pixel_10';
            const disList: string[] = Array.isArray(devData?.disabled_devices) ? devData.disabled_devices : [];
            if (!disList.includes(targetMod)) cur.setDeviceModel(targetMod);
          }
        } catch {}
      }
      if (alignRes?.ok) {
        try { cur.setAlignmentData(await alignRes.json()); } catch {}
      }
      if (deskRes?.ok) {
        try {
          const d = await deskRes.json();
          if (typeof d.desktop_mode_enabled === 'boolean') cur.setDesktopModeEnabled(d.desktop_mode_enabled);
          if (typeof d.desktop_keyboard_prohibited === 'boolean') cur.setDesktopKeyboardProhibited(d.desktop_keyboard_prohibited);
          cur.setDesktopVerification(d);
        } catch {}
      }
    } catch {
      // Ignore transient device metadata failures
    } finally {
      isFetchingDeviceRef.current = false;
    }
  }, [paramsRef]);

  const runSyncInitializationRef = useRef<(opts?: { isInitialStartup?: boolean; fromCountdown?: boolean }) => Promise<void>>(async () => {});

  const enterRetryCountdown = useCallback(
    (reasonDetail: string, directProbeAlsoFailed = false, supervisorStatus: string | null = null) => {
      if (!isMountedRef.current) return;
      clearTimers();
      snapshotPriorFrontendState();

      retryAttemptRef.current += 1;
      const attempt = retryAttemptRef.current;
      const backoffIdx = Math.min(attempt - 1, RETRY_BACKOFF_SECONDS.length - 1);
      const totalSeconds = RETRY_BACKOFF_SECONDS[backoffIdx];

      setBackendSupervisorStatus(supervisorStatus);
      setBackendConnected(false);
      setConnectionBannerKind(directProbeAlsoFailed ? 'both_down' : 'fastapi_down');
      setBackendUnreachableReason(reasonDetail);

      updateSyncState({
        phase: 'retry_countdown',
        hasEverConnected: hasEverConnectedRef.current,
        countdownSeconds: totalSeconds,
        countdownTotalSeconds: totalSeconds,
        retryAttempt: attempt,
        syncProgressPct: 0,
        syncStageLabel: `Attempting retry connection in ${totalSeconds} seconds`,
        syncStepsCompleted: 0,
        syncStepsTotal: 5,
      });

      let remaining = totalSeconds;
      countdownTimerRef.current = window.setInterval(() => {
        if (!isMountedRef.current) return;
        remaining -= 1;
        if (remaining <= 0) {
          if (countdownTimerRef.current !== null) {
            window.clearInterval(countdownTimerRef.current);
            countdownTimerRef.current = null;
          }
          updateSyncState({
            phase: 'initializing_sync',
            countdownSeconds: 0,
            syncProgressPct: 12,
            syncStageLabel: 'Initializing connection & synchronizing server state...',
            syncStepsCompleted: 0,
            syncStepsTotal: 5,
          });
          void runSyncInitializationRef.current({ isInitialStartup: !hasEverConnectedRef.current, fromCountdown: true });
        } else {
          updateSyncState({
            phase: 'retry_countdown',
            countdownSeconds: remaining,
            syncStageLabel: `Attempting retry connection in ${remaining} ${remaining === 1 ? 'second' : 'seconds'}`,
          });
        }
      }, 1000);
    },
    [clearTimers, snapshotPriorFrontendState, updateSyncState]
  );

  // Full multi-stage handshake + state reconciliation pipeline with live determinate progress bar
  const runSyncInitializationPipeline = useCallback(
    async (opts?: { isInitialStartup?: boolean; fromCountdown?: boolean }) => {
      if (isSyncPipelineRunningRef.current || !isMountedRef.current) return;
      isSyncPipelineRunningRef.current = true;
      clearTimers();

      const isInitialStartup = Boolean(opts?.isInitialStartup);
      const fromCountdown = Boolean(opts?.fromCountdown);
      const p = paramsRef.current;
      const t0 = performance.now();

      try {
        // Stage 1: Health handshake (stay in calm 'establishing' on cold startup; show progress bar when post-countdown)
        if (fromCountdown) {
          updateSyncState({
            phase: 'initializing_sync',
            countdownSeconds: 0,
            syncProgressPct: 15,
            syncStageLabel: 'Connecting to server & verifying health...',
            syncStepsCompleted: 0,
            syncStepsTotal: 5,
          });
        } else if (isInitialStartup) {
          updateSyncState({
            phase: 'establishing',
            hasEverConnected: false,
            syncProgressPct: 12,
            syncStageLabel: 'Establishing connection to server...',
            syncStepsCompleted: 0,
            syncStepsTotal: 5,
          });
        }

        let probeRes: Response | null = null;
        let probeFailureDetail = '';
        let probeSupervisorStatus: string | null = null;
        try {
          probeRes = await api('/api/health', withTimeoutInit(2500));
          if (!probeRes.ok) {
            probeFailureDetail = `/api/health -> HTTP ${probeRes.status}`;
            try {
              const errJson = await probeRes.clone().json();
              if (typeof errJson?.supervisor_status === 'string') probeSupervisorStatus = errJson.supervisor_status;
            } catch {}
          }
        } catch (err: any) {
          probeFailureDetail = `/api/health -> ${err?.name || 'NetworkError'}: ${err?.message || 'fetch failed'}`;
        }

        const probeElapsed = Math.round(performance.now() - t0);
        setLatencyMs(probeElapsed);

        if (!probeRes || !probeRes.ok) {
          const hadHttpProxyError = /-> HTTP 50[234]/.test(probeFailureDetail);
          const hadTimeoutError = probeFailureDetail.includes('AbortError') || probeFailureDetail.includes('TimeoutError');
          const { failedOverToDirect, directProbeAlsoFailed } = await tryDirectBackendFailover(hadHttpProxyError, hadTimeoutError, true);

          if (!failedOverToDirect) {
            consecutivePollFailuresRef.current += 1;
            const statusSuffix = probeSupervisorStatus ? `, supervisor=${probeSupervisorStatus}` : '';
            const fullDetail = `${probeFailureDetail} (${probeElapsed}ms, attempt #${consecutivePollFailuresRef.current}${statusSuffix})`;

            // On cold startup first attempt, remain calmly in 'establishing' briefly before starting countdown
            if (isInitialStartup && !fromCountdown && consecutivePollFailuresRef.current === 1) {
              setBackendSupervisorStatus(probeSupervisorStatus);
              setBackendUnreachableReason(fullDetail);
              updateSyncState({
                phase: 'establishing',
                hasEverConnected: false,
                syncProgressPct: 18,
                syncStageLabel: 'Establishing connection to server...',
              });
              isSyncPipelineRunningRef.current = false;
              startupGraceTimerRef.current = window.setTimeout(() => {
                void runSyncInitializationRef.current({ isInitialStartup: true, fromCountdown: false });
              }, 1500);
              return;
            }

            if (fromCountdown) {
              // Let the user briefly see the post-countdown initialization attempt execute before cycling countdown
              updateSyncState({
                phase: 'initializing_sync',
                syncProgressPct: 22,
                syncStageLabel: 'Waiting for server response — preparing next retry...',
              });
              await sleep(450);
            }

            isSyncPipelineRunningRef.current = false;
            enterRetryCountdown(fullDetail, directProbeAlsoFailed, probeSupervisorStatus);
            return;
          }
        }

        // Server is reachable! Proceed through deterministic data initialization & local/server state sync
        const wasPreviouslyOffline = !hasEverConnectedRef.current || consecutivePollFailuresRef.current >= 1 || fromCountdown;
        consecutivePollFailuresRef.current = 0;
        retryAttemptRef.current = 0;
        hasEverConnectedRef.current = true;
        setBackendSupervisorStatus(null);
        setBackendConnected(true);
        if (getActiveApiBase() === CONFIGURED_API_BASE) {
          setConnectionBannerKind('none');
          setBackendUnreachableReason('');
        }

        // Stage 2 (35%): Hydrate projects, bundle maps & reconcile prior local active project on server
        updateSyncState({
          phase: 'initializing_sync',
          hasEverConnected: true,
          countdownSeconds: 0,
          retryAttempt: 0,
          syncProgressPct: 35,
          syncStageLabel: 'Restoring projects, _map.md bundles & reconciling prior workspace selection...',
          syncStepsCompleted: 1,
          syncStepsTotal: 5,
        });

        const timedApi = (url: string) => api(url, withTimeoutInit(8000));
        const [projSettled, mapsSettled] = await Promise.allSettled([
          timedApi('/api/projects'),
          timedApi('/api/projects/bundle-maps'),
        ]);

        const { activeProjectId, reconciledPriorProject } = await applyHydratedCoreResponses(
          {
            projects: projSettled.status === 'fulfilled' ? projSettled.value : null,
            bundleMaps: mapsSettled.status === 'fulfilled' ? mapsSettled.value : null,
          },
          { reconcilePriorProject: fromCountdown || wasPreviouslyOffline }
        );

        // Stage 3 (62%): Hydrate frames, OCR document summary, lazy lines, queue, config & pipeline mode
        updateSyncState({
          phase: 'initializing_sync',
          syncProgressPct: 62,
          syncStageLabel: 'Initializing frames, OCR lines & pipeline settings...',
          syncStepsCompleted: 2,
          syncStepsTotal: 5,
          reconciledProjectId: activeProjectId,
        });

        const analyzingPidStage3 = p.analyzingProjectIdRef?.current || null;
        const pidParamStage3 = analyzingPidStage3 ? `&project_id=${encodeURIComponent(analyzingPidStage3)}` : '';
        const framesPidStage3 = analyzingPidStage3 ? `?project_id=${encodeURIComponent(analyzingPidStage3)}` : '';
        const stage3Specs: Array<{ key: string; url: string }> = [
          { key: 'document', url: `/api/document?summary_only=true${pidParamStage3}` },
          { key: 'frames', url: `/api/frames${framesPidStage3}` },
          { key: 'queue', url: '/api/recapture-queue' },
          { key: 'config', url: '/api/config' },
          { key: 'mode', url: '/api/pipeline/mode' },
        ];
        const stage3Settled = await Promise.allSettled(stage3Specs.map((s) => timedApi(s.url)));
        const stage3Map: Record<string, Response | null> = {};
        for (let i = 0; i < stage3Specs.length; i++) {
          const outcome = stage3Settled[i];
          stage3Map[stage3Specs[i].key] = outcome.status === 'fulfilled' ? outcome.value : null;
        }
        await applyHydratedCoreResponses(stage3Map, { reconcilePriorProject: false });
        if (p.fetchLazyLines) {
          try { await p.fetchLazyLines(undefined, undefined, true); } catch {}
        }

        // Stage 4 (84%): Sync telemetry, live DAG status, multipart state, device status & WebSocket stream
        updateSyncState({
          phase: 'initializing_sync',
          syncProgressPct: 84,
          syncStageLabel: 'Syncing live DAG, multipart bundle, device & WebSocket stream...',
          syncStepsCompleted: 3,
          syncStepsTotal: 5,
          reconciledProjectId: activeProjectId,
        });

        const [telSettled, dagSettled, mpSettled] = await Promise.allSettled([
          timedApi('/api/telemetry'),
          timedApi('/api/dag/status'),
          timedApi('/api/dag/multipart/status'),
          pollDeviceMetaNow(),
        ]);

        await applyHydratedCoreResponses(
          { telemetry: telSettled.status === 'fulfilled' ? telSettled.value : null },
          { reconcilePriorProject: false }
        );

        if (dagSettled.status === 'fulfilled' && dagSettled.value.ok) {
          try {
            const dagData = await dagSettled.value.json();
            if (typeof dagData?.capture_loop_running === 'boolean') p.setIsCaptureLoopRunning(dagData.capture_loop_running);
            p.handleDagStatusChange?.(dagData);
          } catch {}
        }
        if (mpSettled.status === 'fulfilled' && mpSettled.value.ok) {
          try {
            const mpData = await mpSettled.value.json();
            if (mpData?.multipart_state) p.setMultipartState?.(mpData.multipart_state);
          } catch {}
        }

        p.wsReconnectNowRef.current?.();
        p.setStreamKey(Date.now());

        // Stage 5 (100%): Notify all mounted simultaneous workspace panes to sync with fresh server state
        updateSyncState({
          phase: 'initializing_sync',
          syncProgressPct: 100,
          syncStageLabel: reconciledPriorProject
            ? 'Server & prior local workspace state synchronized'
            : 'Server state initialized & synced with workspace',
          syncStepsCompleted: 5,
          syncStepsTotal: 5,
          reconciledProjectId: activeProjectId,
        });

        try {
          window.dispatchEvent(
            new CustomEvent(SERVER_RESYNCED_EVENT, {
              detail: {
                projectId: activeProjectId,
                reconciledPriorProject,
                fromCountdown,
                isInitialStartup,
              },
            })
          );
        } catch {}

        if (fromCountdown) {
          p.addTelemetryEvent(
            'SYSTEM',
            reconciledPriorProject
              ? `Server reconnected — synchronized & restored prior workspace project (${activeProjectId})`
              : 'Server reconnected — initialized and synchronized server state with local workspace'
          );
        }

        // Brief visible completion pause so user clearly sees 100% sync confirmation before bar clears
        const dismissDelayMs = fromCountdown ? 750 : 450;
        syncDismissTimerRef.current = window.setTimeout(() => {
          if (!isMountedRef.current) return;
          updateSyncState({
            phase: 'connected',
            syncProgressPct: 100,
            syncStageLabel: 'Connected',
          });
        }, dismissDelayMs);
      } catch (err: any) {
        const reason = `${err?.name || 'Error'}: ${err?.message || String(err)}`;
        isSyncPipelineRunningRef.current = false;
        enterRetryCountdown(reason, false, null);
        return;
      } finally {
        isSyncPipelineRunningRef.current = false;
      }
    },
    [
      applyHydratedCoreResponses,
      clearTimers,
      enterRetryCountdown,
      paramsRef,
      pollDeviceMetaNow,
      tryDirectBackendFailover,
      updateSyncState,
    ]
  );

  useEffect(() => {
    runSyncInitializationRef.current = runSyncInitializationPipeline;
  }, [runSyncInitializationPipeline]);

  const triggerRetryNow = useCallback(() => {
    void runSyncInitializationPipeline({ isInitialStartup: !hasEverConnectedRef.current, fromCountdown: true });
  }, [runSyncInitializationPipeline]);

  // Steady-state background polling (only runs while phase === 'connected')
  const fetchData = useCallback(async () => {
    const p = paramsRef.current;
    if (!p.isDocVisibleRef.current || isFetchingRef.current || isSyncPipelineRunningRef.current) return;
    if (phaseRef.current === 'retry_countdown' || phaseRef.current === 'establishing' || phaseRef.current === 'initializing_sync') {
      return;
    }

    isFetchingRef.current = true;
    const t0 = performance.now();
    const tick = pollTickCounterRef.current++;
    const prevWasSlow = lastPollElapsedMsRef.current >= 2500;
    const fetchHeavyMeta = !prevWasSlow && (tick === 0 || tick % 4 === 0 || p.isCaptureLoopRunning);
    const timedApi = (url: string) => api(url, withTimeoutInit(10000));

    try {
      const analyzingPidPoll = p.analyzingProjectIdRef?.current || null;
      const docPidQuery = analyzingPidPoll ? `&project_id=${encodeURIComponent(analyzingPidPoll)}` : '';
      const framesPidQuery = analyzingPidPoll ? `?project_id=${encodeURIComponent(analyzingPidPoll)}` : '';
      const coreSpecs: Array<{ key: string; url: string }> = [
        { key: 'projects', url: '/api/projects' },
        { key: 'document', url: `/api/document?summary_only=true${docPidQuery}` },
        { key: 'telemetry', url: '/api/telemetry' },
      ];
      if (fetchHeavyMeta) {
        coreSpecs.push(
          { key: 'frames', url: `/api/frames${framesPidQuery}` },
          { key: 'queue', url: '/api/recapture-queue' },
          { key: 'config', url: '/api/config' },
          { key: 'mode', url: '/api/pipeline/mode' },
          { key: 'bundleMaps', url: '/api/projects/bundle-maps' }
        );
      }

      const settled = await Promise.allSettled(coreSpecs.map((s) => timedApi(s.url)));
      const elapsedMs = Math.round(performance.now() - t0);
      lastPollElapsedMsRef.current = elapsedMs;
      setLatencyMs(elapsedMs);

      const resByKey: Record<string, Response | null> = {};
      const failureDetails: string[] = [];
      let detectedSupervisorStatus: string | null = null;
      let okCount = 0;

      for (let i = 0; i < coreSpecs.length; i++) {
        const spec = coreSpecs[i];
        const outcome = settled[i];
        if (outcome.status === 'fulfilled') {
          resByKey[spec.key] = outcome.value;
          if (outcome.value.ok) {
            okCount++;
          } else {
            failureDetails.push(`${spec.url} -> HTTP ${outcome.value.status}`);
            if (outcome.value.status === 503 && !detectedSupervisorStatus) {
              try {
                const errJson = await outcome.value.clone().json();
                if (typeof errJson?.supervisor_status === 'string') detectedSupervisorStatus = errJson.supervisor_status;
              } catch {}
            }
          }
        } else {
          resByKey[spec.key] = null;
          const errName = (outcome.reason as any)?.name || 'NetworkError';
          const errMsg = (outcome.reason as any)?.message || String(outcome.reason || 'fetch failed');
          failureDetails.push(`${spec.url} -> ${errName}: ${errMsg}`);
        }
      }

      if (okCount > 0) {
        consecutivePollFailuresRef.current = 0;
        setBackendSupervisorStatus(null);
        setBackendConnected(true);
        if (getActiveApiBase() !== CONFIGURED_API_BASE) {
          const now = Date.now();
          if (now - lastProxyRecoveryProbeRef.current >= 3000) {
            lastProxyRecoveryProbeRef.current = now;
            fetch(`${CONFIGURED_API_BASE}/api/health`, withTimeoutInit(2000))
              .then((r) => {
                if (r.ok) {
                  setActiveApiBase(CONFIGURED_API_BASE);
                  setActiveApiBaseState(CONFIGURED_API_BASE);
                  setConnectionBannerKind('none');
                  setBackendUnreachableReason('');
                  paramsRef.current.addTelemetryEvent('SYSTEM', 'Vite web server proxy recovered — restored primary connection');
                }
              })
              .catch(() => {});
          }
        } else {
          setConnectionBannerKind('none');
          setBackendUnreachableReason('');
        }

        await applyHydratedCoreResponses(resByKey, { reconcilePriorProject: false });
      } else {
        const hadHttpProxyError = failureDetails.some((d) => /-> HTTP 50[234]/.test(d));
        const hadTimeoutError = failureDetails.some((d) => d.includes('AbortError') || d.includes('TimeoutError'));
        const { failedOverToDirect, directProbeAlsoFailed } = await tryDirectBackendFailover(hadHttpProxyError, hadTimeoutError, false);

        if (!failedOverToDirect) {
          consecutivePollFailuresRef.current += 1;
          setBackendSupervisorStatus(detectedSupervisorStatus);
          const diagSummary = `${failureDetails.slice(0, 2).join(' | ')} (${elapsedMs}ms, attempt #${consecutivePollFailuresRef.current})`;
          console.warn('[Rehydrate API Poll Failure]', diagSummary);
          if (consecutivePollFailuresRef.current >= 2) {
            if (consecutivePollFailuresRef.current === 2) {
              p.addTelemetryEvent(
                'SYSTEM',
                directProbeAlsoFailed
                  ? `Connection interrupted (Vite proxy & FastAPI) — starting retry countdown`
                  : `Server connection interrupted — starting retry countdown`
              );
            }
            enterRetryCountdown(diagSummary, directProbeAlsoFailed, detectedSupervisorStatus);
            return;
          }
        }
      }
    } catch (pollErr: any) {
      consecutivePollFailuresRef.current += 1;
      const reason = `${pollErr?.name || 'Error'}: ${pollErr?.message || String(pollErr)}`;
      console.warn('[Rehydrate API Poll Exception]', reason);
      if (consecutivePollFailuresRef.current >= 2) {
        enterRetryCountdown(reason, false, null);
        return;
      }
    } finally {
      isFetchingRef.current = false;
    }

    const shouldPollDeviceMeta = (tick === 0 || tick % 2 === 0) && consecutivePollFailuresRef.current === 0 && phaseRef.current === 'connected';
    if (shouldPollDeviceMeta) {
      void pollDeviceMetaNow();
    }
  }, [applyHydratedCoreResponses, enterRetryCountdown, paramsRef, pollDeviceMetaNow, tryDirectBackendFailover]);

  // Initial mount: start calm 'establishing' connection & state-sync pipeline, then steady-state polling
  useEffect(() => {
    isMountedRef.current = true;
    void runSyncInitializationPipeline({ isInitialStartup: true, fromCountdown: false });

    let idleSkipCount = 0;
    const interval = window.setInterval(() => {
      if (phaseRef.current !== 'connected') return;
      const cur = paramsRef.current;
      const isActiveWork = Boolean(
        cur.isCaptureLoopRunning ||
          (cur.projectInitProgress?.active && cur.projectInitProgress.status === 'running')
      );
      const isFailoverMode = getActiveApiBase() !== CONFIGURED_API_BASE;
      if (!isActiveWork && !isFailoverMode && consecutivePollFailuresRef.current === 0) {
        idleSkipCount = (idleSkipCount + 1) % 2;
        if (idleSkipCount !== 0) return;
      } else {
        idleSkipCount = 0;
      }
      void fetchData();
    }, POLL_INTERVAL_MS);

    return () => {
      isMountedRef.current = false;
      window.clearInterval(interval);
      clearTimers();
    };
  }, [clearTimers, fetchData, paramsRef, runSyncInitializationPipeline]);

  // Telemetry-directed polling while project initialization is running (with strict in-flight guard)
  const initActive = Boolean(params.projectInitProgress?.active && params.projectInitProgress.status === 'running');
  const isPollingInitDagRef = useRef<boolean>(false);
  useEffect(() => {
    if (!initActive) return;
    const t = window.setInterval(async () => {
      if (document.hidden || isPollingInitDagRef.current || phaseRef.current !== 'connected') return;
      isPollingInitDagRef.current = true;
      try {
        const d = await apiJson<any>('/api/dag/status');
        const initStatus = d?.dag?.groups?.initialize?.status;
        const anyRunning = Boolean(
          d?.auto_pipeline_running ||
            d?.p0_running ||
            d?.capture_loop_running ||
            initStatus === 'active' ||
            initStatus === 'running'
        );
        const p = d?.dag?.groups?.initialize?.progress;
        if (!anyRunning && (!p || p.status === 'idle' || p.status === 'cancelled' || p.status === 'aborted')) {
          paramsRef.current.setProjectInitProgress(null);
          paramsRef.current.setIsAutoCreatingProject(false);
          return;
        }
        if (p) {
          paramsRef.current.setProjectInitProgress((curr) => {
            if (!curr || curr.status === 'completed') return curr;
            return {
              ...curr,
              percent: Math.max(curr.percent, p.percent || curr.percent),
              stage: p.stage || curr.stage,
              status: p.status || curr.status,
              totalLines: p.total_lines ?? curr.totalLines,
              error: p.error,
            };
          });
          if (p.status === 'completed' || p.percent === 100) void fetchData();
        }
      } catch {} finally {
        isPollingInitDagRef.current = false;
      }
    }, 1800);
    return () => window.clearInterval(t);
  }, [initActive, fetchData, paramsRef]);

  return {
    latencyMs,
    backendConnected,
    setBackendConnected,
    backendUnreachableReason,
    activeApiBase,
    connectionBannerKind,
    backendSupervisorStatus,
    connectionSync,
    triggerRetryNow,
    fetchData,
  };
}
