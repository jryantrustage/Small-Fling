import type { Express, Request, Response, NextFunction } from 'express';
import { loadFigmaConfig } from './config.js';
import { configureFigmaService, FigmaError, validateFigmaAnnotations, type FigmaExtractInput } from './figma-service.js';
import type { SupplementalSchema } from './workflow-model.js';
import { requireLocalRequest } from './local-request.js';

const STATE_COOKIE = 'matrix-figma-oauth';
const scalar = (value: unknown): string | undefined => typeof value === 'string' ? value : undefined;

/** Local-workstation endpoints only: no credentials or access tokens are returned to the browser. */
export function registerFigmaRoutes(app: Express, databasePath: string): void {
  const service = configureFigmaService(databasePath);
  const localOnly = requireLocalRequest;
  const handler = (action: (req: Request, res: Response) => Promise<void>) =>
    async (req: Request, res: Response) => {
      try { await action(req, res); }
      catch (error) {
        const known = error instanceof FigmaError;
        if (known && error.retryAfter) res.set('Retry-After', error.retryAfter);
        res.status(known ? error.status : 503).json({ error: known ? error.message : 'Figma is unavailable. Check server configuration and storage.' });
      }
    };
  app.use('/api/nodes/:nodeId/run', localOnly);
  const cookieOptions = () => ({
    httpOnly: true, sameSite: 'lax' as const, secure: loadFigmaConfig().redirectUri?.startsWith('https:') ?? false,
    path: '/auth/figma/callback',
  });
  app.get('/auth/figma/login', localOnly, handler(async (_req, res) => {
    const login = service.beginLogin();
    res.cookie(STATE_COOKIE, login.binding, { ...cookieOptions(), maxAge: 10 * 60_000 });
    res.redirect(login.url);
  }));
  app.get('/auth/figma/callback', localOnly, handler(async (req, res) => {
    const redirect = new URL(loadFigmaConfig().redirectUri!);
    if (req.get('host') !== redirect.host || req.protocol !== redirect.protocol.slice(0, -1)) {
      throw new FigmaError('Figma callback does not match the configured loopback URL.');
    }
    const cookies = req.get('cookie')?.split(';').map(part => part.trim()) ?? [];
    const binding = cookies.find(part => part.startsWith(`${STATE_COOKIE}=`))?.slice(STATE_COOKIE.length + 1) ?? '';
    res.clearCookie(STATE_COOKIE, cookieOptions());
    await service.completeLogin(scalar(req.query.state) ?? '', binding, req.query.error ? undefined : scalar(req.query.code));
    res.redirect('/?figma=connected');
  }));
  app.get('/auth/figma/status', localOnly, handler(async (_req, res) => { res.json(await service.status()); }));
  app.post('/auth/figma/logout', localOnly, handler(async (_req, res) => {
    await service.logout();
    // A configured PAT remains a server-level fallback, not an OAuth browser session.
    res.json({ disconnected: true });
  }));
  app.post('/api/figma/extract', localOnly, handler(async (req, res) => {
    const body: unknown = req.body;
    if (!body || typeof body !== 'object' || Array.isArray(body)) throw new FigmaError('Expected a Figma extraction object.');
    const source = body as Record<string, unknown>;
    for (const key of ['url', 'fileKey', 'nodeId', 'workflowNodeId']) {
      if (source[key] !== undefined && typeof source[key] !== 'string') throw new FigmaError(`${key} must be a string.`);
    }
    const input: FigmaExtractInput = {
      url: scalar(source.url), fileKey: scalar(source.fileKey), nodeId: scalar(source.nodeId),
      runId: source.runId as number | undefined,
      workflowNodeId: scalar(source.workflowNodeId),
      supplementalSchema: source.supplementalSchema as SupplementalSchema | undefined,
    };
    res.json(await service.extract(input, validateFigmaAnnotations(source.annotations)));
  }));
}
