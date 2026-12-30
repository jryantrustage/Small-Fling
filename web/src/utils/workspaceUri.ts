/**
 * Workspace URI parameter parsing & bidirectional `history.replaceState` sync
 * (`web/src/utils/workspaceUri.ts`).
 *
 * Encodes the live capture/workspace position into clean query parameters:
 *   ?session=<sid>&project=<projectId>&bundle=<bundleId>&part=<partNum>&line=<lineNum>
 * so reloading or reopening a tab knows the exact project, part, and line where work
 * left off and can compare it against the Android Desktop Teams Markdown editor.
 */

export interface WorkspaceUriTarget {
  projectId: string | null;
  bundleId: string | null;
  partNumber: number | null;
  lineNumber: number | null;
  fileName: string | null;
  sessionId: string | null;
  view: string | null;
  hasExplicitResumeTarget: boolean;
}

function parsePositiveInt(raw: string | null): number | null {
  if (!raw || !raw.trim()) return null;
  const n = Number.parseInt(raw.trim(), 10);
  return Number.isFinite(n) && n > 0 ? n : null;
}

function cleanParam(raw: string | null): string | null {
  const s = (raw || '').trim();
  return s ? s : null;
}

export function parseWorkspaceUriParams(search?: string): WorkspaceUriTarget {
  const rawSearch =
    typeof search === 'string'
      ? search
      : typeof window !== 'undefined'
        ? window.location.search
        : '';

  const params = new URLSearchParams(rawSearch);
  const projectId = cleanParam(params.get('project') || params.get('project_id'));
  const bundleId = cleanParam(params.get('bundle') || params.get('bundle_id'));
  const partNumber = parsePositiveInt(params.get('part') || params.get('part_number'));
  const lineNumber = parsePositiveInt(params.get('line') || params.get('line_number'));
  const fileName = cleanParam(params.get('file') || params.get('file_name'));
  const sessionId = cleanParam(params.get('session') || params.get('session_id'));
  const view = cleanParam(params.get('view'));

  const hasExplicitResumeTarget = Boolean(projectId || bundleId || fileName || partNumber || lineNumber);

  return {
    projectId,
    bundleId,
    partNumber,
    lineNumber,
    fileName,
    sessionId,
    view,
    hasExplicitResumeTarget,
  };
}

export interface WorkspaceUriSyncInput {
  projectId?: string | null;
  bundleId?: string | null;
  partNumber?: number | null;
  lineNumber?: number | null;
  fileName?: string | null;
  sessionId?: string | null;
  view?: string | null;
}

export function buildWorkspaceUriSearch(input: WorkspaceUriSyncInput, baseHref?: string): string {
  const href =
    baseHref ||
    (typeof window !== 'undefined' ? window.location.href : 'http://localhost:5173/');
  const url = new URL(href);
  const sp = url.searchParams;

  // Clean legacy aliases so canonical short keys stay clean and unambiguous
  sp.delete('project_id');
  sp.delete('bundle_id');
  sp.delete('part_number');
  sp.delete('line_number');
  sp.delete('file_name');
  sp.delete('session_id');

  const sid = cleanParam(input.sessionId ?? null);
  if (sid) sp.set('session', sid);

  const pid = cleanParam(input.projectId ?? null);
  if (pid) sp.set('project', pid);
  else sp.delete('project');

  const bid = cleanParam(input.bundleId ?? null);
  if (bid) sp.set('bundle', bid);
  else sp.delete('bundle');

  const pno = input.partNumber && input.partNumber > 0 ? Math.floor(input.partNumber) : null;
  if (pno) sp.set('part', String(pno));
  else sp.delete('part');

  const ln = input.lineNumber && input.lineNumber > 0 ? Math.floor(input.lineNumber) : null;
  if (ln) sp.set('line', String(ln));
  else sp.delete('line');

  const fn = cleanParam(input.fileName ?? null);
  if (fn) sp.set('file', fn);
  else sp.delete('file');

  const vw = cleanParam(input.view ?? null);
  if (vw && vw !== 'workbench') sp.set('view', vw);
  else sp.delete('view');

  const qs = sp.toString();
  return `${url.pathname}${qs ? `?${qs}` : ''}${url.hash}`;
}

export function syncWorkspaceUriParams(input: WorkspaceUriSyncInput): boolean {
  if (typeof window === 'undefined' || typeof window.history?.replaceState !== 'function') {
    return false;
  }
  try {
    const nextRelative = buildWorkspaceUriSearch(input, window.location.href);
    const currentRelative = `${window.location.pathname}${window.location.search}${window.location.hash}`;
    if (nextRelative === currentRelative) return false;
    window.history.replaceState(window.history.state, '', nextRelative);
    return true;
  } catch {
    return false;
  }
}
