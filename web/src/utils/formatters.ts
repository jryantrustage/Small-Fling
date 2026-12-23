export function normalizeRelPath(path?: string | null): string {
  return String(path || '')
    .replace(/\\/g, '/')
    .replace(/^\/+/, '')
    .trim();
}

export function formatBytesCompact(
  bytes?: number | null,
  options?: { ultra?: boolean; emptyIfZero?: boolean }
): string {
  const val = Number(bytes || 0);
  const ultra = Boolean(options?.ultra);
  if (!Number.isFinite(val) || val <= 0) {
    if (options?.emptyIfZero) return '';
    return ultra ? '0B' : '0 B';
  }
  if (val < 1024) return `${Math.round(val)}${ultra ? 'B' : ' B'}`;
  const kb = val / 1024;
  if (kb < 1024) {
    return ultra ? `${Math.max(1, Math.round(kb))}K` : `${kb.toFixed(1)} KB`;
  }
  const mb = kb / 1024;
  return ultra ? `${mb.toFixed(1)}M` : `${mb.toFixed(2)} MB`;
}

export function formatSizeKb(kb?: number | null, bytes?: number | null): string {
  const effKb =
    kb && kb > 0
      ? kb
      : bytes && bytes > 0
      ? bytes / 1024
      : 0;
  if (!Number.isFinite(effKb) || effKb <= 0) return '';
  if (effKb >= 1024) return `${(effKb / 1024).toFixed(2)} MB`;
  return `${effKb.toFixed(1)} KB`;
}

export function formatDurationSec(sec?: number | null): string {
  if (!sec || !Number.isFinite(sec) || sec < 0) return '0s';
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return m > 0 ? `${m}m ${s}s` : `${s}s`;
}

export interface FileDownloadResult {
  filename: string;
  response: Response;
}

/**
 * Fetches a file URL, parses Content-Disposition for the suggested filename, triggers
 * a browser download via a temporary Object URL, and revokes the URL immediately after.
 */
export async function triggerFileDownload(
  url: string,
  fallbackFilename: string,
  options?: {
    init?: RequestInit;
    errorFallback?: string;
    preferFallbackFilename?: boolean;
  }
): Promise<FileDownloadResult> {
  const res = await fetch(url, options?.init);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const detail = typeof err?.detail === 'string' && err.detail ? err.detail : undefined;
    throw new Error(detail || options?.errorFallback || `Failed to download ${fallbackFilename}`);
  }

  let filename = fallbackFilename;
  if (!options?.preferFallbackFilename) {
    const disposition = res.headers.get('content-disposition');
    if (disposition && disposition.includes('filename=')) {
      const match = disposition.match(/filename="?([^";]+)"?/);
      if (match && match[1]) {
        filename = match[1];
      }
    }
  }

  const blob = await res.blob();
  const objectUrl = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = objectUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  window.URL.revokeObjectURL(objectUrl);

  return { filename, response: res };
}
