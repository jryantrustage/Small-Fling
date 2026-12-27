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
import { loadOcrInspectorState } from '../utils/workspaceStateStore';
import { useLatestRef } from './useLatestRef';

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
}

export function useBackendPolling(params: UseBackendPollingParams) {
  const [latencyMs, setLatencyMs] = useState(0);
  const [backendConnected, setBackendConnected] = useState(true);
  const [backendUnreachableReason, setBackendUnreachableReason] = useState<string>('');
  const [activeApiBase, setActiveApiBaseState] = useState<string>(CONFIGURED_API_BASE);
  const [connectionBannerKind, setConnectionBannerKind] = useState<'none' | 'vite_failover' | 'fastapi_down' | 'both_down'>('none');
  const [backendSupervisorStatus, setBackendSupervisorStatus] = useState<string | null>(null);

  const isFetchingRef = useRef(false);
  const isFetchingDeviceRef = useRef(false);
  const consecutivePollFailuresRef = useRef<number>(0);
  const lastProxyRecoveryProbeRef = useRef<number>(0);
  const pollTickCounterRef = useRef<number>(0);
  const paramsRef = useLatestRef(params);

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

  const fetchData = useCallback(async () => {
    const p = paramsRef.current;
    if (!p.isDocVisibleRef.current || isFetchingRef.current) return;
    isFetchingRef.current = true;
    const t0 = performance.now();
    const tick = pollTickCounterRef.current++;
    const fetchHeavyMeta = tick === 0 || tick % 4 === 0 || p.isCaptureLoopRunning;
    const timedApi = (url: string) => api(url, withTimeoutInit(8000));

    try {
      const wasOffline = consecutivePollFailuresRef.current >= 2;
      if (wasOffline) {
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

        if (!probeRes || !probeRes.ok) {
          const elapsedMs = Math.round(performance.now() - t0);
          setLatencyMs(elapsedMs);
          setBackendSupervisorStatus(probeSupervisorStatus);
          const hadHttpProxyError = /-> HTTP 50[234]/.test(probeFailureDetail);
          const hadTimeoutError = probeFailureDetail.includes('AbortError') || probeFailureDetail.includes('TimeoutError');
          const { failedOverToDirect, directProbeAlsoFailed } = await tryDirectBackendFailover(hadHttpProxyError, hadTimeoutError, true);

          if (!failedOverToDirect) {
            consecutivePollFailuresRef.current += 1;
            const statusSuffix = probeSupervisorStatus ? `, supervisor=${probeSupervisorStatus}` : '';
            setBackendConnected(false);
            setConnectionBannerKind(directProbeAlsoFailed ? 'both_down' : 'fastapi_down');
            setBackendUnreachableReason(`${probeFailureDetail} (${elapsedMs}ms, attempt #${consecutivePollFailuresRef.current}${statusSuffix})`);
            return;
          }
        } else {
          consecutivePollFailuresRef.current = 0;
          setBackendSupervisorStatus(null);
          setBackendConnected(true);
          setConnectionBannerKind('none');
          setBackendUnreachableReason('');
          p.addTelemetryEvent('SYSTEM', 'FastAPI backend recovered — restored live connection');
          p.wsReconnectNowRef.current?.();
        }
      }

      const coreSpecs: Array<{ key: string; url: string }> = [
        { key: 'projects', url: '/api/projects' },
        { key: 'document', url: '/api/document?summary_only=true' },
        { key: 'telemetry', url: '/api/telemetry' },
      ];
      if (fetchHeavyMeta || wasOffline) {
        coreSpecs.push(
          { key: 'frames', url: '/api/frames' },
          { key: 'queue', url: '/api/recapture-queue' },
          { key: 'config', url: '/api/config' },
          { key: 'mode', url: '/api/pipeline/mode' },
          { key: 'bundleMaps', url: '/api/projects/bundle-maps' }
        );
      }

      const settled = await Promise.allSettled(coreSpecs.map((s) => timedApi(s.url)));
      const elapsedMs = Math.round(performance.now() - t0);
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
        const recoveredFromFailure = consecutivePollFailuresRef.current >= 2;
        consecutivePollFailuresRef.current = 0;
        setBackendSupervisorStatus(null);
        setBackendConnected(true);
        if (recoveredFromFailure) {
          p.wsReconnectNowRef.current?.();
          p.setStreamKey(Date.now());
        }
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
            setBackendConnected(false);
            setConnectionBannerKind(directProbeAlsoFailed ? 'both_down' : 'fastapi_down');
            setBackendUnreachableReason(diagSummary);
            if (consecutivePollFailuresRef.current === 2) {
              p.addTelemetryEvent(
                'ERROR',
                directProbeAlsoFailed ? `Vite proxy and FastAPI unreachable: ${diagSummary}` : `FastAPI unreachable: ${diagSummary}`
              );
            }
          }
        }
      }

      if (resByKey.bundleMaps?.ok) {
        try {
          const bmJson = await resByKey.bundleMaps.json();
          if (bmJson?.bundle_maps && typeof bmJson.bundle_maps === 'object') p.setBundleMapSummaries(bmJson.bundle_maps);
        } catch {}
      }

      if (resByKey.projects?.ok) {
        try {
          const pList = await resByKey.projects.json();
          if (Array.isArray(pList)) {
            const filtered = pList.filter((item: any) => item && !p.deletedProjectIdsRef.current.has(item.id));
            p.setProjects((prevProjects) => {
              const prevById = new Map(prevProjects.map((pp) => [pp.id, pp]));
              return filtered.map((np: any) => {
                const prevP = prevById.get(np.id);
                if (!prevP?.codescan_index?.length) return np;
                const mergedIdx = p.mergePreservingCodescanChecks(prevP.codescan_index, np.codescan_index);
                return mergedIdx ? { ...np, codescan_index: mergedIdx } : np;
              });
            });
            const act = filtered.find((item: any) => item.is_active) || filtered[0] || null;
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
              if (curr && (fList.some((f) => f.frame_id === curr) || curr.startsWith('frame_'))) return curr;
              const savedFid = loadOcrInspectorState(p.activeProjectRef.current?.id).selectedFrameId;
              if (savedFid && (fList.some((f) => f.frame_id === savedFid) || savedFid.startsWith('frame_'))) return savedFid;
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
    } catch (pollErr: any) {
      consecutivePollFailuresRef.current += 1;
      const reason = `${pollErr?.name || 'Error'}: ${pollErr?.message || String(pollErr)}`;
      console.warn('[Rehydrate API Poll Exception]', reason);
      if (consecutivePollFailuresRef.current >= 2) {
        setBackendConnected(false);
        setBackendUnreachableReason(reason);
      }
    } finally {
      isFetchingRef.current = false;
    }

    const shouldPollDeviceMeta = (tick === 0 || tick % 2 === 0) && consecutivePollFailuresRef.current === 0;
    if (shouldPollDeviceMeta && !isFetchingDeviceRef.current) {
      isFetchingDeviceRef.current = true;
      Promise.allSettled([
        timedApi('/api/device/info'),
        timedApi('/api/device/alignment'),
        timedApi('/api/device/desktop-mode'),
      ])
        .then(async ([devOutcome, alignOutcome, deskOutcome]) => {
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
        })
        .catch(() => {})
        .finally(() => {
          isFetchingDeviceRef.current = false;
        });
    }
  }, [paramsRef, tryDirectBackendFailover]);

  useEffect(() => {
    fetchData();
    let idleSkipCount = 0;
    const interval = setInterval(() => {
      const cur = paramsRef.current;
      const isActiveWork = Boolean(
        cur.isCaptureLoopRunning ||
          (cur.projectInitProgress?.active && cur.projectInitProgress.status === 'running')
      );
      // Poll at full cadence (1.2s) during active capture/init, and calm 3x backoff (~3.6s)
      // when idle to eliminate overnight HTTP polling storms (~6 req/s -> <1.5 req/s).
      if (!isActiveWork && consecutivePollFailuresRef.current === 0) {
        idleSkipCount = (idleSkipCount + 1) % 3;
        if (idleSkipCount !== 0) return;
      } else {
        idleSkipCount = 0;
      }
      fetchData();
    }, POLL_INTERVAL_MS);
    return () => clearInterval(interval);
  }, [fetchData, paramsRef]);

  // Telemetry-directed polling while project initialization is running (with strict in-flight guard to prevent request storms)
  const initActive = Boolean(params.projectInitProgress?.active && params.projectInitProgress.status === 'running');
  const isPollingInitDagRef = useRef<boolean>(false);
  useEffect(() => {
    if (!initActive) return;
    const t = setInterval(async () => {
      if (document.hidden || isPollingInitDagRef.current) return;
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
          if (p.status === 'completed' || p.percent === 100) fetchData();
        }
      } catch {} finally {
        isPollingInitDagRef.current = false;
      }
    }, 1800);
    return () => clearInterval(t);
  }, [initActive, fetchData, paramsRef]);

  return {
    latencyMs,
    backendConnected,
    setBackendConnected,
    backendUnreachableReason,
    activeApiBase,
    connectionBannerKind,
    backendSupervisorStatus,
    fetchData,
  };
}
