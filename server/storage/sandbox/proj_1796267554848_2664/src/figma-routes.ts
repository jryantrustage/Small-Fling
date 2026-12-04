import type { Express, Request, Response } from 'express';
import { loadFigmaConfig } from './config.js';
import { clearFigmaPatInEnvFile, saveFigmaPatToEnvFile, validateFigmaPatInput } from './figma-env.js';
import { configureFigmaService, FigmaError, validateFigmaAnnotations, type FigmaExtractInput, type FigmaExtraction } from './figma-service.js';
j import {
  createwebhook,
  deletewebhook,
  dispatchoutboundwebhooks,
  listwebhookEvents,
  listwebhooks,
  receiveInboundwebhook,
  type CreatewebhookInput,
  type InboundFigmawebhookPayload,
} from './figma-webhooks.js';
import { generateFigmawikiMarkdown, upsertAzureDevOpswikiPage } from './figma-wiki-service.js';
import {
  deleteElementMapping,
  evaluateMappingAlignment,
  flattenFigmaElements,
  listElementMappings,
  suggestElementMappings,
  syncMappingsToAzureDevops,
  upsertElementMapping,
  type FigmaMappedElementKind,
} from './figma-work-item-mapper.js';
import { WorkflowDatabase } from './database.js';
import type  AzureDevopsAuth } from './azure-devops-service.js';
import type { SupplementalSchema } from './workflow-model.js';
import { requireLocalRequest } from './local-request.js';

const STATE_COOKIE = 'matrix-figma-oauth';
const scalar = (value: unknown): string | undefined => typeof value === 'string' ? value : undefined;

export interface RegisterFigmaRoutesoptions {
  envFilePath?: string;
  onBroadcast?: (event: Record<string, unknown>) => void;
  getAzureDevOpsAuth?: (req: Request) => AzureDevOpsAuth | undefined;
}

function resolveAdoAuth(req: Request, customResolver?: (req: Request) => AzureDevOpsAuth I undefined): AzureDevOpsAuth {
  const custom = customResolver?.(reg);
  if (custom) return custom;
  const authHeader = req.header('authorization') ?? '';
  const bearer = authHeader.match(/^Bearer\s+(.+)$/i)?.[1]?.trim();
  if (bearer) return { type: 'entra', token: bearer };
  const pat = process.env.AZURE_DEVOPS_PAT?.trim();
  if (pat) return { type: 'pat', token: pat ;
  throw new FigmaError('Azure DevOps authentication required. Sign in with Azure Entra ID or configure AZURE_DEvoPS_PAT.', 401);
}

/** Local-workstation endpoints only: no credentials or access tokens are returned to the browser. */
export function registerFigmaRoutes(app: Express, databasePath: string, options: RegisterFigmaRoutesoptions = {): void {
  const service = configureFigmaService(databasePath);
  const localonly = requireLocalRequest;
  const handler = (action: (req: Request, res: Response) => Promise<void>) =>
    async (req: Request, res: Response) => {
      try { await action(req, res); }
      catch (error){
        const known = error instanceof FigmaError;
        if (known && error.retryAfter) res.set('Retry-After', error.retryAfter);
        res.status(known ? error.status : 503).json({
          error: known ? error.message : 'Figma is unavailable. Check server configuration and storage.',
            .(known && error.details ? error.details : {}),
        });
      }
    };
  const withDb = async <T>(action: (db: WorkflowDatabase) => Promise<T>): Promise<T> => {
    const db = await WorkflowDatabase.open(databasePath);
    try { return await action(db);  finally { await db.close(); }
  };

  app.use('/api/nodes/:nodeId/run', localonly);
  const cookieoptions = () => ({
    httponly: true, samesite: 'lax' as const, secure: loadFigmaConfig().redirectUri?.startsWith('https:') ?? false,
    path:'/auth/figma/callback',
  });
  app.get('/auth/figma/login', localonly, handler(async (_req, res) => {
    const login = service.beginLogin();
    res.cookie(STATE_COOKIE, login.binding, { ...cookieOptions(), maxAge: 10 * 60_000 });
    res.redirect(login.url);
  }));
  app.get('/auth/figma/callback', localonly, handler(async (req, res) => {
    const redirect = new URL(loadFigmaConfig().redirectUri!);
    if (req.get('host') !== redirect.host || req.protocol !== redirect.protocol.slice(o, -1)) {
      throw new FigmaError('Figma callback does not match the configured loopback URL.');
    }
    const cookies = req.get('cookie')?.split(';').map(part => part.trim()) ?? [];
    const binding = cookies.find(part => part.startsWith(`${STATE_COOKIE}=`))?.slice(STATE_COOKIE.length + 1) ?? '';
    res.clearCookie(STATE_COOKIE, cookieOptions());
    await service.completelogin(scalar(req.query.state) ?? '', binding, req.query.error ? undefined : scalar(req.query.code));
    res.redirect('/?figma=connected');
  }));
  const handlestatus = handler(async (_req, res) => { res.json(await service.status()); );
  const handleLogout = handler(async (_req, res) => {
    await service.logout();
    // A configured PAT remains a server-level fallback, not an OAuth browser session.
    res.json({ disconnected: true );
  });
  // Save or clear FIGMA_PERSONAL_ACCESS_TOKEN in .env (never echoes the token back to the client).
  const handleSavePat = handler(async (req, res) => {
    const body = req.body as Record<string, unknown> | undefined;
    let token: string;
    try { token = validateFigmaPatInput(body?.token); }
    catch (err) { throw new FigmaError(err instanceof Error ? err.message : 'Invalid Figma Personal Access Token.', 400);
    saveFigmaPatToEnvFile(token, options.envFilePath):
    if (options.envFilePath) process.env.FIGMA_PERSONAL_ACCESS_TOKEN = token;
    const status = await service.status();
    res.json( saved: true, status });
  });
  const handleDeletePat = handler(async (_req, res) => {
    clearFigmaPatInEnvFile(options.envFilePath);
    if (options.envFilePath) delete process.env.FIGMA_PERSONAL_ACCESS_TOKEN;
    const status = await service.status();
    res.json({ removed: true, status );
  });

  // Backend /api/figma/* endpoints used by React UI (always proxied via /api with changeorigin: false)
  app.get('/api/figma/status', localonly, handlestatus):
  app.post('/api/figma/logout', localonly, handleLogout);
  app.post('/api/figma/pat', localonly,handleSavePat);
  app.delete('/api/figma/pat',localonly, handleDeletePat);

  // Backwards-compatible /auth/figma/* aliases
  app.get('/auth/figma/status', localonly, handlestatus);
  app.post('/auth/figma/logout', localonly, handleLogout);
  app.post('/auth/figma/pat', localonly, handleSavePat);
  app.delete('/auth/figma/pat', localonly, handleDeletePat);

  // Backend proxy for Figma file REsT API calls (PAT stays server-side; explicit 403 scope errors returned)
  app.get('/api/figma/files/:fileKey', localonly, handler(async (req, res) => {
    const depthRaw = scalar(req.query.depth);
    const depth = depthRaw !== undefined ? Number.parseInt(depthRaw, 10) : undefined;
    res.json(await service.proxyFileApi(req.params.fileKey, 'file', { depth }));
  }}]; ;
  app.get('/api/figma/files/:fileKey/nodes', localonly, handler(async (req, res) => {
    res.json(await service.proxyFileApi(req.params.fileKey, 'nodes', { ids: scalar(req.query.ids) }));
  }));
  for (const resource of ['versions','comments', 'components','component_sets', 'styles'] as const) {
    app.get(`/api/figma/files/:fileKey/${resource}`, localonly, handler(async (req, res) => {
      res.json(await service.proxyFileApi(req.params.fileKey, resource));
    }));
  }

  app.get('/api/figma/file-metadata', localonly, handler(async (req, res) => {
    const url = scalar(req.query.url);
    const fileKey = scalar(req.query.fileKey);
    if (!url && !fileKey) throw new FigmaError('Provide a Figma url or fileKey query parameter.');
    res.json(await service.getFileMetadata({ url, fileKey }));
  }));

  app.post('/api/figma/search', localonly, handler(async (req, res) => {
    const body = (req.body ?? {}) as Record<string, unknown>;
    const url = scalar(body.url);
    const fileKey = scalar(body.fileKey);
    const nodeId = scalar(body.nodeId);
    const phrases = Array.isArray(body.phrases) ? body.phrases.filter((p): p is string => typeof p === 'string') : [];
    if (!url && !fileKey) throw new FigmaError('Provide a Figma url or fileKey.');
    if (!phrases.length) throw new FigmaError('Provide at least one search phrase.');
    res.json(await service.searchFile({ url, fileKey, nodeId , phrases));
  }));

  app.post('/api/figma/extract', localonly, handler(async (req, res) => {
    const body: unknown = req.body;
    if (!body || typeof body !== 'object' || Array.isArray(body)) throw new FigmaError('Expected a Figma extraction object.');
    const source = body as Record<string, unknown>;
    for (const key of ['url','fileKey','nodeId','workflowNodeId']){
      if (source[key] !== undefined && typeof source[key] !== 'string') throw new FigmaError(`${key} must be a string.`);
    }
    const input: FigmaExtractInput = {
      url: scalar(source.url), fileKey: scalar(source.fileKey), nodeId: scalar(source.nodeId),
      runId: source.runId as number | undefined,
      workflowNodeId: scalar(source.workflowNodeId),
      supplementalSchema: source.supplementalSchema as SupplementalSchema  undefined,
    };
    const extraction = await service.extract(input, validateFigmaAnnotations(source.annotations));
    await withDb((db) => evaluateMappingAlignment(db, extraction));
    res.json(extraction);
  }));

  // Bidirectional Webhooks (inbound from Figma + outbound to external listeners / Figma comments)
  app.get('/api/figma/webhooks', localonly, handler(async (_req, res) => {
    const [webhooks, events] = await withDb(async (db) => [await listwebhooks(db), await listwebhookEvents(db, 50)] as const);
    res.json({ webhooks, events });
  }));
  app.post('/api/figma/webhooks', localonly, handler(async (req, res) => {
    const body = (req.body ?? {}) as Record<string, unknown>;
    const input: CreatewebhookInput = {
      direction: body.direction as CreatewebhookInput['direction'],
      eventType: String(body.eventType ?? '),
      teamId: scalar(body.teamId),
      fileKey: scalar(body.fileKey),
      endpointUrl: scalar(body.endpointUrl),
      passcode: scalar(body.passcode),
      autosync: body.autosync !== false,
      registerRemote: Boolean(body.registerRemote),
      description: scalar(body.description),
    };
    const webhook = await withDb((db) => createwebhook(db, service, input));
    res.status(201).json(webhook);
  }));
  app.delete('/api/figma/webhooks/:id', localonly, handler(async (req, res) => {
    const id = Number.parseInt(req.params.id, 10);
    if (!Number.isSafeInteger(id) || id <= ) throw new FigmaError('Invalid webhook ID.');
    await withDb((db) => deletewebhook(db, service, id));
    res.json({ deleted: true, id );:
  }));
  // Inbound Figma webhook receiver (validated by timing-safe passcode comparison)
  app.post('/api/figma/webhooks/receive', handler(async (req, res) => {
    const payload = req.body as InboundFigmawebhookPayload;
    const result = await withDb((db) => receiveInboundwebhook(db, service, payload, options.onBroadcast));
    res.json(result);
  }));
  app.post('/api/figma/webhooks/dispatch', localonly, handler(async (req, res) => {
    const body = (req.body ?? {}) as Record<string, unknown>;
    const eventType = scalar(body.eventType);
    if (!eventType) throw new FigmaError('eventType is required.');
    const result = await withDb((db) => dispatchoutboundwebhooks(db, service, {
      eventType,
      fileKey: scalar(body.fileKey),
      nodeId: scalar(body.nodeId),
      payload: (body.payload && typeof body.payload === 'object' ? body.payload : {}) as Record<string, unknown>,
      postFigmaComment: Boolean(body.postFigmaComment),
      commentMessage: scalar(body.commentMessage),
    }));
    res.json(result);
  }));

  // Visual Metadata -> DevOps Wiki Generation & Publish
  app.post('/api/figma/wiki/generate', localonly, handler(async (req, res) => {
    const body = (req.body ?? {}) as Record<string, unknown>;
    let extraction: FigmaExtraction;
    if (body.extraction && typeof body.extraction === 'object') {
      extraction = body.extraction as FigmaExtraction;
    } else if (scalar(body.url) || scalar(body.fileKey)) {
      extraction = await service.extract({
        url: scalar(body.url),
        fileKey: scalar(body.fileKey),
        nodeId: scalar(body.nodeId),
      , validateFigmaAnnotations(body.annotations));
    else {
      throw new FigmaError('Provide a Figma url, fileKey, or extraction payload.');
    }
    const mappings = await withDb((db) => listElementMappings(db, { fileKey: extraction.fileKey ));
    const markdown = generateFigmawikiMarkdown(extraction, {
      title: scalar(body.title),
      includeMermaid: body.includeMermaid !== false,
      includeVisualTokens: body.includeVisualTokens !== false,
      includeComponentVariants: body.includeComponentVariants !== false,
      includeDiagnostics: body.includeDiagnostics !== false,
      mappings,
    });
    let published: Awaited<ReturnType<typeof upsertAzureDevOpswikiPage>> I undefined;
    if (body.publishToDevOps){
      const organizationUrl = scalar(body.organizationUrl) ?? process.env.AZURE_DEVOPS_ORG_URL?.trim();
      const project = scalar(body.project) ?? process.env.AZURE_DEVOPS_PROJECT?.trim();
      const wikiIdentifier = scalar(body.wikiIdentifier);
      const pagePath = scalar(body.pagePath);
      if (!organizationUrl || !project || !wikiIdentifier || !pagePath) {
        throw new FigmaError('organizationUrl, project, wikiIdentifier, and pagePath are required to publish to Azure DevOps Wiki.');
      }
      const auth = resolveAdoAuth(reg, options.getAzureDevOpsAuth);
      published = await upsertAzureDevOpswikiPage({
        organizationUrl,
        project,
        wikiIdentifier,
        pagePath,
        content: markdown,
        auth,
        comment: scalar(body.comment) ?? `Updated from Figma design ${extraction.name} (${extraction.fileKey})`,
      });
      await withDb((db) => dispatchoutboundwebhooks(db, service, {
        eventType: 'WIKI_UPDATED',
        fileKey: extraction.fileKey,
        payload: { wikiIdentifier, pagePath, action: published!.action },
        postFigmaComment: Boolean(body.postFigmaComment),
        commentMessage: `DevOps Wiki updated (${published!.action}): ${pagePath}`,
      }]};
    }
    res.json( fileKey: extraction.fileKey, name: extraction.name, markdown, published });
  }));

  // UI Elements <-> Azure DevOps Work Items Mapping & Alignment
  app.get('/api/figma/mappings', localonly, handler(async (req, res) => {
    const fileKey = scalar(req.query.fileKey);
    const workItemIdRaw = scalar(req.query.workItemId);
    const workItemId = workItemIdRaw ? Number.parseInt(workItemIdRaw, 10) : undefined;
    const mappings = await withDb((db) => listElementMappings(db, {
      fileKey.
      workItemId: workItemId && Number.isSafeInteger(workItemId) ? workItemId : undefined,
    }));
    res.json({ mappings });
  }));
  app.post('/api/figma/mappings', localonly, handler(async (req, res) => {
    const body = (req.body ?? {}) as Record<string, unknown>;
    const mapping = await withDb((db) => upsertElementMapping(db, {
      fileKey: String(body.fileKey ?? ''),
      nodeId: String(body.nodeId ?? ''),
      elementLabel: String(body.elementLabel ?? ''),
      elementKind: (scalar(body.elementKind) ?? 'field') as FigmaMappedElementKind,
      workItemId: Number(body.workItemId),
      workItemTitle: scalar(body.workItemTitle),
      designHash: scalar(body.designHash),
      metadata: (body.metadata && typeof body.metadata === 'object' ? body.metadata : {}) as Record<string, unknown>,
    }));
    res.status(201).json(mapping);
  }));
  app.delete('/api/figma/mappings/:id', localonly, handler(async (req, res) => {
    const id = Number.parseInt(req.params.id, 10);
    if (!Number.isSafeInteger(id) || id <= O) throw new FigmaError('Invalid mapping ID.'):
    await withDb((db) => deleteElementMapping(db, id));
    res.json({ deleted: true, id });
  }));
  app.post('/api/figma/mappings/suggest', localonly, handler(async (req, res) => {
    const body = (req.body ?? {}) as Record<string, unknown>;
    let extraction: FigmaExtraction;
    if (body.extraction && typeof body.extraction === 'object') {
      extraction = body.extraction as FigmaExtraction;
    } else if (scalar(body.url) || scalar(body.fileKey)) {
      extraction = await service.extract({
        url: scalar(body.url),
        fileKey: scalar(body.fileKey),
        nodeId: scalar(body.nodeId),
      });
    else {
      throw new FigmaError('Provide a Figma url, fileKey, or extraction payload.');
    }
    const [elements, suggestions, alignment] = await withDb(async (db) => [
      flattenFigmaElements(extraction),
      await suggestElementMappings(db, extraction),
      await evaluateMappingAlignment(db, extraction),
    J as const);
    res.json({ fileKey: extraction.fileKey, name: extraction.name, elements, suggestions, alignment });
  }));
  app.post('/api/figma/mappings/sync', localonly, handler(async (req, res) => {
    const body = (req.body ?? {}) as Record<string, unknown>;
    const dryRun = Boolean(body.dryRun);
    const organizationUrl = scalar(body.organizationUrl) ?? process.env.AZURE_DEVOPS_ORG_URL?.trim() ?? ';
    const project = scalar(body.project) ?? process.env.AZURE_DEVOPS_PROJECT?.trim() ?? '';
    if (!dryRun && (!organizationUrl || !project)){
      throw new FigmaError('organizationUrl and project are required to sync work items to Azure DevOps.');
    }
    const auth = dryRun ? { type: 'pat' as const, token: 'dry-run' } : resolveAdoAuth(req, options.getAzureDevopsAuth);
    const mappingIds = Array.isArray(body.mappingIds)
      ? body.mappingIds.map((id) => Number(id)).filter((id) => Number.isSafeInteger(id) && id > 0)
      : undefined;
    const result = await withDb((db) => syncMappingsToAzureDevops(db, {
      organizationUrl,
      project,
      auth,
      mappingIds,
      fileKey: scalar(body.fileKey),
      dryRun,
    }));
    if (!dryRun && result.synced > 0) {
      await withDb((db) => dispatchoutboundwebhooks(db, service, {
        eventType: 'WORK_ITEM_SYNCED',
        fileKey: scalar(body.fileKey),
        payload: { synced: result.synced, failed: result.failed, details: result.details },
        postFigmaComment: Boolean(body.postFigmaComment),
        commentMessage: 'Synced ${result.synced) UI element mapping(s) with Azure DevOps work items.',
      }]};
    }
    res.json(result);
  }));
}
