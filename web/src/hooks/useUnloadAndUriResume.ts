import { useState, useEffect, useRef, useCallback } from 'react';
import { flushSync } from 'react-dom';
import type { MutableRefObject } from 'react';
import type { ProjectData } from '../types';
import type { TelemetryEvent } from '../TelemetryToaster';
import type { UnloadPromptRequest, UnloadTriggerKind } from '../components/workspace/UnloadProtectionModal';
import { api } from '../utils/apiClient';
import { getCurrentSessionId } from '../utils/sessionClient';
import {
  parseWorkspaceUriParams,
  syncWorkspaceUriParams,
  type WorkspaceUriTarget,
} from '../utils/workspaceUri';
import { useLatestRef } from './useLatestRef';

export interface WorkspaceResumeSideInfo {
  project_id: string;
  project_name: string;
  bundle_id: string;
  bundle_name: string;
  part_number: number;
  total_parts: number;
  part_file_name?: string;
  file_name?: string;
  line_number?: number;
  first_line?: number;
  last_line?: number;
  last_bottom_line?: number;
  target_total_lines?: number;
  is_already_complete?: boolean;
  is_aligned?: boolean;
  is_map_file?: boolean;
  matched_existing_project?: boolean;
  matched_existing_bundle?: boolean;
}

export interface WorkspaceResumeCheckResponse {
  status: string;
  decision: 'already_running' | 'device_disconnected' | 'exact_match_resume' | 'prompt_switch_to_desktop';
  should_auto_resume: boolean;
  should_prompt_switch: boolean;
  uri_target: WorkspaceResumeSideInfo;
  desktop_detected: WorkspaceResumeSideInfo | null;
  matches: { project: boolean; part: boolean; line: boolean };
  mismatch_reason: 'different_project' | 'different_part' | 'different_line' | null;
  mismatch_summary: string;
  recommended_resume_line: number;
}

export interface UseUnloadAndUriResumeParams {
  backendConnected: boolean;
  projects: ProjectData[];
  activeProject: ProjectData | null;
  currentLine: number;
  workspaceView?: string;
  isCaptureLoopRunning: boolean;
  isAnyPipelineRunning: boolean;
  deviceSerial?: string | null;
  scrollToLineRef: MutableRefObject<((lineNumber: number) => void) | null>;
  onSwitchToProject: (
    projectId: string,
    opts?: { skipRestoreSelection?: boolean; forceReadOnly?: boolean }
  ) => Promise<any>;
  onCaptureStarted: () => void;
  onRefreshData: () => Promise<void>;
  onFetchLazyLines: (from?: number, to?: number, follow?: boolean, explicitProjectId?: string) => Promise<void>;
  addTelemetryEvent: (
    category: TelemetryEvent['category'],
    message: string,
    data?: any,
    dag?: TelemetryEvent['dag']
  ) => void;
}

/**
 * 1. Prevents accidental page unload / tab close / browser back navigation (`beforeunload` + `popstate` guard).
 * 2. Keeps browser URI query parameters continuously synced with the active project, part, and line
 *    (`?session=...&project=...&bundle=...&part=...&line=...`).
 * 3. On initial startup/reload with URI parameters, verifies alignment against the live Android Desktop
 *    Mode Teams Markdown editor:
 *      - Exact match (project + part + line): automatically resumes right where capture left off.
 *      - Mismatch (different project, part, or line open in Teams): opens an interactive alignment prompt
 *        asking whether to switch to the opened Teams file and continue aligned at the displayed line.
 */
export function useUnloadAndUriResume(params: UseUnloadAndUriResumeParams) {
  const initialUriRef = useRef<WorkspaceUriTarget>(parseWorkspaceUriParams());
  const resumeCheckDoneRef = useRef(false);
  const uriReadyForWriteRef = useRef(!initialUriRef.current.hasExplicitResumeTarget);
  const pRef = useLatestRef(params);

  const [resumePrompt, setResumePrompt] = useState<WorkspaceResumeCheckResponse | null>(null);
  const [isResolvingResumeAction, setIsResolvingResumeAction] = useState(false);
  const [resumeStatusBanner, setResumeStatusBanner] = useState<{
    kind: 'info' | 'success' | 'warning';
    message: string;
  } | null>(null);
  const [unloadPrompt, setUnloadPrompt] = useState<UnloadPromptRequest | null>(null);
  const unloadPromptRef = useRef<UnloadPromptRequest | null>(null);
  unloadPromptRef.current = unloadPrompt;
  const [deferredViteReload, setDeferredViteReload] = useState<{ detail: string } | null>(null);

  const allowUnloadOnceRef = useRef(false);
  const pendingViteReloadResolveRef = useRef<(() => void) | null>(null);

  const openUnloadPrompt = useCallback((trigger: UnloadTriggerKind, detail?: string, syncPaint = false) => {
    const next: UnloadPromptRequest = { trigger, detail, openedAt: Date.now() };
    if (syncPaint) {
      try {
        flushSync(() => setUnloadPrompt(next));
        return;
      } catch {
        // Fallback if already inside a React render/commit
      }
    }
    setUnloadPrompt(next);
  }, []);

  const requestSafeReload = useCallback((detail?: string) => {
    openUnloadPrompt('manual_reload', detail);
  }, [openUnloadPrompt]);

  const handleStayOnPage = useCallback(() => {
    const cur = unloadPromptRef.current;
    setUnloadPrompt(null);
    if (cur?.trigger === 'vite_reload') {
      setDeferredViteReload({
        detail: cur.detail || 'Dev server updated — reload when ready to pick up the latest build.',
      });
    }
  }, []);

  const handleConfirmUnload = useCallback(() => {
    const cur = unloadPrompt;
    allowUnloadOnceRef.current = true;
    setUnloadPrompt(null);
    setDeferredViteReload(null);

    if (cur?.trigger === 'back_navigation') {
      window.history.go(-2);
      return;
    }

    if (pendingViteReloadResolveRef.current) {
      const resolve = pendingViteReloadResolveRef.current;
      pendingViteReloadResolveRef.current = null;
      resolve();
      // Safety fallback in case Vite's listener had already settled
      window.setTimeout(() => {
        window.location.reload();
      }, 250);
      return;
    }

    window.location.reload();
  }, [unloadPrompt]);

  // 1. Page Unload, Keyboard Reload, Vite HMR Full-Reload, & Back-Navigation Guard
  useEffect(() => {
    if (typeof window === 'undefined') return;

    const handleBeforeUnload = (event: BeforeUnloadEvent) => {
      if (allowUnloadOnceRef.current) return;
      event.preventDefault();
      // Required by Chromium / Edge / Firefox to display the native browser confirmation sheet
      event.returnValue = '';
      // Also surface Rehydrate's rich context modal immediately so the user sees exact live activity
      // and impact if they cancel the generic browser sheet (or behind it where supported)
      openUnloadPrompt('browser_unload', undefined, true);
      return '';
    };

    const handleKeyDown = (event: KeyboardEvent) => {
      const isF5 = event.key === 'F5';
      const isModR = (event.ctrlKey || event.metaKey) && !event.altKey && event.key.toLowerCase() === 'r';
      if (!isF5 && !isModR) return;
      event.preventDefault();
      event.stopPropagation();
      const shortcutLabel = isF5
        ? 'Keyboard reload shortcut intercepted (F5)'
        : event.shiftKey
        ? 'Hard reload shortcut intercepted (Ctrl/Cmd+Shift+R)'
        : 'Keyboard reload shortcut intercepted (Ctrl/Cmd+R)';
      openUnloadPrompt('keyboard_reload', shortcutLabel);
    };

    window.addEventListener('beforeunload', handleBeforeUnload, { capture: true });
    window.addEventListener('keydown', handleKeyDown, { capture: true });

    // Push a single history sentinel so accidental browser Back / mouse-Back does not immediately unload the SPA
    try {
      if (!window.history.state || !window.history.state.__rehydrateUnloadGuard) {
        window.history.pushState(
          { ...(window.history.state || {}), __rehydrateUnloadGuard: true },
          '',
          window.location.href
        );
      }
    } catch {}

    const handlePopState = () => {
      if (allowUnloadOnceRef.current) return;
      try {
        window.history.pushState(
          { __rehydrateUnloadGuard: true },
          '',
          window.location.href
        );
      } catch {}
      openUnloadPrompt('back_navigation', 'Browser back navigation was intercepted');
    };

    window.addEventListener('popstate', handlePopState);

    // Intercept Vite dev-server full reloads & restarts so Vite waits for Rehydrate's modal
    // instead of blindly calling location.reload() and triggering Chrome's generic "Reload site?" prompt.
    let cleanupHot: (() => void) | null = null;
    if (import.meta.hot) {
      const onViteFullReload = (payload?: { path?: string }) => {
        if (allowUnloadOnceRef.current) return;
        const pathLabel = payload?.path ? `Updated ${payload.path}` : 'Vite dev server requested a full page reload';
        return new Promise<void>((resolve) => {
          pendingViteReloadResolveRef.current = resolve;
          openUnloadPrompt('vite_reload', pathLabel);
        });
      };

      const onViteWsDisconnect = () => {
        if (allowUnloadOnceRef.current) return;
        return new Promise<void>((resolve) => {
          pendingViteReloadResolveRef.current = resolve;
          openUnloadPrompt(
            'vite_reload',
            'Vite dev server restarted or reconnected — reload when ready to apply updates'
          );
        });
      };

      import.meta.hot.on('vite:beforeFullReload', onViteFullReload);
      import.meta.hot.on('vite:ws:disconnect', onViteWsDisconnect);
      cleanupHot = () => {
        import.meta.hot?.off('vite:beforeFullReload', onViteFullReload);
        import.meta.hot?.off('vite:ws:disconnect', onViteWsDisconnect);
      };
    }

    return () => {
      window.removeEventListener('beforeunload', handleBeforeUnload, { capture: true });
      window.removeEventListener('keydown', handleKeyDown, { capture: true });
      window.removeEventListener('popstate', handlePopState);
      cleanupHot?.();
    };
  }, [openUnloadPrompt]);

  // Auto-dismiss transient resume status banners after 9s
  useEffect(() => {
    if (!resumeStatusBanner) return;
    const t = window.setTimeout(() => setResumeStatusBanner(null), 9000);
    return () => window.clearTimeout(t);
  }, [resumeStatusBanner]);

  const jumpUiToLine = useCallback(
    async (projectId: string | null, lineNumber: number) => {
      if (!lineNumber || lineNumber <= 0) return;
      const cur = pRef.current;
      try {
        await cur.onFetchLazyLines(Math.max(1, lineNumber - 40), lineNumber + 120, false, projectId || undefined);
      } catch {}
      window.setTimeout(() => {
        try {
          cur.scrollToLineRef.current?.(lineNumber);
        } catch {}
      }, 150);
    },
    [pRef]
  );

  // 2. One-shot post-hydration URI Resume & Desktop Teams Alignment Verification
  useEffect(() => {
    if (resumeCheckDoneRef.current) return;
    if (!params.backendConnected) return;
    if (!params.projects || params.projects.length === 0) return;

    const target = initialUriRef.current;
    resumeCheckDoneRef.current = true;

    const hasExplicit = target.hasExplicitResumeTarget;
    const fallbackProj = params.activeProject || params.projects.find((p) => p.is_active) || params.projects[0] || null;
    if (!hasExplicit && !fallbackProj) {
      uriReadyForWriteRef.current = true;
      return;
    }

    let cancelled = false;
    (async () => {
      const cur = pRef.current;
      try {
        const res = await api('/api/workspace/resume-check', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            project_id: target.projectId || fallbackProj?.id || undefined,
            bundle_id: target.bundleId || fallbackProj?.bundle_id || undefined,
            part_number: target.partNumber || fallbackProj?.part_number || undefined,
            line_number: target.lineNumber || (cur.currentLine > 0 ? cur.currentLine : undefined),
            file_name: target.fileName || fallbackProj?.part_file_name || undefined,
            serial: cur.deviceSerial || undefined,
          }),
        });

        if (cancelled) return;
        if (!res.ok) {
          uriReadyForWriteRef.current = true;
          return;
        }

        const checkData: WorkspaceResumeCheckResponse = await res.json();
        if (cancelled) return;

        const uriPid = checkData.uri_target?.project_id || target.projectId || fallbackProj?.id || null;
        const uriLine = checkData.uri_target?.line_number || target.lineNumber || 0;

        if (checkData.decision === 'exact_match_resume') {
          if (!hasExplicit) {
            // Bare URL already matches Desktop Teams position -> sync URI without surprising auto-start
            uriReadyForWriteRef.current = true;
            return;
          }
          // Explicit URI target matches Desktop Teams project, part, and line -> auto-resume right where it left off!
          if (uriPid && cur.activeProject?.id !== uriPid) {
            await cur.onSwitchToProject(uriPid, { skipRestoreSelection: true });
          }

          const contRes = await api('/api/workspace/resume-align-and-continue', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              action: 'resume_uri',
              project_id: uriPid,
              bundle_id: checkData.uri_target?.bundle_id || target.bundleId,
              part_number: checkData.uri_target?.part_number || target.partNumber,
              file_name: checkData.uri_target?.part_file_name || target.fileName,
              desktop_first_line: checkData.desktop_detected?.first_line || 0,
              desktop_last_line: checkData.desktop_detected?.last_line || 0,
              target_line: checkData.recommended_resume_line || uriLine,
              start_capture: Boolean(checkData.should_auto_resume),
              serial: cur.deviceSerial || undefined,
            }),
          });
          const contData = contRes.ok ? await contRes.json().catch(() => null) : null;
          if (contData?.capture_started) {
            cur.onCaptureStarted();
          }
          await cur.onRefreshData();
          await jumpUiToLine(uriPid, contData?.resume_from_line || uriLine);

          const msg =
            contData?.message ||
            checkData.mismatch_summary ||
            `Resumed project at Line ${checkData.recommended_resume_line.toLocaleString()}.`;
          cur.addTelemetryEvent('SYSTEM', `URI Auto-Resume: ${msg}`, checkData);
          setResumeStatusBanner({ kind: 'success', message: msg });
          uriReadyForWriteRef.current = true;
          return;
        }

        if (checkData.decision === 'prompt_switch_to_desktop') {
          // Desktop Teams editor is displaying a different project, part, or line -> prompt user!
          if (uriPid && cur.activeProject?.id !== uriPid) {
            await cur.onSwitchToProject(uriPid, { skipRestoreSelection: true, forceReadOnly: true });
          }
          setResumePrompt(checkData);
          cur.addTelemetryEvent(
            'SYSTEM',
            `Desktop Teams mismatch detected on URI resume: ${checkData.mismatch_summary}`,
            checkData
          );
          return;
        }

        // `already_running` or `device_disconnected`: restore URL project/line cleanly without disrupting capture
        if (uriPid && cur.activeProject?.id !== uriPid && checkData.decision !== 'already_running') {
          await cur.onSwitchToProject(uriPid, { skipRestoreSelection: true });
        }
        if (uriLine > 0) {
          await jumpUiToLine(uriPid, uriLine);
        }
        uriReadyForWriteRef.current = true;
      } catch (err) {
        console.warn('[URI Resume] Alignment check failed:', err);
        uriReadyForWriteRef.current = true;
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [params.backendConnected, params.projects.length, jumpUiToLine, pRef]);

  // 3. Handlers for the Desktop Alignment Mismatch Prompt Modal
  const handleConfirmSwitchToDesktop = useCallback(async () => {
    if (!resumePrompt || isResolvingResumeAction) return;
    const cur = pRef.current;
    const desk = resumePrompt.desktop_detected;
    if (!desk) {
      setResumePrompt(null);
      uriReadyForWriteRef.current = true;
      return;
    }

    setIsResolvingResumeAction(true);
    try {
      const res = await api('/api/workspace/resume-align-and-continue', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action: 'switch_to_desktop',
          project_id: desk.project_id || undefined,
          bundle_id: desk.bundle_id || undefined,
          bundle_name: desk.bundle_name || undefined,
          part_number: desk.part_number || 1,
          total_parts: desk.total_parts || 1,
          file_name: desk.file_name || undefined,
          desktop_first_line: desk.first_line || 1,
          desktop_last_line: desk.last_line || 0,
          target_line: resumePrompt.recommended_resume_line || desk.first_line || 1,
          start_capture: !desk.is_map_file,
          serial: cur.deviceSerial || undefined,
        }),
      });
      const data = res.ok ? await res.json().catch(() => null) : null;
      const switchedPid = data?.project?.id || desk.project_id || null;
      const alignedLine = Number(data?.resume_from_line || desk.first_line || 1);

      if (data?.capture_started) {
        cur.onCaptureStarted();
      }
      await cur.onRefreshData();
      if (switchedPid) {
        await cur.onSwitchToProject(switchedPid, { skipRestoreSelection: true });
      }
      await jumpUiToLine(switchedPid, alignedLine);

      syncWorkspaceUriParams({
        sessionId: getCurrentSessionId(),
        projectId: switchedPid,
        bundleId: data?.project?.bundle_id || desk.bundle_id || null,
        partNumber: data?.project?.part_number || desk.part_number || 1,
        lineNumber: alignedLine,
        fileName: data?.project?.part_file_name || desk.file_name || null,
        view: cur.workspaceView,
      });

      const msg =
        data?.message ||
        `Switched to ${desk.file_name || desk.project_name} and continuing aligned at Line ${alignedLine.toLocaleString()}.`;
      cur.addTelemetryEvent('SYSTEM', msg, data);
      setResumeStatusBanner({ kind: 'success', message: msg });
    } finally {
      setIsResolvingResumeAction(false);
      setResumePrompt(null);
      uriReadyForWriteRef.current = true;
    }
  }, [resumePrompt, isResolvingResumeAction, jumpUiToLine, pRef]);

  const handleKeepUriProjectOnly = useCallback(async () => {
    if (!resumePrompt || isResolvingResumeAction) return;
    const uriTgt = resumePrompt.uri_target;
    setIsResolvingResumeAction(true);
    try {
      await api('/api/workspace/resume-align-and-continue', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action: 'keep_uri_view_only',
          project_id: uriTgt?.project_id || undefined,
          bundle_id: uriTgt?.bundle_id || undefined,
          part_number: uriTgt?.part_number || undefined,
          target_line: uriTgt?.line_number || undefined,
          start_capture: false,
        }),
      }).catch(() => {});
      if (uriTgt?.line_number && uriTgt.line_number > 0) {
        await jumpUiToLine(uriTgt.project_id || null, uriTgt.line_number);
      }
      setResumeStatusBanner({
        kind: 'info',
        message: `Kept URL project "${uriTgt?.part_file_name || uriTgt?.project_name || 'workspace'}" open (Teams desktop editor left untouched).`,
      });
    } finally {
      setIsResolvingResumeAction(false);
      setResumePrompt(null);
      uriReadyForWriteRef.current = true;
    }
  }, [resumePrompt, isResolvingResumeAction, jumpUiToLine, pRef]);

  // 4. Continuous Debounced URI Synchronization (active project, bundle, part, line, view)
  useEffect(() => {
    if (!uriReadyForWriteRef.current) return;
    if (!params.activeProject) return;

    const handle = window.setTimeout(() => {
      const cur = pRef.current;
      const proj = cur.activeProject;
      if (!proj) return;
      syncWorkspaceUriParams({
        sessionId: getCurrentSessionId(),
        projectId: proj.id,
        bundleId: proj.bundle_id || null,
        partNumber: proj.part_number || 1,
        lineNumber: cur.currentLine > 0 ? cur.currentLine : null,
        fileName: proj.part_file_name || proj.name || null,
        view: cur.workspaceView || 'workbench',
      });
    }, 250);

    return () => window.clearTimeout(handle);
  }, [
    params.activeProject?.id,
    params.activeProject?.bundle_id,
    params.activeProject?.part_number,
    params.activeProject?.part_file_name,
    params.currentLine,
    params.workspaceView,
    pRef,
  ]);

  return {
    initialUriTarget: initialUriRef.current,
    resumePrompt,
    isResolvingResumeAction,
    resumeStatusBanner,
    dismissResumeStatusBanner: () => setResumeStatusBanner(null),
    handleConfirmSwitchToDesktop,
    handleKeepUriProjectOnly,
    unloadPrompt,
    deferredViteReload,
    dismissDeferredViteReload: () => setDeferredViteReload(null),
    requestSafeReload,
    handleStayOnPage,
    handleConfirmUnload,
  };
}
