import { useEffect } from 'react';
import type { Dispatch, MutableRefObject, SetStateAction } from 'react';
import type {
  AlignmentData,
  BundleMapSummary,
  CodescanIndexEntry,
  CodescanIndexSummary,
  DesktopVerificationInfo,
  DeviceInfoData,
  DirectoryStructureData,
  FrameBoundingBoxes,
  FrameData,
  LineData,
  MultipartBundleState,
  P0PartVerificationData,
  ProjectData,
  TokenStats,
} from '../types';
import type { OcrAndCorrectionScores } from '../types/dag';
import type { HeadlessTelemetryData } from '../components/HeadlessTelemetryModal';
import type { TelemetryData, TelemetryEvent } from '../TelemetryToaster';
import type { ProjectInitProgressState } from './useBackendPolling';
import { apiJson } from '../utils/apiClient';
import { bundleStemsMatchUI, normalizeBundleStemUI } from '../utils/bundleNaming';
import { appendSessionQueryParam, getCurrentSessionId, SESSION_CHANGED_EVENT, setCurrentSessionId } from '../utils/sessionClient';
import { useLatestRef } from './useLatestRef';

export interface ClearActiveWorkspaceOptions {
  clearMultipart?: boolean;
  clearTelemetry?: boolean;
  clearAlignment?: boolean;
}

export interface UseStudioWebSocketParams {
  activeApiBase: string;
  wsReconnectNowRef: MutableRefObject<(() => void) | null>;
  activeProjectRef: MutableRefObject<ProjectData | null>;
  analyzingProjectIdRef?: MutableRefObject<string | null>;
  deletedProjectIdsRef: MutableRefObject<Set<string>>;
  deviceInfoRef: MutableRefObject<DeviceInfoData | null>;
  deviceModelRef: MutableRefObject<'pixel_10' | 'pixel_8'>;
  multipartStateRef: MutableRefObject<MultipartBundleState>;
  isPinDirtyRef: MutableRefObject<boolean>;
  isCreatingProjectRef: MutableRefObject<boolean>;
  followCurrentProcess: boolean;
  addTelemetryEvent: (category: TelemetryEvent['category'], message: string, data?: any, dag?: TelemetryEvent['dag']) => void;
  fetchData: () => Promise<void>;
  fetchLazyLines: (from?: number, to?: number, follow?: boolean) => Promise<void>;
  fetchBundleMapSummaries: () => Promise<void>;
  syncAutoExpandFromDag: (dagObj: any) => void;
  handleDagStatusChange?: (status: any) => void;
  autoExpandPartChevrons: (target: { bundleId?: string | null; partNumber?: number | null; projectId?: string | null }) => void;
  resetTransientPipelineUiState: (dagSnapshot?: any) => void;
  clearActiveWorkspaceState: (opts?: ClearActiveWorkspaceOptions) => void;
  setWsConnected: Dispatch<SetStateAction<boolean>>;
  setBackendConnected: Dispatch<SetStateAction<boolean>>;
  setFrames: Dispatch<SetStateAction<FrameData[]>>;
  setSelectedFrameId: Dispatch<SetStateAction<string | null>>;
  setSelectedFrameIds: Dispatch<SetStateAction<Set<string>>>;
  setAlignmentData: Dispatch<SetStateAction<AlignmentData>>;
  setTelemetry: Dispatch<SetStateAction<TelemetryData>>;
  setDocumentData: Dispatch<SetStateAction<{ total_lines: number; issue_count: number; min_line: number; max_line: number; lines: LineData[] }>>;
  setTokenStats: Dispatch<SetStateAction<TokenStats>>;
  setProjects: Dispatch<SetStateAction<ProjectData[]>>;
  setActiveProject: Dispatch<SetStateAction<ProjectData | null>>;
  setMultipartState: Dispatch<SetStateAction<MultipartBundleState>>;
  setInspectorMode: Dispatch<SetStateAction<'live' | 'single' | 'ocr_inspect'>>;
  setOcrInspectImageId: Dispatch<SetStateAction<string>>;
  setSequentialRescanStatus: Dispatch<SetStateAction<{
    is_running: boolean;
    current_index: number;
    total_frames: number;
    current_frame_id?: string;
    current_top_line?: number;
    current_bottom_line?: number;
    total_verified_lines?: number;
    status_message?: string;
  }>>;
  setHeadlessTelemetry: Dispatch<SetStateAction<HeadlessTelemetryData | null>>;
  setIsHeadlessTelemetryOpen: Dispatch<SetStateAction<boolean>>;
  setHeadlessMode: Dispatch<SetStateAction<boolean>>;
  setDeviceInfo: Dispatch<SetStateAction<DeviceInfoData | null>>;
  setDisableDeviceFallback: Dispatch<SetStateAction<boolean>>;
  setDisabledDevices: Dispatch<SetStateAction<string[]>>;
  setDeviceModel: Dispatch<SetStateAction<'pixel_10' | 'pixel_8'>>;
  setStreamKey: Dispatch<SetStateAction<number>>;
  setDesktopKeyboardProhibited: Dispatch<SetStateAction<boolean>>;
  setDesktopModeEnabled: Dispatch<SetStateAction<boolean>>;
  setLiveMode: Dispatch<SetStateAction<'desktop' | 'phone'>>;
  setDesktopVerification: Dispatch<SetStateAction<DesktopVerificationInfo | null>>;
  setFrameBoundingBoxes: Dispatch<SetStateAction<Record<string, FrameBoundingBoxes>>>;
  setProjectInitProgress: Dispatch<SetStateAction<ProjectInitProgressState | null>>;
  setIsAutoCreatingProject: Dispatch<SetStateAction<boolean>>;
  setShowDag: Dispatch<SetStateAction<boolean>>;
  setSelectedDag: Dispatch<SetStateAction<'all' | 'markdown_file_change' | 'initialize' | 'capture_entire_markdown' | 'position_navigation' | 'verify_assemble' | 'post_capture_analyzer'>>;
  setEventsLog: Dispatch<SetStateAction<TelemetryEvent[]>>;
  autoExpandBundleOnce: (bundleId?: string | null) => void;
  setIsCaptureLoopRunning: Dispatch<SetStateAction<boolean>>;
  setDagP0PartsByNum: Dispatch<SetStateAction<Record<number, any>>>;
  setAutoEnterPin: Dispatch<SetStateAction<boolean>>;
  setSavedDevicePin: Dispatch<SetStateAction<string>>;
  setDevicePinInput: Dispatch<SetStateAction<string>>;
  setManualPinFeedback: Dispatch<SetStateAction<{ success: boolean; message: string; timestamp: number } | null>>;
  setLiveAnalyzerScores: Dispatch<SetStateAction<OcrAndCorrectionScores | null>>;
  onAnalyzerWorkspaceReady?: (payload: {
    projectId: string;
    vfsFilesCount: number;
    compilationSummary?: any;
    scores?: OcrAndCorrectionScores | null;
    attributeAuditSummary?: any;
  }) => void;
  setBundleMapSummaries?: Dispatch<SetStateAction<Record<string, BundleMapSummary>>>;
  onMapFrameCaptured?: (payload: {
    bundleId: string;
    bundleName: string;
    mapFileName: string;
    frame: FrameData;
    mapFramesCaptured: number;
    eofLines: number;
  }) => void;
  onLiveStreamActivity?: () => void;
}

export function useStudioWebSocket(params: UseStudioWebSocketParams) {
  const paramsRef = useLatestRef(params);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let timer: ReturnType<typeof setTimeout> | null = null;
    let isDisposed = false;
    let wsRetryAttempt = 0;
    let hasConnectedOnce = false;

    const connect = () => {
      if (isDisposed) return;
      if (timer) { clearTimeout(timer); timer = null; }
      if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) return;

      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      const base = params.activeApiBase.startsWith('http')
        ? params.activeApiBase.replace(/^http/, 'ws')
        : `${proto}//${window.location.host}`;
      ws = new WebSocket(appendSessionQueryParam(`${base}/ws`));

      ws.onopen = () => {
        if (isDisposed) { ws?.close(); return; }
        const isReconnect = hasConnectedOnce;
        hasConnectedOnce = true;
        wsRetryAttempt = 0;
        paramsRef.current.setWsConnected(true);
        paramsRef.current.setBackendConnected(true);
        paramsRef.current.addTelemetryEvent('WS', isReconnect ? 'Reconnected to telemetry stream (refreshing live video)' : 'Connected to telemetry stream');
        if (isReconnect) {
          paramsRef.current.setStreamKey(Date.now());
        }
      };

      ws.onclose = () => {
        if (isDisposed) return;
        paramsRef.current.setWsConnected(false);
        const delayMs = Math.min(12000, Math.round(2000 * Math.pow(1.5, Math.min(wsRetryAttempt, 5))));
        wsRetryAttempt += 1;
        timer = setTimeout(connect, delayMs);
      };

      ws.onerror = () => {
        if (isDisposed) return;
        ws?.close();
      };

      ws.onmessage = (e) => {
        if (isDisposed) return;
        const p = paramsRef.current;
        try {
          const msg = JSON.parse(e.data);
          const newF = msg.data?.frame_id ? msg.data : (msg.frame?.frame_id ? msg.frame : null);

          if (msg.type === 'new_frame' && newF) {
            p.onLiveStreamActivity?.();
            const analyzingPid = p.analyzingProjectIdRef?.current || null;
            const curActivePid = p.activeProjectRef.current?.id;
            const frameMatchesViewed = analyzingPid
              ? Boolean(newF.project_id && newF.project_id === analyzingPid)
              : (!newF.project_id || !curActivePid || newF.project_id === curActivePid);
            if (msg.alignment) {
              p.setAlignmentData(msg.alignment);
            } else if (newF.top_line > 0 || newF.bottom_line > 0) {
              p.setAlignmentData((prev) => ({
                ...prev,
                first_line_number: newF.top_line > 0 ? newF.top_line : prev.first_line_number,
                last_line_number: newF.bottom_line > 0 ? newF.bottom_line : prev.last_line_number,
              }));
            }
            if (msg.telemetry) {
              p.setTelemetry((prev) => ({ ...prev, ...msg.telemetry }));
            } else if (newF.top_line > 0 || newF.bottom_line > 0) {
              p.setTelemetry((prev) => ({
                ...prev,
                current_top_line: newF.top_line > 0 ? newF.top_line : prev.current_top_line,
                current_bottom_line: newF.bottom_line > 0 ? newF.bottom_line : prev.current_bottom_line,
              }));
            }
            p.addTelemetryEvent(
              'FRAME',
              `New frame: ${newF.frame_id.slice(0, 8)}`,
              { frame_id: newF.frame_id, top_line: newF.top_line, bottom_line: newF.bottom_line, page_index: newF.page_index },
              'capture_entire_markdown'
            );
            if (!frameMatchesViewed) return;
            p.setFrames((prev) => [...prev.filter((f) => f.frame_id !== newF.frame_id), newF]);
            p.setSelectedFrameId((curr) => curr || newF.frame_id);
            apiJson<any>('/api/document').then((d) => {
              if (!d || (p.analyzingProjectIdRef?.current && p.analyzingProjectIdRef.current !== newF.project_id)) return;
              p.setDocumentData(d);
              if (d.token_stats) p.setTokenStats(d.token_stats);
            });
          } else if (msg.type === 'frame_deleted') {
            const analyzingPid = p.analyzingProjectIdRef?.current || null;
            if (!analyzingPid || (msg.project_id && msg.project_id === analyzingPid)) {
              if (Array.isArray(msg.frames)) p.setFrames(msg.frames);
              else if (msg.frame_id) p.setFrames((prev) => prev.filter((f) => f.frame_id !== msg.frame_id));
            }
            if (msg.recovery?.frontier_bottom_line !== undefined) {
              p.setTelemetry((prev) => ({ ...prev, current_bottom_line: msg.recovery.frontier_bottom_line }));
            }
            p.addTelemetryEvent('FRAME', msg.recovery?.message || `Frame ${msg.frame_id?.slice(0, 8)} deleted`);
          } else if (msg.type === 'frames_purged') {
            const analyzingPid = p.analyzingProjectIdRef?.current || null;
            if (!analyzingPid || (msg.project_id && msg.project_id === analyzingPid)) {
              p.setFrames([]);
              p.setSelectedFrameId(null);
              p.setSelectedFrameIds(new Set());
            }
          } else if (msg.type === 'project_deleted') {
            if (msg.project_id) p.deletedProjectIdsRef.current.add(msg.project_id);
            if (msg.projects) {
              p.setProjects(msg.projects.filter((item: any) => item && !p.deletedProjectIdsRef.current.has(item.id)));
            } else {
              p.setProjects((prev) => prev.filter((item) => item.id !== msg.project_id));
            }
            if (msg.multipart_state) p.setMultipartState(msg.multipart_state);
            if (msg.telemetry) {
              p.setTelemetry((prev) => ({
                ...prev,
                ...msg.telemetry,
                codescan_hierarchy: msg.telemetry.codescan_hierarchy,
                active_codescan_file: msg.telemetry.active_codescan_file ?? null,
                part_header_metadata: msg.telemetry.part_header_metadata,
                ocr_steering_guide: msg.telemetry.ocr_steering_guide,
                process_accuracy: msg.telemetry.process_accuracy,
              }));
            }
            const stoppedOnDelete = Boolean(
              msg.stopped_processes?.stopped_any ||
                msg.stopped_processes?.stopped_global ||
                !msg.active_project ||
                p.activeProjectRef.current?.id === msg.project_id
            );
            if (stoppedOnDelete) p.resetTransientPipelineUiState(msg.dag);
            if (p.activeProjectRef.current?.id === msg.project_id || !msg.active_project) {
              p.setActiveProject(msg.active_project || null);
              p.setInspectorMode('live');
              p.setOcrInspectImageId('');
              if (!msg.active_project) {
                p.clearActiveWorkspaceState({
                  clearMultipart: !msg.multipart_state,
                  clearTelemetry: !msg.telemetry,
                  clearAlignment: true,
                });
              }
            }
          } else if (msg.type === 'project_switched' || msg.type === 'project_updated') {
            const analyzingPid = p.analyzingProjectIdRef?.current || null;
            if (msg.type === 'project_updated' && msg.project?.id) {
              p.deletedProjectIdsRef.current.delete(msg.project.id);
              if (Array.isArray(msg.projects)) {
                msg.projects.forEach((pr: any) => { if (pr?.id) p.deletedProjectIdsRef.current.delete(pr.id); });
                p.setProjects(msg.projects.filter((item: any) => item && !p.deletedProjectIdsRef.current.has(item.id)));
              } else {
                p.setProjects((prev) =>
                  prev.some((pr) => pr.id === msg.project.id)
                    ? prev.map((pr) => (pr.id === msg.project.id ? { ...pr, ...msg.project } : pr))
                    : [msg.project, ...prev]
                );
              }
              if ((!analyzingPid && (p.activeProjectRef.current?.id === msg.project.id || msg.project.is_active)) || (analyzingPid && msg.project.id === analyzingPid)) {
                p.setActiveProject(msg.project);
                if (msg.project.bundle_id) p.autoExpandBundleOnce(msg.project.bundle_id);
              }
            } else {
              const isDifferentProject = msg.type === 'project_switched' || (msg.project?.id && msg.project.id !== p.activeProjectRef.current?.id);
              if (Array.isArray(msg.projects)) {
                msg.projects.forEach((pr: any) => { if (pr?.id) p.deletedProjectIdsRef.current.delete(pr.id); });
                p.setProjects(msg.projects.filter((item: any) => item && !p.deletedProjectIdsRef.current.has(item.id)));
              }
              if (msg.telemetry) p.setTelemetry((prev) => ({ ...prev, ...msg.telemetry }));
              if (msg.multipart_state) p.setMultipartState((prev) => ({ ...prev, ...msg.multipart_state }));
              if (!analyzingPid || msg.project?.id === analyzingPid) {
                p.setActiveProject(msg.project || null);
                if (msg.project?.bundle_id) p.autoExpandBundleOnce(msg.project.bundle_id);
                if (isDifferentProject) {
                  p.setInspectorMode('live');
                  p.setOcrInspectImageId('');
                }
                p.fetchData();
              }
            }
          } else if (msg.type === 'map_frame_captured' && msg.frame?.frame_id) {
            p.onLiveStreamActivity?.();
            const mBid = String(msg.bundle_id || '').trim();
            const mBname = String(msg.bundle_name || '').trim();
            const mFn = String(msg.map_file_name || '').trim();
            const mCount = Number(msg.map_frames_captured || 0);
            const mEof = Number(msg.map_eof_total_lines || 0);
            const mf = msg.frame as FrameData;
            if (mBid) p.autoExpandBundleOnce(mBid);
            if (p.setBundleMapSummaries && mBid) {
              p.setBundleMapSummaries((prev) => ({
                ...prev,
                [mBid]: {
                  ...(prev[mBid] || { bundle_id: mBid, bundle_name: mBname || mBid, map_file_name: mFn }),
                  bundle_id: mBid,
                  bundle_name: mBname || prev[mBid]?.bundle_name || mBid,
                  map_file_name: mFn || prev[mBid]?.map_file_name || '',
                  map_frames_captured: Math.max(mCount, Number(prev[mBid]?.map_frames_captured || 0)),
                  map_eof_total_lines: mEof || prev[mBid]?.map_eof_total_lines,
                  live_capturing: true,
                  has_map_frames: true,
                },
              }));
            }
            if (mf.top_line > 0 || mf.bottom_line > 0) {
              p.setAlignmentData((prev) => ({
                ...prev,
                file_name: mFn || prev.file_name,
                first_line_number: mf.top_line > 0 ? mf.top_line : prev.first_line_number,
                last_line_number: mf.bottom_line > 0 ? mf.bottom_line : prev.last_line_number,
              }));
              p.setTelemetry((prev) => ({
                ...prev,
                current_top_line: mf.top_line > 0 ? mf.top_line : prev.current_top_line,
                current_bottom_line: mf.bottom_line > 0 ? mf.bottom_line : prev.current_bottom_line,
                current_page: mf.page_index || prev.current_page,
              }));
            }
            p.onMapFrameCaptured?.({
              bundleId: mBid,
              bundleName: mBname,
              mapFileName: mFn,
              frame: { ...mf, is_map_frame: true },
              mapFramesCaptured: mCount,
              eofLines: mEof,
            });
            try {
              window.dispatchEvent(new CustomEvent('rehydrate:map-frame-captured', { detail: msg }));
            } catch {}
          } else if (msg.type === 'document_updated') {
            const analyzingPid = p.analyzingProjectIdRef?.current || null;
            const docObj = msg.data || msg.document;
            if (docObj && (!analyzingPid || (msg.project_id && msg.project_id === analyzingPid))) {
              p.setDocumentData((prev) => ({
                ...prev,
                total_lines: docObj.total_lines ?? prev.total_lines,
                issue_count: docObj.issue_count ?? prev.issue_count,
                min_line: docObj.min_line ?? prev.min_line,
                max_line: docObj.max_line ?? prev.max_line,
                lines: Array.isArray(docObj.lines) ? docObj.lines : prev.lines,
              }));
              if (docObj.token_stats) p.setTokenStats(docObj.token_stats);
              if (p.followCurrentProcess && !analyzingPid) p.fetchLazyLines(undefined, undefined, true);
            }
          } else if (msg.type === 'rescan_all_frames_progress') {
            p.setSequentialRescanStatus({
              is_running: true,
              current_index: msg.current_index || 0,
              total_frames: msg.total_frames || 0,
              current_frame_id: msg.current_frame_id,
              current_top_line: msg.current_top_line,
              current_bottom_line: msg.current_bottom_line,
              total_verified_lines: msg.total_verified_lines,
              status_message: msg.status_message,
            });
            window.dispatchEvent(new CustomEvent('rescan_all_frames_update', { detail: msg }));
          } else if (msg.type === 'rescan_all_frames_complete') {
            p.setSequentialRescanStatus((prev) => ({ ...prev, is_running: false }));
            window.dispatchEvent(new CustomEvent('rescan_all_frames_update', { detail: msg }));
            p.fetchData();
          } else if (msg.type === 'headless_telemetry_started' || msg.type === 'headless_telemetry_progress') {
            if (msg.telemetry) p.setHeadlessTelemetry(msg.telemetry);
          } else if (msg.type === 'headless_telemetry_complete') {
            if (msg.telemetry) p.setHeadlessTelemetry(msg.telemetry);
            p.setIsHeadlessTelemetryOpen(true);
            p.fetchData();
          } else if (msg.type === 'headless_mode_updated') {
            if (typeof msg.headless_mode === 'boolean') p.setHeadlessMode(msg.headless_mode);
          } else if (msg.type === 'device_selected') {
            const newInfo = msg.device_info || msg.data;
            if (newInfo) {
              p.setDeviceInfo(newInfo);
              if (typeof newInfo.disable_device_fallback === 'boolean') p.setDisableDeviceFallback(newInfo.disable_device_fallback);
              if (Array.isArray(newInfo.disabled_devices)) p.setDisabledDevices(newInfo.disabled_devices);
              if (newInfo.active_model) {
                const targetMod = newInfo.active_model.toLowerCase().includes('pixel_8') ? 'pixel_8' : 'pixel_10';
                const disList: string[] = Array.isArray(newInfo.disabled_devices) ? newInfo.disabled_devices : [];
                if (!disList.includes(targetMod)) {
                  p.setDeviceModel(targetMod);
                  try { localStorage.setItem('mc_target_device_model', targetMod); } catch {}
                }
              }
            } else {
              apiJson<DeviceInfoData>('/api/device/info').then((info) => { if (info) p.setDeviceInfo(info); });
            }
            p.setStreamKey(Date.now());
          } else if ((msg.type === 'telemetry_updated' || msg.type === 'telemetry') && (msg.data || msg.telemetry)) {
            const tData = msg.telemetry || msg.data;
            p.setTelemetry((prev) => ({ ...prev, ...tData }));
            if (typeof tData.desktop_keyboard_prohibited === 'boolean') p.setDesktopKeyboardProhibited(tData.desktop_keyboard_prohibited);
            if (typeof tData.desktop_mode_enabled === 'boolean') p.setDesktopModeEnabled(tData.desktop_mode_enabled);
          } else if (msg.type === 'keyboard_prohibit_changed') {
            if (typeof msg.desktop_keyboard_prohibited === 'boolean') p.setDesktopKeyboardProhibited(msg.desktop_keyboard_prohibited);
          } else if (msg.type === 'desktop_mode_changed') {
            if (typeof msg.desktop_mode_enabled === 'boolean') {
              p.setDesktopModeEnabled(msg.desktop_mode_enabled);
              if (msg.hardware_connected === false) p.setLiveMode('phone');
            }
            p.setDesktopVerification(msg);
          } else if (msg.type === 'orchestration_event' && msg.telemetry) {
            p.setTelemetry(msg.telemetry);
          } else if (msg.type === 'frame_processed' && msg.data?.frame_id) {
            p.setFrames((prev) => prev.map((f) => (f.frame_id === msg.data.frame_id ? { ...f, ...msg.data } : f)));
          } else if (msg.type === 'frame_bounding_boxes' && msg.data?.frame_id) {
            p.setFrameBoundingBoxes((prev) => ({ ...prev, [msg.data.frame_id]: msg.data.boxes }));
          } else if (msg.type === 'project_init_progress') {
            if (msg.status === 'cancelled' || msg.status === 'aborted') {
              p.setProjectInitProgress(null);
              p.setIsAutoCreatingProject(false);
              if (msg.dag) {
                try { window.dispatchEvent(new CustomEvent('rehydrate:dag-state-reset', { detail: { dag: msg.dag } })); } catch {}
              }
            } else {
              p.setShowDag(true);
              p.setSelectedDag('all');
              p.setProjectInitProgress((prev) => ({
                active: true,
                percent: msg.percent ?? prev?.percent ?? 50,
                stage: msg.stage || prev?.stage || 'Initializing project...',
                status: msg.status || (msg.percent === 100 ? 'completed' : 'running'),
                totalLines: msg.total_lines ?? prev?.totalLines,
                error: msg.error,
                projectName: prev?.projectName,
              }));
              p.addTelemetryEvent('SYSTEM', `[DAG 1 Init] ${msg.stage || 'In progress'} (${msg.percent ?? 50}%)`, msg, 'initialize');
              if (msg.status === 'completed' || msg.percent === 100) p.fetchData();
            }
          } else if (msg.type === 'dag_telemetry_event' && msg.event) {
            const ev = msg.event;
            p.setEventsLog((prev) => {
              const eventId = ev.id || `${Date.now()}-${Math.random()}`;
              if (prev.some((item) => item.id === eventId)) return prev;
              return [...prev.slice(-499), { ...ev, id: eventId, ts: Date.now() }];
            });
          } else if (msg.type === 'key_event_telemetry' && msg.event) {
            const k = msg.event;
            const codes: number[] = Array.isArray(k.keycodes) ? k.keycodes : [];
            const downs = codes.filter((c: number) => c === 20).length;
            const caller = k.caller_node || 'system';
            const isHid = String(k.key_name || '').startsWith('CTRL_');
            const keyDag = caller === 'arrow_down' ? 'position_navigation' : (isHid ? 'initialize' : 'system');
            p.setEventsLog((prev) => [
              ...prev.slice(-499),
              {
                id: `ke-${k.id || Date.now()}-${Math.random()}`,
                timestamp: new Date().toLocaleTimeString(),
                ts: Date.now(),
                category: k.navigated_away ? 'ERROR' : 'PACER',
                message: `⌨ ${k.key_name} • ${codes.length} key(s)${downs ? ` (${downs}× ↓)` : ''} • ${k.duration_ms}ms • display #${k.display_id ?? '?'}${k.navigated_away ? ' • ⚠ navigated away' : ''}`,
                dag: keyDag,
                nodeId: caller === 'arrow_down' ? 'arrow_down' : undefined,
                level: k.navigated_away ? 'error' : 'info',
                data: { key_event: k },
              },
            ]);
          } else if (msg.type === 'dag_updated') {
            if (msg.dag) {
              p.syncAutoExpandFromDag(msg.dag);
              p.handleDagStatusChange?.({
                dag: msg.dag,
                capture_loop_running: typeof msg.capture_loop_running === 'boolean' ? msg.capture_loop_running : undefined,
                p0_running: typeof msg.p0_running === 'boolean' ? msg.p0_running : undefined,
                auto_pipeline_running: typeof msg.auto_pipeline_running === 'boolean' ? msg.auto_pipeline_running : undefined,
                is_any_dag_running: typeof msg.is_any_dag_running === 'boolean' ? msg.is_any_dag_running : undefined,
                running_groups: Array.isArray(msg.running_groups) ? msg.running_groups : undefined,
                running_group_codes: Array.isArray(msg.running_group_codes) ? msg.running_group_codes : undefined,
                loop_diagnosis: msg.loop_diagnosis,
              });
            }
            if (msg.dag && typeof msg.dag.headless_mode === 'boolean') p.setHeadlessMode(msg.dag.headless_mode);
            if (msg.telemetry) p.setTelemetry((prev) => ({ ...prev, ...msg.telemetry }));
            if (msg.alignment) p.setAlignmentData(msg.alignment);
            const dagNodeId = msg.node_id || msg.dag?.current_active_node || 'init_end';
            const devName = p.deviceInfoRef.current?.active_model || (p.deviceModelRef.current === 'pixel_10' ? 'Pixel 10 Pro XL' : 'Pixel 8 Pro');
            if (msg.status === 'error' || msg.error) {
              const errText = typeof msg.error === 'string' ? msg.error : (msg.error?.message || 'Node execution failed');
              p.setEventsLog((prev) => [
                ...prev.slice(-499),
                {
                  id: `${Date.now()}-${Math.random()}`,
                  timestamp: new Date().toLocaleTimeString(),
                  ts: Date.now(),
                  category: 'ERROR',
                  message: `${devName}: DAG 1 details of log trace • ${errText}`,
                  dag: 'initialize',
                  device: devName,
                  nodeId: dagNodeId,
                  level: 'error',
                  data: msg.dag_context || msg.dag?.nodes?.[dagNodeId]?.dag_context,
                  traceInsights: msg.trace_insights || msg.dag?.nodes?.[dagNodeId]?.trace_insights,
                  troubleshootingSteps: msg.troubleshooting_steps || msg.dag?.nodes?.[dagNodeId]?.troubleshooting_steps,
                  statusCode: 500,
                },
              ]);
            } else if (msg.status === 'completed' && msg.total_lines) {
              p.setEventsLog((prev) => [
                ...prev.slice(-499),
                {
                  id: `${Date.now()}-${Math.random()}`,
                  timestamp: new Date().toLocaleTimeString(),
                  ts: Date.now(),
                  category: 'OCR',
                  message: `${devName}: DAG 1 • Calibrated ${Number(msg.total_lines).toLocaleString()} total lines at EOF ✔`,
                  dag: 'initialize',
                  device: devName,
                  nodeId: msg.node_id || 'init_end',
                  level: 'success',
                  data: { total_lines: msg.total_lines },
                },
              ]);
            }
          } else if (msg.type === 'alignment_status') {
            p.onLiveStreamActivity?.();
            const d = msg.alignment || msg.data;
            if (d) p.setAlignmentData(d);
            if (msg.telemetry) p.setTelemetry((prev) => ({ ...prev, ...msg.telemetry }));
            if (msg.multipart_state) p.setMultipartState(msg.multipart_state);
          } else if (msg.type === 'teams_auth_required') {
            p.addTelemetryEvent(
              'ERROR',
              msg.message || 'Microsoft Teams authentication required (press Escape / enter Teams PIN)',
              msg,
              'markdown_file_change'
            );
            p.setManualPinFeedback({
              success: false,
              message: msg.message || 'Microsoft Teams PIN prompt is active — click Teams PIN (2992) or enable Auto-Enter PIN in Settings.',
              timestamp: Date.now(),
            });
            p.setStreamKey(Date.now());
          } else if (msg.type === 'auto_new_project_pipeline_status') {
            if (msg.telemetry) p.setTelemetry((prev) => ({ ...prev, ...msg.telemetry }));
            if (msg.multipart_state) p.setMultipartState(msg.multipart_state);
            if (Array.isArray(msg.projects)) {
              msg.projects.forEach((pr: any) => { if (pr?.id) p.deletedProjectIdsRef.current.delete(pr.id); });
              p.setProjects(msg.projects.filter((item: any) => item && !p.deletedProjectIdsRef.current.has(item.id)));
            }
            if (msg.project?.id) {
              p.deletedProjectIdsRef.current.delete(msg.project.id);
              const analyzingPid = p.analyzingProjectIdRef?.current || null;
              if (!analyzingPid || msg.project.id === analyzingPid) {
                p.setActiveProject(msg.project);
              }
              const bid = msg.project.bundle_id || (msg.bundle_name ? `bundle_${String(msg.bundle_name).trim().toLowerCase().replace(/[^a-z0-9]+/g, '_')}` : '');
              if (bid) p.autoExpandBundleOnce(bid);
            }
            if (msg.status === 'running') {
              p.setIsAutoCreatingProject(true);
              p.setProjectInitProgress({
                active: true,
                percent: Number(msg.percent ?? 20),
                stage: String(msg.message || 'Running full DAG pipeline...'),
                status: 'running',
                projectName: msg.bundle_name || msg.project?.bundle_name || msg.project?.name,
              });
            } else if (msg.status === 'completed') {
              p.isCreatingProjectRef.current = false;
              p.setIsAutoCreatingProject(false);
              p.setProjectInitProgress(null);
              if (msg.dag) p.handleDagStatusChange?.({ dag: msg.dag, p0_running: false, auto_pipeline_running: false });
              p.fetchData();
            } else if (msg.status === 'error' || msg.status === 'cancelled') {
              p.isCreatingProjectRef.current = false;
              p.setIsAutoCreatingProject(false);
              if (msg.status === 'cancelled') {
                p.resetTransientPipelineUiState(msg.dag);
              } else {
                const errMsg = String(msg.error || msg.message || 'Auto New Project pipeline stopped');
                p.setProjectInitProgress({ active: true, percent: Number(msg.percent ?? 0), stage: errMsg, status: 'error', error: errMsg });
              }
              p.fetchData();
            }
          } else if (msg.type === 'capture_loop_status') {
            if (typeof msg.running === 'boolean') p.setIsCaptureLoopRunning(msg.running);
            if (msg.telemetry) p.setTelemetry((prev) => ({ ...prev, ...msg.telemetry }));
          } else if (msg.type === 'loop_attention_required') {
            p.setIsCaptureLoopRunning(false);
            if (msg.telemetry) p.setTelemetry((prev) => ({ ...prev, ...msg.telemetry }));
          } else if (
            msg.type === 'multipart_transition_status' ||
            msg.type === 'multipart_transition_completed' ||
            msg.type === 'multipart_bundle_completed' ||
            msg.type === 'markdown_part_exported'
          ) {
            if (msg.multipart_state) p.setMultipartState(msg.multipart_state);
            if (Array.isArray(msg.projects)) {
              msg.projects.forEach((pr: any) => { if (pr?.id) p.deletedProjectIdsRef.current.delete(pr.id); });
              p.setProjects(msg.projects.filter((item: any) => item && !p.deletedProjectIdsRef.current.has(item.id)));
            }
            if (msg.project) {
              if (msg.project.id) p.deletedProjectIdsRef.current.delete(msg.project.id);
              const analyzingPid = p.analyzingProjectIdRef?.current || null;
              if (!analyzingPid || msg.project.id === analyzingPid) {
                p.setActiveProject(msg.project);
              }
              if (msg.project.bundle_id) p.autoExpandBundleOnce(msg.project.bundle_id);
            } else if (msg.multipart_state?.bundle_id) {
              p.autoExpandBundleOnce(msg.multipart_state.bundle_id);
            }
            if (msg.type === 'multipart_transition_completed' || msg.type === 'multipart_bundle_completed') {
              if (msg.type === 'multipart_bundle_completed') {
                p.resetTransientPipelineUiState(msg.dag);
              }
              p.setStreamKey(Date.now());
              p.fetchData();
            }
          } else if (msg.type === 'part_directory_structure_updated') {
            const targetPid = msg.project_id;
            const targetPno = Number(msg.part_number || 0);
            const targetBundleId = msg.bundle_id;
            const nextDs: DirectoryStructureData | undefined = msg.directory_structure;
            const seededIdx: CodescanIndexEntry[] | undefined = Array.isArray(msg.codescan_index) ? msg.codescan_index : undefined;
            const seededSum: CodescanIndexSummary | undefined = msg.codescan_index_summary;

            const patchProj = <T extends { codescan_index?: CodescanIndexEntry[] | null; codescan_index_summary?: CodescanIndexSummary | null; directory_structure?: DirectoryStructureData | null }>(item: T): T => {
              const hasPopulatedIdx = Array.isArray(item.codescan_index) && item.codescan_index.some((x) => x.index_populated !== false);
              return {
                ...item,
                directory_structure: nextDs,
                codescan_index: !hasPopulatedIdx && seededIdx && seededIdx.length > 0 ? seededIdx : item.codescan_index,
                codescan_index_summary: !hasPopulatedIdx && seededSum ? seededSum : item.codescan_index_summary,
              };
            };

            if (Array.isArray(msg.projects)) {
              msg.projects.forEach((pr: any) => { if (pr?.id) p.deletedProjectIdsRef.current.delete(pr.id); });
              p.setProjects(msg.projects.filter((item: any) => item && !p.deletedProjectIdsRef.current.has(item.id)));
            } else if (targetPid && nextDs) {
              p.setProjects((prev) => prev.map((pr) => (pr.id === targetPid ? patchProj(pr) : pr)));
            }
            if (targetPid && nextDs) {
              p.setActiveProject((prev) => (prev && prev.id === targetPid ? patchProj(prev) : prev));
            }
            if (targetPno > 0 && nextDs) {
              const incomingDsStem = normalizeBundleStemUI(msg.file_name || msg.bundle_name || targetBundleId);
              p.setDagP0PartsByNum((prev) => {
                const existing = prev[targetPno];
                const existingStem = normalizeBundleStemUI(
                  existing?.file_name || existing?.base_prefix || existing?.bundle_name || existing?.bundle_id
                );
                const sameRow =
                  !existing ||
                  !incomingDsStem ||
                  !existingStem ||
                  bundleStemsMatchUI(existingStem, incomingDsStem);
                const base = sameRow ? { ...(existing || {}) } : {};
                return {
                  ...(sameRow ? prev : {}),
                  [targetPno]: {
                    ...base,
                    bundle_id: targetBundleId || base.bundle_id || undefined,
                    bundle_name: msg.bundle_name || base.bundle_name || undefined,
                    project_id: targetPid || base.project_id || undefined,
                    file_name: msg.file_name || base.file_name || undefined,
                    directory_structure: nextDs,
                    codescan_index: base.codescan_index?.some((x: any) => x.index_populated !== false)
                      ? base.codescan_index
                      : seededIdx || base.codescan_index,
                  },
                };
              });
              p.setMultipartState((prev) => {
                if (!Array.isArray(prev.predetermined_parts) || prev.predetermined_parts.length === 0) return prev;
                const prevStem = normalizeBundleStemUI(prev.bundle_id || prev.base_prefix || prev.folder_name);
                if (incomingDsStem && prevStem && !bundleStemsMatchUI(prevStem, incomingDsStem)) return prev;
                return {
                  ...prev,
                  predetermined_parts: prev.predetermined_parts.map((pt) =>
                    Number(pt.part_number || 0) === targetPno
                      ? { ...patchProj(pt), directory_structure_file_count: Number(nextDs.file_count ?? nextDs.file_ranges?.length ?? 0) }
                      : pt
                  ),
                };
              });
            }
            const activePno = Number(p.activeProjectRef.current?.part_number || p.multipartStateRef.current?.current_part || 1);
            if (
              msg.auto_expand_chevron !== false &&
              (targetPno === activePno || activePno <= 0) &&
              ((Array.isArray(msg.file_ranges) && msg.file_ranges.length > 0) || Number(nextDs?.file_count || 0) > 0 || (seededIdx && seededIdx.length > 0))
            ) {
              p.autoExpandPartChevrons({ bundleId: targetBundleId, partNumber: targetPno, projectId: targetPid });
            }
          } else if (msg.type === 'codescan_index_updated' || msg.type === 'file_swarm_verified') {
            const targetPid = msg.project_id;
            const targetBid = String(msg.bundle_id || '').trim().toLowerCase();
            const targetPno = Number(msg.part_number || msg.part_index || 0);
            const nextIdx: CodescanIndexEntry[] | undefined = Array.isArray(msg.codescan_index) ? msg.codescan_index : undefined;
            const nextSum: CodescanIndexSummary | undefined = msg.codescan_index_summary;
            const nextP0Ver: P0PartVerificationData | undefined = msg.p0_verification;
            const nextDs: DirectoryStructureData | undefined = msg.directory_structure;
            const nextFrameCount: number | undefined = typeof msg.frame_count === 'number' ? msg.frame_count : undefined;
            const patchFields = {
              ...(nextIdx ? { codescan_index: nextIdx, codescan_index_summary: nextSum } : {}),
              ...(nextDs ? { directory_structure: nextDs } : {}),
              ...(nextP0Ver ? { p0_verification: nextP0Ver } : {}),
              ...(nextFrameCount !== undefined ? { frame_count: nextFrameCount } : {}),
            };
            const isCrossSessionSkip = msg.source === 'mobile_monitor' || msg.source === 'web_ui';
            if (msg.multipart_state && !isCrossSessionSkip) {
              p.setMultipartState(msg.multipart_state);
            } else if (targetPno > 0 && (nextIdx || nextP0Ver || nextDs)) {
              p.setMultipartState((prev) => {
                if (!Array.isArray(prev.predetermined_parts) || prev.predetermined_parts.length === 0) return prev;
                const prevBid = String(prev.bundle_id || '').trim().toLowerCase();
                if (targetBid && prevBid && prevBid !== targetBid) return prev;
                return {
                  ...prev,
                  predetermined_parts: prev.predetermined_parts.map((pt) =>
                    Number(pt.part_number || 0) === targetPno ? { ...pt, ...patchFields } : pt
                  ),
                };
              });
            }
            if (targetPno > 0 && (nextIdx || nextP0Ver || nextDs)) {
              const incomingIdxStem = normalizeBundleStemUI(msg.file_name || msg.bundle_name || targetBid);
              p.setDagP0PartsByNum((prev) => {
                const existing = prev[targetPno];
                const existingStem = normalizeBundleStemUI(
                  existing?.file_name || existing?.base_prefix || existing?.bundle_name || existing?.bundle_id
                );
                const sameRow =
                  !existing ||
                  !incomingIdxStem ||
                  !existingStem ||
                  bundleStemsMatchUI(existingStem, incomingIdxStem);
                const base = sameRow ? { ...(existing || {}) } : {};
                return {
                  ...(sameRow ? prev : {}),
                  [targetPno]: {
                    ...base,
                    bundle_id: msg.bundle_id || base.bundle_id || undefined,
                    bundle_name: msg.bundle_name || base.bundle_name || undefined,
                    project_id: targetPid || base.project_id || undefined,
                    file_name: msg.file_name || base.file_name || undefined,
                    ...(nextIdx ? { codescan_index: nextIdx } : {}),
                    ...(nextDs ? { directory_structure: nextDs } : {}),
                    ...(nextP0Ver ? { p0_verification: nextP0Ver } : {}),
                    ...(nextFrameCount !== undefined ? { map_frames_captured: nextFrameCount } : {}),
                  },
                };
              });
              p.fetchBundleMapSummaries();
            }
            if ((targetPid || (targetBid && targetPno > 0)) && (nextIdx || nextP0Ver || nextDs)) {
              const matchesProject = (pr: any) =>
                Boolean(
                  (targetPid && pr.id === targetPid) ||
                  (targetBid && targetPno > 0 && String(pr.bundle_id || '').trim().toLowerCase() === targetBid && Number(pr.part_number || 0) === targetPno)
                );
              p.setProjects((prev) => prev.map((pr) => (matchesProject(pr) ? { ...pr, ...patchFields } : pr)));
              p.setActiveProject((prev) => (prev && matchesProject(prev) ? { ...prev, ...patchFields } : prev));
              if (nextIdx) {
                p.setTelemetry((prev) => {
                  const curActive = p.activeProjectRef.current;
                  if (curActive && !matchesProject(curActive)) return prev;
                  const nextAcf =
                    prev.active_codescan_file && msg.file &&
                    (String(prev.active_codescan_file.normalized_path || prev.active_codescan_file.path || '').toLowerCase() ===
                      String(msg.file.normalized_path || msg.file.path || '').toLowerCase())
                      ? { ...prev.active_codescan_file, skipped: Boolean(msg.skipped) }
                      : prev.active_codescan_file;
                  return {
                    ...prev,
                    codescan_index: nextIdx,
                    codescan_index_summary: nextSum,
                    codescan_index_project_id: targetPid || curActive?.id,
                    active_codescan_file: nextAcf,
                    ...(msg.message ? { status_message: String(msg.message) } : {}),
                  };
                });
              }
              if (Array.isArray(msg.saved_frames) && msg.saved_frames.length > 0 && p.activeProjectRef.current?.id === targetPid) {
                p.setFrames((prev) => {
                  const byId = new Map(prev.map((f) => [f.frame_id, f]));
                  for (const sf of msg.saved_frames) if (sf?.frame_id) byId.set(sf.frame_id, sf);
                  return Array.from(byId.values()).sort((a, b) => (a.page_index || 0) - (b.page_index || 0));
                });
              }
            }
            if (msg.source === 'mobile_monitor' && msg.message) {
              p.addTelemetryEvent('SYSTEM', String(msg.message));
            }
            try {
              window.dispatchEvent(new CustomEvent('rehydrate:hierarchy-progress-refresh'));
            } catch {}
          } else if (msg.type === 'config_updated') {
            if (typeof msg.auto_enter_pin === 'boolean') p.setAutoEnterPin(msg.auto_enter_pin);
            const srvPin = String(msg.teams_pin || msg.device_pin || '').trim();
            if (srvPin) {
              p.setSavedDevicePin(srvPin);
              if (!p.isPinDirtyRef.current && document.activeElement?.id !== 'device-pin-input') {
                p.setDevicePinInput(srvPin);
              }
            }
          } else if (msg.type === 'pin_entry_executed') {
            p.setManualPinFeedback({
              success: Boolean(msg.success),
              message: msg.message || (msg.success ? 'PIN submitted successfully' : 'PIN entry failed'),
              timestamp: Date.now(),
            });
          } else if (msg.type === 'analyzer_workspace_ready') {
            if (msg.ocr_and_correction_scores) p.setLiveAnalyzerScores(msg.ocr_and_correction_scores);
            p.onAnalyzerWorkspaceReady?.({
              projectId: String(msg.project_id || ''),
              vfsFilesCount: Number(msg.vfs_files_count || 0),
              compilationSummary: msg.compilation_summary,
              scores: msg.ocr_and_correction_scores || null,
              attributeAuditSummary: msg.bundle_attribute_audit_summary,
            });
            p.fetchData();
            try {
              window.dispatchEvent(new CustomEvent('rehydrate:hierarchy-progress-refresh'));
              window.dispatchEvent(new CustomEvent('rehydrate:analyzer-workspace-ready', { detail: msg }));
            } catch {}
          } else if (msg.type === 'sessions_updated') {
            try {
              window.dispatchEvent(new CustomEvent('rehydrate:sessions-updated', { detail: { sessions: msg.sessions } }));
            } catch {}
          } else if (msg.type === 'session_projects_cleared' || msg.type === 'all_sessions_deleted') {
            if (Array.isArray(msg.deleted_project_ids)) {
              for (const dpid of msg.deleted_project_ids) {
                if (dpid) p.deletedProjectIdsRef.current.add(String(dpid));
              }
            }
            const nextProjects = Array.isArray(msg.projects)
              ? msg.projects.filter((item: any) => item && !p.deletedProjectIdsRef.current.has(item.id))
              : [];
            p.setProjects(nextProjects);
            if (msg.type === 'all_sessions_deleted' || nextProjects.length === 0 || (p.activeProjectRef.current?.id && p.deletedProjectIdsRef.current.has(p.activeProjectRef.current.id))) {
              p.setActiveProject(nextProjects[0] || null);
              p.clearActiveWorkspaceState({
                clearMultipart: true,
                clearTelemetry: true,
                clearAlignment: true,
              });
            }
            try {
              window.dispatchEvent(new CustomEvent('rehydrate:hierarchy-progress-refresh'));
              if (Array.isArray(msg.sessions)) {
                window.dispatchEvent(new CustomEvent('rehydrate:sessions-updated', { detail: { sessions: msg.sessions } }));
              }
            } catch {}
          } else if (msg.type === 'projects_updated') {
            if (Array.isArray(msg.deleted_project_ids)) {
              for (const dpid of msg.deleted_project_ids) {
                if (dpid) p.deletedProjectIdsRef.current.add(String(dpid));
              }
            }
            if (Array.isArray(msg.projects)) {
              const filtered = msg.projects.filter(
                (item: any) => item && !p.deletedProjectIdsRef.current.has(item.id)
              );
              p.setProjects(filtered);
              const curId = p.activeProjectRef.current?.id;
              if (curId && p.deletedProjectIdsRef.current.has(curId)) {
                p.setActiveProject(filtered[0] || null);
                if (filtered.length === 0) {
                  p.clearActiveWorkspaceState({
                    clearMultipart: true,
                    clearTelemetry: true,
                    clearAlignment: true,
                  });
                }
              }
            }
            try {
              window.dispatchEvent(new CustomEvent('rehydrate:hierarchy-progress-refresh'));
            } catch {}
          } else if (msg.type === 'scan_aborted') {
            p.resetTransientPipelineUiState(msg.dag);
            if (msg.detached) {
              p.setActiveProject(null);
              p.clearActiveWorkspaceState({ clearMultipart: true, clearTelemetry: true, clearAlignment: true });
            }
            if (Array.isArray(msg.projects)) {
              p.setProjects(msg.projects.filter((item: any) => item && !p.deletedProjectIdsRef.current.has(item.id)));
            }
            if (msg.telemetry) p.setTelemetry((prev) => ({ ...prev, ...msg.telemetry }));
            p.addTelemetryEvent('SYSTEM', msg.reason || 'Scan aborted');
          } else if (msg.type === 'dag_group_stopped' || msg.type === 'dag_all_stopped') {
            if (msg.type === 'dag_all_stopped' || !msg.is_any_dag_running) {
              p.resetTransientPipelineUiState(msg.dag);
            } else {
              try {
                window.dispatchEvent(new CustomEvent('rehydrate:dag-state-reset', { detail: { dag: msg.dag, running_groups: msg.running_groups, is_any_dag_running: msg.is_any_dag_running } }));
              } catch {}
            }
            if (msg.telemetry) p.setTelemetry((prev) => ({ ...prev, ...msg.telemetry }));
            p.addTelemetryEvent('SYSTEM', msg.reason || 'DAG group stopped');
          } else if (msg.type === 'session_terminated') {
            if (msg.session_id && msg.session_id === getCurrentSessionId()) {
              setCurrentSessionId('default');
              p.resetTransientPipelineUiState();
              void p.fetchData();
            }
          }
        } catch {}
      };
    };

    const reconnectRef = params.wsReconnectNowRef;
    const forceReconnect = () => {
      if (isDisposed) return;
      wsRetryAttempt = 0;
      if (timer) { clearTimeout(timer); timer = null; }
      if (ws) {
        const oldWs = ws;
        ws = null;
        oldWs.onopen = null;
        oldWs.onclose = null;
        oldWs.onerror = null;
        oldWs.onmessage = null;
        try { oldWs.close(); } catch {}
      }
      connect();
    };
    reconnectRef.current = () => {
      if (isDisposed) return;
      wsRetryAttempt = 0;
      if (timer) { clearTimeout(timer); timer = null; }
      if (!ws || ws.readyState === WebSocket.CLOSED || ws.readyState === WebSocket.CLOSING) connect();
    };
    const onSessionChanged = () => {
      forceReconnect();
    };
    window.addEventListener(SESSION_CHANGED_EVENT, onSessionChanged);
    connect();

    return () => {
      isDisposed = true;
      reconnectRef.current = null;
      window.removeEventListener(SESSION_CHANGED_EVENT, onSessionChanged);
      if (timer) { clearTimeout(timer); timer = null; }
      if (ws) {
        ws.onopen = null;
        ws.onclose = null;
        ws.onerror = null;
        ws.onmessage = null;
        ws.close();
        ws = null;
      }
    };
  }, [params.activeApiBase, params.wsReconnectNowRef, paramsRef]);
}
