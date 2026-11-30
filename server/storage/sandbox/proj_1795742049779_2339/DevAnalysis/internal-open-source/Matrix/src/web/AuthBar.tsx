import React, { useCallback, useEffect, useRef, useState } from 'react';
import type { FigmaStatus } from '../figma-service.js';

const ACTIVITY_EVENTS = ['mousemove', 'mousedown', 'keydown', 'scroll', 'touchstart'] as const;
const DEFAULT_SESSION_TIMEOUT_MS = 5 * 60_000;
const LOW_TIME_WARNING_MS = 30_000;
const AUTH_SESSION_STORAGE_KEY = 'matrix-auth-session';

interface EntraDetails {
  user?: string | { name?: string; username?: string; email?: string; id?: string; homeAccountId?: string };
  scopes?: string[];
  expiresOn?: string | number;
}

function entraDetails(body: Record<string, unknown>): EntraDetails {
  const details: EntraDetails = {};
  if (typeof body.user === 'string') details.user = body.user;
  else if (body.user && typeof body.user === 'object' && !Array.isArray(body.user)) {
    const user = body.user as Record<string, unknown>;
    details.user = Object.fromEntries(['name', 'username', 'email', 'id', 'homeAccountId']
      .filter(key => typeof user[key] === 'string').map(key => [key, user[key]]));
  }
  if (Array.isArray(body.scopes) && body.scopes.every(scope => typeof scope === 'string')) details.scopes = body.scopes;
  if (typeof body.expiresOn === 'string' || (typeof body.expiresOn === 'number' && Number.isFinite(body.expiresOn))) {
    details.expiresOn = body.expiresOn;
  }
  return details;
}

/** Top-right login control: signs in via the backend's Entra ID interactive flow (POST /api/auth/login),
 * then starts an inactivity timer (duration from /api/auth/config, backed by AUTH_SESSION_TIMEOUT_MINUTES
 * in .env). Any mouse/keyboard/scroll activity resets the timer; if it ever reaches zero the session is
 * logged out and - since this app normally runs in an Edge/Chrome "app mode" window with no other tabs -
 * the window itself is closed. */
export const AuthBar: React.FC = () => {
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [entra, setEntra] = useState<EntraDetails>({});
  const entraRef = useRef<EntraDetails>({});
  const [signingIn, setSigningIn] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [remainingMs, setRemainingMs] = useState<number | null>(null);
  const [panelOpen, setPanelOpen] = useState(false);
  const [figma, setFigma] = useState<FigmaStatus | null>(null);
  const [figmaBusy, setFigmaBusy] = useState(false);
  const [figmaError, setFigmaError] = useState<string | null>(null);
  const sessionTimeoutMs = useRef(DEFAULT_SESSION_TIMEOUT_MS);
  const expiresAtRef = useRef<number | null>(null);
  const updateEntra = useCallback((details: EntraDetails) => {
    entraRef.current = { ...entraRef.current, ...details };
    setEntra(entraRef.current);
    try {
      const saved = sessionStorage.getItem(AUTH_SESSION_STORAGE_KEY);
      if (saved) sessionStorage.setItem(AUTH_SESSION_STORAGE_KEY, JSON.stringify({ ...JSON.parse(saved), ...entraRef.current }));
    } catch { /* Metadata cannot prevent login or timer updates. */ }
  }, []);

  const refreshFigma = useCallback(async () => {
    setFigmaBusy(true);
    setFigmaError(null);
    try {
      const response = await fetch('/auth/figma/status', { cache: 'no-store' });
      const body = await response.json();
      if (!response.ok) throw new Error(body.error ?? 'Figma status is unavailable.');
      setFigma(body);
    } catch (err) {
      setFigmaError(err instanceof Error ? err.message : 'Figma status is unavailable.');
    } finally { setFigmaBusy(false); }
  }, []);

  useEffect(() => {
    if (!panelOpen) return;
    void refreshFigma();
    const interval = setInterval(() => { void refreshFigma(); }, 30_000);
    const focus = () => { void refreshFigma(); };
    const escape = (event: KeyboardEvent) => { if (event.key === 'Escape') setPanelOpen(false); };
    window.addEventListener('focus', focus);
    window.addEventListener('keydown', escape);
    return () => {
      window.removeEventListener('focus', focus);
      window.removeEventListener('keydown', escape);
      clearInterval(interval);
    };
  }, [panelOpen, refreshFigma]);

  const disconnectFigma = async () => {
    setFigmaBusy(true);
    setFigmaError(null);
    try {
      const response = await fetch('/auth/figma/logout', { method: 'POST' });
      if (!response.ok) {
        const body = await response.json();
        throw new Error(body.error ?? 'Figma disconnect failed.');
      }
      await refreshFigma();
    } catch (err) {
      setFigmaError(err instanceof Error ? err.message : 'Figma disconnect failed.');
    } finally { setFigmaBusy(false); }
  };

  useEffect(() => {
    try {
      const saved = sessionStorage.getItem(AUTH_SESSION_STORAGE_KEY);
      if (!saved) return;
      const session = JSON.parse(saved) as { accessToken?: string; expiresAt?: number };
      if (!session.accessToken || typeof session.expiresAt !== 'number' || session.expiresAt <= Date.now()) {
        sessionStorage.removeItem(AUTH_SESSION_STORAGE_KEY);
        return;
      }
      setAccessToken(session.accessToken);
      updateEntra(entraDetails(session));
      expiresAtRef.current = session.expiresAt;
      setRemainingMs(session.expiresAt - Date.now());
    } catch {
      sessionStorage.removeItem(AUTH_SESSION_STORAGE_KEY);
    }
  }, [updateEntra]);

  useEffect(() => {
    fetch('/api/auth/config')
      .then((res) => res.json())
      .then((body) => {
        if (typeof body.sessionTimeoutMs === 'number') sessionTimeoutMs.current = body.sessionTimeoutMs;
        updateEntra(entraDetails(body));
      })
      .catch((error) => setError(error instanceof Error ? error.message : 'Authentication status is unavailable.'));
  }, [updateEntra]);

  const logout = useCallback((closeWindow: boolean) => {
    setAccessToken(null);
    entraRef.current = {};
    setEntra({});
    setRemainingMs(null);
    expiresAtRef.current = null;
    sessionStorage.removeItem(AUTH_SESSION_STORAGE_KEY);
    void fetch('/api/auth/logout', { method: 'POST', keepalive: true })
      .then((response) => { if (!response.ok) throw new Error('Server sign-out failed.'); })
      .catch((error) => setError(error instanceof Error ? error.message : 'Server sign-out failed.'));
    if (closeWindow) {
      // Works when the page is running in Edge/Chrome --app mode (the browser-launcher's default);
      // ordinary tabs opened by the user (not by script) may block this per browser security rules.
      window.close();
    }
  }, []);

  const resetTimer = useCallback(() => {
    if (!expiresAtRef.current) return;
    expiresAtRef.current = Date.now() + sessionTimeoutMs.current;
    if (accessToken) {
      sessionStorage.setItem(AUTH_SESSION_STORAGE_KEY, JSON.stringify({ accessToken, expiresAt: expiresAtRef.current, ...entraRef.current }));
    }
  }, [accessToken]);

  useEffect(() => {
    if (!accessToken) return;
    for (const eventName of ACTIVITY_EVENTS) window.addEventListener(eventName, resetTimer);
    return () => { for (const eventName of ACTIVITY_EVENTS) window.removeEventListener(eventName, resetTimer); };
  }, [accessToken, resetTimer]);

  useEffect(() => {
    if (!accessToken) return;
    const interval = setInterval(() => {
      if (!expiresAtRef.current) return;
      const remaining = expiresAtRef.current - Date.now();
      if (remaining <= 0) {
        logout(true);
        return;
      }
      setRemainingMs(remaining);
    }, 1000);
    return () => clearInterval(interval);
  }, [accessToken, logout]);

  const login = async () => {
    setSigningIn(true);
    setError(null);
    try {
      const response = await fetch('/api/auth/login', { method: 'POST' });
      const body = await response.json();
      if (!response.ok) throw new Error(body.error ?? `Sign-in failed with status ${response.status}`);
      setAccessToken(body.accessToken);
      entraRef.current = entraDetails(body);
      setEntra(entraRef.current);
      expiresAtRef.current = Date.now() + sessionTimeoutMs.current;
      sessionStorage.setItem(AUTH_SESSION_STORAGE_KEY, JSON.stringify({ accessToken: body.accessToken, expiresAt: expiresAtRef.current, ...entraRef.current }));
      setRemainingMs(sessionTimeoutMs.current);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSigningIn(false);
    }
  };

  const seconds = Math.max(0, Math.ceil((remainingMs ?? 0) / 1000));
  const minutes = Math.floor(seconds / 60);
  const secs = seconds % 60;
  const low = (remainingMs ?? 0) <= LOW_TIME_WARNING_MS;
  const entraUser = typeof entra.user === 'string' ? entra.user
    : entra.user?.name ?? entra.user?.username ?? entra.user?.email ?? entra.user?.id ?? entra.user?.homeAccountId;
  const tokenExpiry = entra.expiresOn === undefined ? null : new Date(entra.expiresOn);

  return (
    <div className="auth-bar" style={{ position: 'relative' }}>
      {accessToken && <>
        <span className={`auth-bar-timer ${low ? 'auth-bar-timer-low' : ''}`}>
          Session expires in {minutes}:{secs.toString().padStart(2, '0')}
        </span>
        <button className="btn-secondary" onClick={() => logout(false)} data-tour-id='AuthBar:AuthBar:button:sign-out'>Sign Out</button>
      </>}
      <button className="btn-primary" aria-expanded={panelOpen} aria-controls="matrix-auth-panel" onClick={() => setPanelOpen(open => !open)} data-tour-id='AuthBar:AuthBar:button:sign-on'>Sign On</button>
      {panelOpen && (
        <section id="matrix-auth-panel" role="dialog" aria-label="Authentication"
          className="authentication-panel">
          <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <h2 style={{ margin: '0 0 16px' }}>Authentication</h2>
            <button className="btn-secondary" onClick={() => setPanelOpen(false)} aria-label="Close authentication" data-tour-id='AuthBar:AuthBar:button:close-authentication'>Close</button>
          </header>
          <div className="authentication-providers">
            <section aria-label="Azure Entra ID" className="authentication-provider">
              <h3>Azure Entra ID</h3>
              <p>Azure DevOps access using the existing interactive loopback sign-in flow.</p>
              <p><span className="badge">{accessToken ? tokenExpiry && tokenExpiry.getTime() <= Date.now() ? 'Token expired - re-authenticate' : 'Signed in' : 'Not signed in'}</span></p>
              {accessToken && <>
                {entraUser && <p><span className="badge">User: {entraUser}</span></p>}
                <p>Scopes: {entra.scopes?.length
                  ? entra.scopes.map(scope => <span className="badge" key={scope} style={{ marginRight: 4 }}>{scope}</span>)
                  : 'Not reported by server'}</p>
                {tokenExpiry && Number.isFinite(tokenExpiry.getTime()) &&
                  <p>Token expires: <time dateTime={tokenExpiry.toISOString()}>{tokenExpiry.toLocaleString()}</time></p>}
              </>}
              {error && <p className="auth-bar-error" role="alert">{error}</p>}
              {accessToken
                ? <><button className="btn-secondary" onClick={() => logout(false)} data-tour-id='AuthBar:AuthBar:button:sign-out-of-entra'>Sign out of Entra</button><button className="btn-primary" onClick={login} disabled={signingIn} data-tour-id='AuthBar:AuthBar:button:re-authenticate'>Re-authenticate</button></>
                : <button className="btn-primary" onClick={login} disabled={signingIn} data-tour-id='AuthBar:AuthBar:button:signing-in'>
                  {signingIn ? 'Signing in…' : 'Sign in with Azure Entra ID'}
                </button>}
            </section>
            <section aria-label="Figma" className="authentication-provider">
              <h3>Figma</h3>
              <p>Credentials and tokens stay on the server. This connection is shared by local workflows.</p>
              <div aria-live="polite">
                {figmaBusy && <p>Checking Figma…</p>}
                {figmaError && <p className="auth-bar-error" role="alert">{figmaError}</p>}
                {figma && <>
                  {figma.error && <p className="auth-bar-error" role="alert">{figma.error}</p>}
                  <p><span className="badge">{figma.authenticated ? `Connected (${figma.source === 'pat' ? 'server personal token' : 'OAuth'})` : 'Not connected'}</span></p>
                  {figma.user && <p>User: {figma.user.handle ?? figma.user.email ?? figma.user.id}</p>}
                  <p>Scopes: {figma.scopes.length ? figma.scopes.join(', ') : figma.source === 'pat' ? 'Managed by server personal token' : 'None'}</p>
                  {!figma.configured && <p>Configure Figma OAuth or a personal token on the server.</p>}
                  {figma.oauthConfigured && <button className="btn-primary" disabled={figmaBusy} onClick={() => { window.location.assign('/auth/figma/login'); }} data-tour-id='AuthBar:AuthBar:button:reconnect-figma'>
                    {figma.source === 'oauth' ? 'Reconnect Figma' : 'Sign in with Figma'}
                  </button>}
                  {figma.source === 'oauth' && <button className="btn-secondary" disabled={figmaBusy} onClick={disconnectFigma} data-tour-id='AuthBar:AuthBar:button:disconnect-figma'>Disconnect Figma</button>}
                  {!figma.oauthConfigured && <button className="btn-primary" disabled data-tour-id='AuthBar:AuthBar:button:sign-in-with-figma'>Sign in with Figma</button>}
                  {figma.source === 'pat' && <p>Remove FIGMA_PERSONAL_ACCESS_TOKEN on the server to disconnect the personal token.</p>}
                </>}
              </div>
              <button className="btn-secondary" disabled={figmaBusy} onClick={() => { void refreshFigma(); }} data-tour-id='AuthBar:AuthBar:button:refresh-status'>Refresh status</button>
            </section>
          </div>
        </section>
      )}
    </div>
  );
};
