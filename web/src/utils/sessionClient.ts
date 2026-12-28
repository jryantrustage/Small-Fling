export interface SessionProjectSummary {
  project_id: string;
  name: string;
  file_name?: string;
  bundle_id?: string;
  bundle_name?: string;
  part_number?: number;
  total_parts?: number;
  status?: string;
  is_active?: boolean;
  project_role?: 'capturing' | 'analyzing';
  completion_pct: number;
  capture_pct?: number;
  ocr_pct?: number;
  sandbox_pct?: number;
}

export interface SessionBundleSummary {
  bundle_id: string;
  name: string;
  is_active?: boolean;
  parts_count: number;
  total_parts: number;
  completed_parts: number;
  files_count: number;
  frame_count?: number;
  total_lines?: number;
  total_bytes?: number;
  completion_pct: number;
  capture_pct?: number;
  ocr_pct?: number;
  sandbox_pct?: number;
}

export interface SessionSummary {
  session_id: string;
  name: string;
  description?: string;
  short_description?: string;
  is_default: boolean;
  is_current: boolean;
  stage_role?: 'capturing' | 'analyzing';
  capturing_project_id?: string | null;
  db_backend?: string;
  db_name?: string;
  created_at: string;
  last_active_at: string;
  active_project_id: string | null;
  active_project_name: string;
  projects_count?: number;
  bundles_count?: number;
  total_parts?: number;
  total_files?: number;
  overall_completion_pct?: number;
  capture_pct?: number;
  ocr_pct?: number;
  sandbox_pct?: number;
  unique_bundles?: SessionBundleSummary[];
  projects_summary?: SessionProjectSummary[];
  device_model: string;
  device_serial: string;
  ws_connections: number;
  running_groups: string[];
  running_group_codes: string[];
  is_any_dag_running: boolean;
  capture_loop_running: boolean;
  p0_running: boolean;
  auto_pipeline_running: boolean;
  active_node: string | null;
  phase: string;
  status_message: string;
  frame_count: number;
  line_count: number;
}

const SESSION_STORAGE_KEY = 'rehydrate_session_id';
const LEGACY_SESSION_STORAGE_KEY = 'small_fling_session_id';
export const SESSION_HEADER_NAME = 'X-Rehydrate-Session';
export const SESSION_CHANGED_EVENT = 'rehydrate:session-changed';

function generateSessionId(): string {
  try {
    if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
      return `sess_${crypto.randomUUID().replace(/-/g, '').slice(0, 10)}`;
    }
  } catch {}
  return `sess_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`;
}

function sanitizeId(raw: string): string {
  const cleaned = raw.trim().replace(/[^a-zA-Z0-9_.-]+/g, '_').slice(0, 64);
  return cleaned || generateSessionId();
}

let cachedSessionId: string | null = null;
let fetchInterceptorInstalled = false;

export function getCurrentSessionId(): string {
  if (cachedSessionId) return cachedSessionId;
  if (typeof window === 'undefined') {
    cachedSessionId = 'default';
    return cachedSessionId;
  }

  try {
    const params = new URLSearchParams(window.location.search);
    const urlSid = params.get('session') || params.get('session_id');
    if (urlSid && urlSid.trim()) {
      const clean = sanitizeId(urlSid);
      cachedSessionId = clean;
      window.sessionStorage.setItem(SESSION_STORAGE_KEY, clean);
      return clean;
    }
  } catch {}

  try {
    const stored = window.sessionStorage.getItem(SESSION_STORAGE_KEY) || window.sessionStorage.getItem(LEGACY_SESSION_STORAGE_KEY);
    if (stored && stored.trim()) {
      cachedSessionId = sanitizeId(stored);
      return cachedSessionId;
    }
  } catch {}

  const fresh = generateSessionId();
  cachedSessionId = fresh;
  try {
    window.sessionStorage.setItem(SESSION_STORAGE_KEY, fresh);
  } catch {}
  return fresh;
}

export function setCurrentSessionId(nextSessionId: string, options?: { silent?: boolean }): string {
  const clean = sanitizeId(nextSessionId);
  const prev = cachedSessionId;
  cachedSessionId = clean;
  if (typeof window !== 'undefined') {
    try {
      window.sessionStorage.setItem(SESSION_STORAGE_KEY, clean);
    } catch {}
    try {
      const url = new URL(window.location.href);
      url.searchParams.set('session', clean);
      window.history.replaceState({}, '', `${url.pathname}${url.search}${url.hash}`);
    } catch {}
    if (!options?.silent && prev !== clean) {
      try {
        window.dispatchEvent(new CustomEvent(SESSION_CHANGED_EVENT, { detail: { sessionId: clean, previousSessionId: prev } }));
      } catch {}
    }
  }
  return clean;
}

export function appendSessionQueryParam(url: string, sessionId?: string): string {
  const sid = sessionId || getCurrentSessionId();
  const sep = url.includes('?') ? '&' : '?';
  return `${url}${sep}session_id=${encodeURIComponent(sid)}`;
}

export function openSessionInNewWindow(sessionId: string): void {
  if (typeof window === 'undefined') return;
  const url = new URL(window.location.href);
  url.searchParams.set('session', sanitizeId(sessionId));
  window.open(url.toString(), '_blank', 'noopener');
}

function isBackendApiUrl(urlStr: string): boolean {
  if (!urlStr) return false;
  if (urlStr.startsWith('/api/') || urlStr === '/api') return true;
  try {
    const parsed = new URL(urlStr, typeof window !== 'undefined' ? window.location.origin : 'http://127.0.0.1:8000');
    return parsed.pathname.startsWith('/api/');
  } catch {
    return false;
  }
}

export function installSessionFetchInterceptor(): void {
  if (fetchInterceptorInstalled || typeof window === 'undefined' || typeof window.fetch !== 'function') return;
  fetchInterceptorInstalled = true;
  // Initialize session ID immediately on app boot
  getCurrentSessionId();

  const nativeFetch = window.fetch.bind(window);
  window.fetch = (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const urlStr =
      typeof input === 'string'
        ? input
        : input instanceof URL
          ? input.toString()
          : input.url;

    if (!isBackendApiUrl(urlStr)) {
      return nativeFetch(input, init);
    }

    const sid = getCurrentSessionId();
    if (input instanceof Request && !init) {
      const headers = new Headers(input.headers);
      if (!headers.has(SESSION_HEADER_NAME)) {
        headers.set(SESSION_HEADER_NAME, sid);
      }
      return nativeFetch(new Request(input, { headers }));
    }

    const headers = new Headers(init?.headers || (input instanceof Request ? input.headers : undefined));
    if (!headers.has(SESSION_HEADER_NAME)) {
      headers.set(SESSION_HEADER_NAME, sid);
    }
    return nativeFetch(input, { ...init, headers });
  };
}
