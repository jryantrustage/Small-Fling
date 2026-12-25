import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  Check,
  ExternalLink,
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
  type SessionSummary,
} from '../../utils/sessionClient';

export interface SessionManagerPopoverProps {
  apiBase: string;
  onSessionSwitched?: (sessionId: string) => void;
}

export const SessionManagerPopover: React.FC<SessionManagerPopoverProps> = ({
  apiBase,
  onSessionSwitched,
}) => {
  const [open, setOpen] = useState(false);
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [currentSessionId, setCurrentSessionIdState] = useState<string>(() => getCurrentSessionId());
  const [busySessionId, setBusySessionId] = useState<string | null>(null);
  const [isCreating, setIsCreating] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);

  const fetchSessions = useCallback(async () => {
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
    } catch {}
  }, [apiBase]);

  useEffect(() => {
    void fetchSessions();
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') {
        void fetchSessions();
      }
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

    window.addEventListener('small-fling:sessions-updated', onWsSessionsUpdated);
    window.addEventListener(SESSION_CHANGED_EVENT, onSessionChanged);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener('small-fling:sessions-updated', onWsSessionsUpdated);
      window.removeEventListener(SESSION_CHANGED_EVENT, onSessionChanged);
    };
  }, [fetchSessions]);

  useEffect(() => {
    if (!open) return;
    void fetchSessions();
    const onDocClick = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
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
        title={`Active Sessions (${sessions.length || 1}) • Current: ${currentSession?.name || currentSessionId}`}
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
        <span className="session-pill-name" style={{ maxWidth: '92px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {currentSession?.name || currentSessionId.slice(0, 10)}
        </span>
        <span className="ui-pill" style={{ fontSize: '9px', padding: '0 5px', background: 'rgba(167, 139, 250, 0.16)', color: '#c4b5fd' }}>
          {sessions.length || 1}
        </span>
      </button>

      {open && (
        <div
          className="session-manager-popover"
          data-testid="session-manager-popover"
          role="dialog"
          aria-label="Active Small-Fling Sessions"
        >
          <div className="session-popover-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <Layers size={13} color="#a78bfa" />
              <span style={{ fontWeight: 700, fontSize: '12px' }}>Active Sessions ({sessions.length})</span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '5px' }}>
              <button
                type="button"
                className="session-action-btn primary"
                data-testid="new-session-btn"
                disabled={isCreating}
                onClick={() => void handleCreateSession(false)}
                title="Create a new isolated session and switch this window to it"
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
                title="Create a new isolated session and open it in a separate browser window"
              >
                <ExternalLink size={11} />
                <span>New Window</span>
              </button>
              <button
                type="button"
                className="session-icon-close-btn"
                onClick={() => setOpen(false)}
                aria-label="Close session manager"
              >
                <X size={13} />
              </button>
            </div>
          </div>

          <div className="session-popover-list">
            {sessions.map((s) => {
              const isCur = s.session_id === currentSessionId;
              const isBusy = busySessionId === s.session_id;
              return (
                <div
                  key={s.session_id}
                  className={`session-row-card ${isCur ? 'current' : ''}`}
                  data-testid={`session-row-${s.session_id}`}
                  data-current={isCur ? 'true' : 'false'}
                  onClick={() => handleSwitchSession(s.session_id)}
                >
                  <div className="session-row-top">
                    <div className="session-row-identity">
                      <span className={`session-status-dot ${s.is_any_dag_running ? 'running' : 'idle'}`} />
                      <span className="session-row-name" title={s.session_id}>{s.name}</span>
                      {isCur && (
                        <span className="session-tag current">
                          <Check size={9} /> Current
                        </span>
                      )}
                      {s.is_default && <span className="session-tag muted">Primary</span>}
                    </div>
                    <div className="session-row-actions" onClick={(e) => e.stopPropagation()}>
                      {!isCur && (
                        <button
                          type="button"
                          className="session-mini-btn"
                          data-testid={`switch-session-btn-${s.session_id}`}
                          onClick={() => handleSwitchSession(s.session_id)}
                          title="Switch this window to this session"
                        >
                          Switch
                        </button>
                      )}
                      <button
                        type="button"
                        className="session-mini-btn"
                        data-testid={`open-window-session-btn-${s.session_id}`}
                        onClick={() => openSessionInNewWindow(s.session_id)}
                        title="Open this session in a new browser window"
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
                          title="Stop all running DAG groups in this session"
                        >
                          <Square size={9} fill="currentColor" />
                          <span>Stop</span>
                        </button>
                      )}
                      <button
                        type="button"
                        className="session-mini-btn danger"
                        data-testid={`terminate-session-btn-${s.session_id}`}
                        disabled={isBusy}
                        onClick={(e) => void handleTerminateSession(s.session_id, e)}
                        title={s.is_default ? 'Stop all tasks and reset Primary session' : 'Terminate session and stop all its processes'}
                      >
                        <Trash2 size={10} />
                      </button>
                    </div>
                  </div>

                  <div className="session-row-meta">
                    <span className="session-meta-item" title="Session ID">{s.session_id}</span>
                    {s.db_name && (
                      <span
                        className={`session-db-badge ${s.db_backend === 'postgres' ? 'pg' : 'sqlite'}`}
                        data-testid={`session-db-badge-${s.session_id}`}
                        title={`Dynamic Session Database (${(s.db_backend || 'sqlite').toUpperCase()}): ${s.db_name}`}
                      >
                        {(s.db_backend === 'postgres' ? 'PG' : 'DB')}·{s.db_name.replace(/^small_fling_sess_/, '')}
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
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
