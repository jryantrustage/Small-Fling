const env = import.meta.env;

export const CONFIGURED_API_BASE = (() => {
  const u = env.VITE_API_BASE_URL;
  if (!u || u === 'http://127.0.0.1:8000' || u === 'http://localhost:8000') {
    return '';
  }
  return u || '';
})();

export const POLL_INTERVAL_MS = Number(env.VITE_POLL_INTERVAL_MS) || 1200;

export function getDirectBackendBase(): string {
  if (typeof window === 'undefined') return 'http://127.0.0.1:8000';
  const host = window.location.hostname || '127.0.0.1';
  const proto = window.location.protocol === 'https:' ? 'https:' : 'http:';
  return `${proto}//${host}:8000`;
}

let runtimeApiBase = CONFIGURED_API_BASE;

export const getActiveApiBase = () => runtimeApiBase;
export const setActiveApiBase = (next: string) => {
  runtimeApiBase = next;
};

export function withTimeoutInit(ms: number, extra?: RequestInit): RequestInit {
  const opts: RequestInit = { ...extra };
  if (typeof AbortSignal !== 'undefined' && typeof (AbortSignal as any).timeout === 'function') {
    opts.signal = (AbortSignal as any).timeout(ms);
  }
  return opts;
}

export const api = async (p: string, o?: RequestInit) => fetch(`${runtimeApiBase}${p}`, o);

export const apiJson = async <T,>(p: string, o?: RequestInit): Promise<T | null> => {
  try {
    const res = await api(p, o);
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
};

export async function isViteDevServerAlive(): Promise<boolean> {
  try {
    const r = await fetch('/@vite/client', withTimeoutInit(1500, { method: 'HEAD', cache: 'no-store' }));
    return r.ok || r.status < 500;
  } catch {
    return false;
  }
}

export function startDrag(onMove: (e: MouseEvent) => void, onUp?: () => void) {
  const handleMove = (e: MouseEvent) => onMove(e);
  const handleUp = () => {
    window.removeEventListener('mousemove', handleMove);
    window.removeEventListener('mouseup', handleUp);
    onUp?.();
  };
  window.addEventListener('mousemove', handleMove);
  window.addEventListener('mouseup', handleUp);
}
