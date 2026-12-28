import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  Check,
  ExternalLink,
  FolderKanban,
  FolderX,
  Layers,
  Plus,
  Square,
  Trash2,
  X,
} from 'lucide-react';
import {
  getCurrentSessionId,
  openSessionInNewWindow,
  SESSION_CHANGED_EVENT,
  setCurrentSessionId,
  type SessionProjectSummary,
  type SessionSummary,
} from '../../utils/sessionClient';

export interface SessionManagerPopoverProps {
  apiBase: string;
  onSessionSwitched?: (sessionId: string) => void;
  onSessionDataCleared?: (opts?: { deletedAllSessions?: boolean; sessionId?: string }) => void;
  onSelectStageProject?: (sessionId: string, project: SessionProjectSummary) => Promise<void> | void;
}

function formatStageLabel(rawName?: string | null, isDefault?: boolean, fallbackId?: string): string {
  const trimmed = (rawName || '').trim();
  if (isDefault || /^primary(\s+session)?$/i.test(trimmed)) return 'Capture';
  if (/^session\s+(\d+)$/i.test(trimmed)) return trimmed.replace(/^session\s+/i, 'Stage ');
  return trimmed || (fallbackId ? fallbackId.slice(0, 10) : 'Stage');
}

export const SessionManagerPopover: React.FC<SessionManagerPopoverProps> = ({
  apiBase,
  onSessionSwitched,
  onSessionDataCleared,
  onSelectStageProject,
}) => {
  const [open, setOpen] = useState(false);
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [currentSessionId, setCurrentSessionIdState] = useState<string>(() => getCurrentSessionId());
  const [busySessionId, setBusySessionId] = useState<string | null>(null);
  const [isCreating, setIsCreating] = useState(false);
  const [confirmDeleteAll, setConfirmDeleteAll] = useState(false);
  const [isDeletingAll, setIsDeletingAll] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const isFetchingSessionsRef = useRef<boolean>(false);
  const openRef = useRef<boolean>(open);
  const anyRunningRef = useRef<boolean>(false);
  useEffect(() => {
    openRef.current = open;
  }, [open]);
  useEffect(() => {
    anyRunningRef.current = sessions.some((s) => s.is_any_dag_running);
  }, [sessions]);

  const fetchSessions = useCallback(async () => {
    if (isFetchingSessionsRef.current) return;
    isFetchingSessionsRef.current = true;
    try {
      const res = await fetch(`${apiBase}/api/sessions`);
      if (!res.ok) return;
      const data = await res.json();
      if (Array.isArray(data?.sessions)) {
        setSessions(data.sessions);
      }
      if (typeof data?.current_session_id === 'string' && data.current_session_id) {
        setCurrentSessionIdState(data.current_session_id);
      }
    } catch {} finally {
      isFetchingSessionsRef.current = false;
    }
  }, [apiBase]);

  useEffect(() => {
    void fetchSessions();
    let pollTick = 0;
    const timer = window.setInterval(() => {
      if (document.visibilityState !== 'visible') return;
      pollTick += 1;
      // Poll every 4s while popover is open or a pipeline is active; calm 12s cadence when collapsed & idle
      if (!openRef.current && !anyRunningRef.current && pollTick % 3 !== 0) return;
      void fetchSessions();
    }, 4000);

    const onWsSessionsUpdated = (ev: Event) => {
      const detail = (ev as CustomEvent)?.detail;
      if (Array.isArray(detail?.sessions)) {
        setSessions(detail.sessions);
      } else {
        void fetchSessions();
      }
    };
    const onSessionChanged = (ev: Event) => {
      const sid = (ev as CustomEvent)?.detail?.sessionId || getCurrentSessionId();
      setCurrentSessionIdState(sid);
      void fetchSessions();
    };

    let progressRefreshTimer: number | null = null;
    const onProgressRefresh = () => {
      if (progressRefreshTimer !== null) return;
      progressRefreshTimer = window.setTimeout(() => {
        progressRefreshTimer = null;
        void fetchSessions();
      }, 650);
    };

    window.addEventListener('rehydrate:sessions-updated', onWsSessionsUpdated);
    window.addEventListener('rehydrate:hierarchy-progress-refresh', onProgressRefresh);
    window.addEventListener(SESSION_CHANGED_EVENT, onSessionChanged);
    return () => {
      window.clearInterval(timer);
      if (progressRefreshTimer !== null) window.clearTimeout(progressRefreshTimer);
      window.removeEventListener('rehydrate:sessions-updated', onWsSessionsUpdated);
      window.removeEventListener('rehydrate:hierarchy-progress-refresh', onProgressRefresh);
      window.removeEventListener(SESSION_CHANGED_EVENT, onSessionChanged);
    };
  }, [fetchSessions]);

  useEffect(() => {
    if (!open) {
      setConfirmDeleteAll(false);
      return;
    }
    void fetchSessions();
    const onDocClick = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
        setConfirmDeleteAll(false);
      }
    };
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false);
        setConfirmDeleteAll(false);
      }
    };
    document.addEventListener('mousedown', onDocClick);
    document.addEventListener('keydown', onEsc);
    return () => {
      document.removeEventListener('mousedown', onDocClick);
      document.removeEventListener('keydown', onEsc);
    };
  }, [open, fetchSessions]);

  const currentSession = sessions.find((s) => s.session_id === currentSessionId) || null;
  const anySessionRunning = sessions.some((s) => s.is_any_dag_running);

  const handleSwitchSession = (sid: string) => {
    if (!sid || sid === currentSessionId) {
      setOpen(false);
      return;
    }
    setCurrentSessionId(sid);
    setCurrentSessionIdState(sid);
    setOpen(false);
    onSessionSwitched?.(sid);
  };

  const handleCreateSession = async (openNewTab: boolean) => {
    setIsCreating(true);
    try {
      const res = await fetch(`${apiBase}/api/sessions`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      });
      if (res.ok) {
        const data = await res.json();
        const created: SessionSummary | undefined = data?.session;
        if (Array.isArray(data?.sessions)) setSessions(data.sessions);
        if (created?.session_id) {
          if (openNewTab) {
            openSessionInNewWindow(created.session_id);
          } else {
            handleSwitchSession(created.session_id);
          }
        }
      }
    } finally {
      setIsCreating(false);
    }
  };

  const handleStopSession = async (sid: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setBusySessionId(sid);
    try {
      const res = await fetch(`${apiBase}/api/sessions/${encodeURIComponent(sid)}/stop`, {
        method: 'POST',
      });
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data?.sessions)) setSessions(data.sessions);
      }
    } finally {
      setBusySessionId(null);
    }
  };

  const handleClearSessionProjects = async (sid: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setBusySessionId(sid);
    try {
      const res = await fetch(`${apiBase}/api/sessions/${encodeURIComponent(sid)}/projects`, {
        method: 'DELETE',
      });
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data?.sessions)) setSessions(data.sessions);
        onSessionDataCleared?.({ deletedAllSessions: false, sessionId: sid });
        if (sid === currentSessionId) {
          onSessionSwitched?.(sid);
        }
      }
    } finally {
      setBusySessionId(null);
    }
  };

  const handleDeleteAllSessions = async (e: React.MouseEvent) => {
    e.stopPropagation();
    if (!confirmDeleteAll) {
      setConfirmDeleteAll(true);
      return;
    }
    setIsDeletingAll(true);
    try {
      const res = await fetch(`${apiBase}/api/sessions`, {
        method: 'DELETE',
      });
      if (res.ok) {
        const data = await res.json();
        const remaining: SessionSummary[] = Array.isArray(data?.sessions) ? data.sessions : [];
        setSessions(remaining);
        setConfirmDeleteAll(false);
        const nextSid = remaining[0]?.session_id || 'default';
        setCurrentSessionId(nextSid);
        setCurrentSessionIdState(nextSid);
        onSessionDataCleared?.({ deletedAllSessions: true, sessionId: nextSid });
        onSessionSwitched?.(nextSid);
      }
    } finally {
      setIsDeletingAll(false);
    }
  };

  const handleSelectSessionProject = async (sid: string, proj: SessionProjectSummary, e: React.MouseEvent) => {
    e.stopPropagation();
    if (onSelectStageProject) {
      setOpen(false);
      await onSelectStageProject(sid, proj);
      return;
    }
    if (sid !== currentSessionId) {
      setCurrentSessionId(sid);
      setCurrentSessionIdState(sid);
    }
    try {
      await fetch(`${apiBase}/api/projects/${encodeURIComponent(proj.project_id)}/activate`, {
        method: 'POST',
      });
    } catch {}
    setOpen(false);
    onSessionSwitched?.(sid);
  };

  const handleTerminateSession = async (sid: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setBusySessionId(sid);
    try {
      const res = await fetch(`${apiBase}/api/sessions/${encodeURIComponent(sid)}`, {
        method: 'DELETE',
      });
      if (res.ok) {
        const data = await res.json();
        const remaining: SessionSummary[] = Array.isArray(data?.sessions) ? data.sessions : [];
        setSessions(remaining);
        onSessionDataCleared?.({ deletedAllSessions: false, sessionId: sid });
        if (sid === currentSessionId) {
          const fallback = remaining.find((s) => s.session_id !== sid) || remaining[0];
          if (fallback?.session_id && fallback.session_id !== sid) {
            setCurrentSessionId(fallback.session_id);
            setCurrentSessionIdState(fallback.session_id);
            onSessionSwitched?.(fallback.session_id);
          } else {
            // Recreate a fresh session cleanly
            const newRes = await fetch(`${apiBase}/api/sessions`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({}),
            });
            if (newRes.ok) {
              const nd = await newRes.json();
              if (nd?.session?.session_id) {
                setCurrentSessionId(nd.session.session_id);
                setCurrentSessionIdState(nd.session.session_id);
                onSessionSwitched?.(nd.session.session_id);
              }
            }
          }
        }
      }
    } finally {
      setBusySessionId(null);
    }
  };

  return (
    <div ref={containerRef} className="session-manager-anchor" style={{ position: 'relative', display: 'inline-flex', alignItems: 'center' }}>
      <button
        type="button"
        className={`device-target-pill session-manager-pill ${open ? 'active' : ''}`}
        data-testid="session-manager-btn"
        onClick={() => setOpen((p) => !p)}
        title={`${formatStageLabel(currentSession?.name, currentSession?.is_default, currentSessionId)} (${sessions.length || 1} active)\n${currentSession?.description || 'Capture'}`}
      >
        <span
          style={{
            width: '7px',
            height: '7px',
            borderRadius: '50%',
            background: anySessionRunning ? '#f59e0b' : '#34d399',
            boxShadow: anySessionRunning ? '0 0 6px #f59e0b' : 'none',
          }}
        />
        <Layers size={12} color="#a78bfa" />
        <span className="session-pill-name" style={{ maxWidth: '108px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {formatStageLabel(currentSession?.name, currentSession?.is_default, currentSessionId)}
        </span>
        {currentSession?.short_description && (currentSession.bundles_count ?? 0) > 0 && (
          <span
            className="session-pill-desc"
            data-testid="session-pill-dynamic-desc"
            title={currentSession.description}
          >
            {Math.round(Number(currentSession.overall_completion_pct ?? 0))}%
          </span>
        )}
        <span className="ui-pill" style={{ fontSize: '9px', padding: '0 5px', background: 'rgba(167, 139, 250, 0.16)', color: '#c4b5fd' }}>
          {sessions.length || 1}
        </span>
      </button>

      {open && (
        <div
          className="session-manager-popover"
          data-testid="session-manager-popover"
          role="dialog"
          aria-label="Active Rehydrate Stages"
        >
          <div className="session-popover-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <Layers size={13} color="#a78bfa" />
              <span style={{ fontWeight: 700, fontSize: '12px' }}>Active Stages ({sessions.length})</span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
              <button
                type="button"
                className="session-action-btn primary"
                data-testid="new-session-btn"
                disabled={isCreating}
                onClick={() => void handleCreateSession(false)}
                title="Create a new isolated stage and switch this window to it"
              >
                <Plus size={11} />
                <span>New</span>
              </button>
              <button
                type="button"
                className="session-action-btn cyan"
                data-testid="new-session-window-btn"
                disabled={isCreating}
                onClick={() => void handleCreateSession(true)}
                title="Create a new isolated stage and open it in a separate browser window"
              >
                <ExternalLink size={11} />
                <span>New Window</span>
              </button>
              <button
                type="button"
                className={`session-action-btn danger ${confirmDeleteAll ? 'armed' : ''}`}
                data-testid="delete-all-sessions-btn"
                disabled={isDeletingAll}
                onClick={(e) => void handleDeleteAllSessions(e)}
                title="Delete all stages and clear all backend projects, maps, dynamic DBs, and persisted workflow telemetry"
              >
                <Trash2 size={10} />
                <span>{isDeletingAll ? 'Clearing...' : confirmDeleteAll ? 'Confirm All?' : 'Delete All'}</span>
              </button>
              {confirmDeleteAll && (
                <button
                  type="button"
                  className="session-action-btn"
                  data-testid="cancel-delete-all-sessions-btn"
                  onClick={(e) => { e.stopPropagation(); setConfirmDeleteAll(false); }}
                  title="Cancel deleting all stages"
                >
                  Cancel
                </button>
              )}
              <button
                type="button"
                className="session-icon-close-btn"
                onClick={() => setOpen(false)}
                aria-label="Close stage manager"
              >
                <X size={13} />
              </button>
            </div>
          </div>

          <div className="session-popover-list">
            {(() => {
              // Enforce strict UI single-capturing designation fallback if mock/legacy backend omits stage_role
              const explicitCapSid = sessions.find((item) => item.stage_role === 'capturing')?.session_id;
              const fallbackCapSid = explicitCapSid
                || sessions.find((item) => item.capture_loop_running || item.p0_running || item.auto_pipeline_running || item.is_any_dag_running)?.session_id
                || sessions.find((item) => item.is_default)?.session_id
                || sessions[0]?.session_id
                || null;

              return sessions.map((s) => {
                const isCur = s.session_id === currentSessionId;
                const isBusy = busySessionId === s.session_id;
                const stageRole: 'capturing' | 'analyzing' =
                  s.stage_role || (s.session_id === fallbackCapSid ? 'capturing' : 'analyzing');
                const stageCapturingPid =
                  stageRole === 'capturing'
                    ? (s.capturing_project_id || s.active_project_id || s.projects_summary?.find((p) => p.is_active)?.project_id || s.projects_summary?.[0]?.project_id || null)
                    : null;

                return (
                <div
                  key={s.session_id}
                  className={`session-row-card ${isCur ? 'current' : ''} role-${stageRole}`}
                  data-testid={`session-row-${s.session_id}`}
                  data-current={isCur ? 'true' : 'false'}
                  data-stage-role={stageRole}
                  onClick={() => handleSwitchSession(s.session_id)}
                >
                  <div className="session-row-top">
                    <div className="session-row-identity">
                      <span className={`session-status-dot ${s.is_any_dag_running ? 'running' : 'idle'}`} />
                      <span className="session-row-name" title={s.session_id}>{formatStageLabel(s.name, s.is_default, s.session_id)}</span>
                      {stageRole === 'capturing' ? (
                        <span
                          className={`session-tag role-capturing ${s.is_any_dag_running ? 'live' : ''}`}
                          data-testid="stage-role-badge-capturing"
                          title="Single designated Capturing stage (owns device & live capture DAG)"
                        >
                          Capturing
                        </span>
                      ) : (
                        <span
                          className="session-tag role-analyzing"
                          data-testid="stage-role-badge-analyzing"
                          title="Analyzing stage — browse and analyze projects safely without interrupting capture"
                        >
                          Analyzing
                        </span>
                      )}
                      {isCur && (
                        <span className="session-tag current">
                          <Check size={9} /> Current
                        </span>
                      )}
                    </div>
                    <div className="session-row-actions" onClick={(e) => e.stopPropagation()}>
                      {!isCur && (
                        <button
                          type="button"
                          className="session-mini-btn"
                          data-testid={`switch-session-btn-${s.session_id}`}
                          onClick={() => handleSwitchSession(s.session_id)}
                          title="Switch this window to this stage"
                        >
                          Switch
                        </button>
                      )}
                      <button
                        type="button"
                        className="session-mini-btn"
                        data-testid={`open-window-session-btn-${s.session_id}`}
                        onClick={() => openSessionInNewWindow(s.session_id)}
                        title="Open this stage in a new browser window"
                      >
                        <ExternalLink size={10} />
                      </button>
                      {s.is_any_dag_running && (
                        <button
                          type="button"
                          className="session-mini-btn warn"
                          data-testid={`stop-session-btn-${s.session_id}`}
                          disabled={isBusy}
                          onClick={(e) => void handleStopSession(s.session_id, e)}
                          title="Stop all running DAG groups in this stage"
                        >
                          <Square size={9} fill="currentColor" />
                          <span>Stop</span>
                        </button>
                      )}
                      {((s.projects_summary?.length ?? 0) > 0 || (s.projects_count ?? 0) > 0) && (
                        <button
                          type="button"
                          className="session-mini-btn warn"
                          data-testid={`clear-session-projects-btn-${s.session_id}`}
                          disabled={isBusy}
                          onClick={(e) => void handleClearSessionProjects(s.session_id, e)}
                          title="Delete all projects and project database content for this stage"
                        >
                          <FolderX size={10} />
                          <span>Clear Projects</span>
                        </button>
                      )}
                      <button
                        type="button"
                        className="session-mini-btn danger"
                        data-testid={`terminate-session-btn-${s.session_id}`}
                        disabled={isBusy}
                        onClick={(e) => void handleTerminateSession(s.session_id, e)}
                        title={s.is_default ? 'Stop all tasks, clear all projects & workflow telemetry, and reset Capture stage' : 'Terminate stage and delete all its projects, maps, files, dynamic DB, and telemetry'}
                      >
                        <Trash2 size={10} />
                      </button>
                    </div>
                  </div>

                  {/* Dynamic Stage Description (Projects & Live Progress) */}
                  {s.description && (
                    <div
                      className="session-row-description"
                      data-testid={`session-description-${s.session_id}`}
                      title={s.description}
                    >
                      {s.description}
                    </div>
                  )}

                  <div className="session-row-meta">
                    <span className="session-meta-item" title="Stage ID">{s.session_id}</span>
                    {s.db_name && (
                      <span
                        className={`session-db-badge ${s.db_backend === 'postgres' ? 'pg' : 'sqlite'}`}
                        data-testid={`session-db-badge-${s.session_id}`}
                        title={`Dynamic Stage Database (${(s.db_backend || 'sqlite').toUpperCase()}): ${s.db_name}`}
                      >
                        {(s.db_backend === 'postgres' ? 'PG' : 'DB')}·{s.db_name.replace(/^(?:rehydrate|small_fling)_sess_/, '')}
                      </span>
                    )}
                    {s.active_project_name && (
                      <span className="session-meta-item project" title={s.active_project_name}>
                        {s.active_project_name}
                      </span>
                    )}
                    <span className="session-meta-item">
                      {s.device_model === 'pixel_10' ? 'Pixel 10' : 'Pixel 8'}
                    </span>
                    {s.ws_connections > 0 && (
                      <span className="session-meta-item">{s.ws_connections} tab{s.ws_connections === 1 ? '' : 's'}</span>
                    )}
                    {s.running_group_codes.length > 0 && (
                      <span className="session-running-badges">
                        {s.running_group_codes.map((code) => (
                          <span key={code} className="session-dag-badge">{code}</span>
                        ))}
                      </span>
                    )}
                  </div>

                  {((s.projects_count ?? 0) > 0 || (s.bundles_count ?? 0) > 0) && (
                    <div className="session-phase-mini-strip" data-testid={`session-phases-${s.session_id}`}>
                      <span className="session-phase-chip cap">Cap {Math.round(Number(s.capture_pct ?? 0))}%</span>
                      <span className="session-phase-chip ocr">OCR {Math.round(Number(s.ocr_pct ?? 0))}%</span>
                      <span className="session-phase-chip sbx">SBX {Math.round(Number(s.sandbox_pct ?? 0))}%</span>
                    </div>
                  )}

                  {/* Per-session Projects & Completion Percentage Summary */}
                  <div
                    className="session-projects-summary-box"
                    data-testid={`session-projects-summary-${s.session_id}`}
                    onClick={(e) => e.stopPropagation()}
                  >
                    {Array.isArray(s.projects_summary) && s.projects_summary.length > 0 ? (
                      <>
                        <div className="session-projects-summary-hdr">
                          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
                            <FolderKanban size={10} color="#a78bfa" />
                            <span>
                              {s.projects_summary.length} project{s.projects_summary.length === 1 ? '' : 's'}
                            </span>
                          </span>
                          <span className="session-projects-avg-pill" data-testid={`session-overall-pct-${s.session_id}`}>
                            {Math.round(Number(s.overall_completion_pct ?? 0))}% avg
                          </span>
                        </div>
                        <div className="session-projects-summary-list">
                          {s.projects_summary.map((proj) => {
                            const pct = Math.max(0, Math.min(100, Math.round(Number(proj.completion_pct ?? 0))));
                            const tone = pct >= 99 ? 'done' : pct > 0 ? 'progress' : 'idle';
                            const projRole: 'capturing' | 'analyzing' =
                              proj.project_role || (stageRole === 'capturing' && stageCapturingPid && proj.project_id === stageCapturingPid ? 'capturing' : 'analyzing');
                            return (
                              <button
                                key={proj.project_id}
                                type="button"
                                className={`session-project-pct-row ${proj.is_active ? 'active' : ''} role-${projRole}`}
                                data-testid={`session-project-item-${proj.project_id}`}
                                data-project-role={projRole}
                                onClick={(e) => void handleSelectSessionProject(s.session_id, proj, e)}
                                title={`${proj.name} • Role: ${projRole === 'capturing' ? 'Capturing' : 'Analyzing'} • Overall: ${pct}% (Capture: ${Math.round(Number(proj.capture_pct ?? 0))}% · OCR: ${Math.round(Number(proj.ocr_pct ?? 0))}% · Sandbox: ${Math.round(Number(proj.sandbox_pct ?? 0))}%)`}
                              >
                                <span className="session-project-pct-name">{proj.name}</span>
                                <span
                                  className={`session-project-role-pill ${projRole}`}
                                  data-testid={`stage-project-role-${projRole}`}
                                >
                                  {projRole === 'capturing' ? 'Capturing' : 'Analyzing'}
                                </span>
                                <span className="session-project-pct-bar-wrap">
                                  <span className={`session-project-pct-bar ${tone}`} style={{ width: `${pct}%` }} />
                                </span>
                                <span
                                  className={`session-project-pct-val ${tone}`}
                                  data-testid={`session-project-pct-${proj.project_id}`}
                                >
                                  {pct}%
                                </span>
                              </button>
                            );
                          })}
                        </div>
                      </>
                    ) : (
                      <div className="session-projects-empty">No projects in this stage</div>
                    )}
                  </div>
                </div>
                );
              });
            })()}
          </div>
        </div>
      )}
    </div>
  );
};
