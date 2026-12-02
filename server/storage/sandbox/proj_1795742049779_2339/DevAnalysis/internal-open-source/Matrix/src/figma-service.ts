import { createCipheriv, createDecipheriv, createHash, hkdfSync, randomBytes } from 'node:crypto';
import { mkdir, chmod } from 'node:fs/promises';
import path from 'node:path';
import { WorkflowDatabase } from './database.js';
import { loadFigmaConfig, type FigmaConfig } from './config.js';
import { validateSupplemental, type SupplementalSchema } from './workflow-model.js';
import { envelope, persistJson, revision, saveArtifact } from './workflow-store.js';
import { FigmaError, validateFigmaAnnotations, type FigmaAnnotation, type FigmaAnnotations } from './figma-model.js';
export { FigmaError, validateFigmaAnnotations, type FigmaAnnotation, type FigmaAnnotations } from './figma-model.js';

const TOKEN_KEY = 'figma.oauth.encrypted.v1';
const SCOPES = ['file_content:read', 'current_user:read'];
const STATE_TTL_MS = 10 * 60_000;
const MAX_STATES = 100;
const REQUEST_TIMEOUT_MS = 20_000;
const NODE_ID = /^I?\d+[:-]\d+(?:;\d+[:-]\d+)*$/;

export interface FigmaNode {
  id: string;
  name: string;
  type: string;
  characters?: string;
  children?: FigmaNode[];
  absoluteBoundingBox?: { x: number; y: number; width: number; height: number };
  componentId?: string;
  componentProperties?: Record<string, unknown>;
  [key: string]: unknown;
}

export interface FigmaElement {
  nodeId: string;
  label: string;
  metadata: {
    name: string;
    type: string;
    boundingBox?: FigmaNode['absoluteBoundingBox'];
    componentId?: string;
    component?: unknown;
    componentProperties?: Record<string, unknown>;
    cornerRadius?: number | number[];
    layout?: { mode?: string; columns?: number };
    annotation?: FigmaAnnotation;
    raw: FigmaNode;
  };
}
export interface FigmaField extends FigmaElement {
  fieldType?: string;
  required?: boolean;
  requiredEvidence?: string;
  options: string[];
}
export interface FigmaSection extends FigmaElement { fields: FigmaField[] }
export interface FigmaStep extends FigmaElement { sections: FigmaSection[]; fields: FigmaField[] }
export interface FigmaAst {
  metadata: { raw: FigmaNode; components: Record<string, unknown> };
  steps: FigmaStep[];
  sections: FigmaSection[];
  fields: FigmaField[];
  diagnostics: { nodeId: string; code: string; message: string }[];
}
export interface FigmaExtraction extends FigmaAst {
  fileKey: string;
  nodeId?: string;
  name: string;
  version?: string;
  extractedAt: string;
  runId: number;
  artifactId: number;
}
export interface FigmaExtractInput {
  url?: string;
  fileKey?: string;
  nodeId?: string;
  runId?: number;
  databasePath?: string;
  /** Workflow instance ID for generic artifacts, distinct from the selected Figma nodeId. */
  workflowNodeId?: string;
  supplementalSchema?: SupplementalSchema;
}

export function parseFigmaInput(input: string | FigmaExtractInput): { fileKey: string; nodeId?: string } {
  const options = typeof input === 'string' ? (/^https?:/i.test(input) ? { url: input } : { fileKey: input }) : input;
  let fileKey = options.fileKey;
  let nodeId = options.nodeId;
  if (options.url) {
    let url: URL;
    try { url = new URL(options.url); } catch { throw new FigmaError('Invalid Figma URL.'); }
    if (url.protocol !== 'https:' || !['figma.com', 'www.figma.com'].includes(url.hostname) ||
      url.username || url.password || url.port) throw new FigmaError('Use an official https://www.figma.com file URL.');
    const match = /^\/(?:file|design|proto|board)\/([a-zA-Z0-9]+)(?:\/|$)/.exec(url.pathname);
    if (!match) throw new FigmaError('The Figma URL must identify a file.');
    if (fileKey && fileKey !== match[1]) throw new FigmaError('fileKey does not match the URL.');
    fileKey = match[1];
    nodeId ??= url.searchParams.get('node-id') ?? undefined;
  }
  if (!fileKey || !/^[a-zA-Z0-9]{1,128}$/.test(fileKey)) throw new FigmaError('Invalid Figma file key.');
  if (nodeId !== undefined) {
    if (!NODE_ID.test(nodeId)) throw new FigmaError('Invalid Figma node ID; use 12:34 or 12-34.');
    nodeId = nodeId.replace(/-/g, ':');
  }
  return { fileKey, nodeId };
}

export function compileFigmaAst(document: FigmaNode, annotations: FigmaAnnotations = {}, components: Record<string, unknown> = {}): FigmaAst {
  validateFigmaAnnotations(annotations);
  const pending: { node: FigmaNode; depth: number }[] = [{ node: document, depth: 0 }];
  let count = 0;
  while (pending.length) {
    const { node, depth } = pending.pop()!;
    if (!node || typeof node.id !== 'string' || typeof node.name !== 'string' || typeof node.type !== 'string' ||
        (node.children !== undefined && !Array.isArray(node.children))) {
      throw new FigmaError('Figma returned an invalid document tree.', 502);
    }
    if (++count > 100_000 || depth > 256) throw new FigmaError('Figma document is too large. Extract a smaller node subtree.', 413);
    for (const child of node.children ?? []) pending.push({ node: child, depth: depth + 1 });
  }
  const ast: FigmaAst = { metadata: { raw: document, components }, steps: [], sections: [], fields: [], diagnostics: [] };
  const seen = new Set<string>();
  const diagnose = (nodeId: string, code: string, message: string) => ast.diagnostics.push({ nodeId, code, message });
  const kindOf = (node: FigmaNode) => annotations[node.id]?.kind ?? /^(Step|Section|Field)\s*:/i.exec(node.name)?.[1].toLowerCase();
  const textOptions = (node: FigmaNode): string[] => (node.children ?? []).flatMap(child => {
    if (kindOf(child)) return [];
    return child.type === 'TEXT' ? [child.characters?.trim() ?? ''].filter(Boolean) : textOptions(child);
  });
  const visit = (node: FigmaNode, step?: FigmaStep, section?: FigmaSection): void => {
    seen.add(node.id);
    const annotation = annotations[node.id];
    const kind = kindOf(node);
    if (kind === 'ignore') return;
    const element: FigmaElement = {
      nodeId: node.id, label: annotation?.label ?? node.name.replace(/^(Step|Section|Field)\s*:\s*/i, '').trim(),
      metadata: {
        name: node.name, type: node.type, boundingBox: node.absoluteBoundingBox,
        componentId: node.componentId, component: node.componentId ? components[node.componentId] : undefined,
        componentProperties: node.componentProperties, annotation, raw: node,
        cornerRadius: typeof node.cornerRadius === 'number' ? node.cornerRadius : Array.isArray(node.rectangleCornerRadii) && node.rectangleCornerRadii.every((radius) => typeof radius === 'number') ? node.rectangleCornerRadii : undefined,
        layout: { mode: typeof node.layoutMode === 'string' ? node.layoutMode : undefined, columns: annotation?.layoutColumns ?? (typeof node.gridColumnCount === 'number' ? node.gridColumnCount : undefined) },
      },
    };
    if (kind === 'step') {
      step = { ...element, sections: [], fields: [] };
      ast.steps.push(step);
      section = undefined;
    } else if (kind === 'section') {
      section = { ...element, fields: [] };
      (step?.sections ?? ast.sections).push(section);
      if (!step) diagnose(node.id, 'ORPHAN_SECTION', 'Section has no Step ancestor.');
      if (element.metadata.layout?.columns === undefined) diagnose(node.id, 'UNKNOWN_LAYOUT_COLUMNS', 'No explicit layout column count; supply a layoutColumns annotation if needed.');
    } else if (kind === 'field') {
      const requiredMarker = /(?:\[\s*required\s*\]|\(\s*required\s*\)|\*\s*$)/i.test(node.name);
      const optionalMarker = /(?:\[\s*optional\s*\]|\(\s*optional\s*\))/i.test(node.name);
      const typeMarker = /\[type:\s*([^\]]+)\]/i.exec(node.name);
      const namedField = /^Field\s*:\s*(.+?)\s+-\s+(.+)$/i.exec(node.name);
      const field: FigmaField = {
        ...element,
        label: annotation?.label ?? (namedField?.[2] ?? element.label).replace(/\[(?:required|optional|type:[^\]]+)\]|\((?:required|optional)\)|\*\s*$/gi, '').trim(),
        fieldType: annotation?.fieldType ?? namedField?.[1].trim() ?? typeMarker?.[1].trim(),
        options: annotation?.options ?? [...new Set(textOptions(node))],
      };
      if (annotation?.required !== undefined) {
        field.required = annotation.required;
        field.requiredEvidence = 'node annotation';
      } else if (requiredMarker !== optionalMarker) {
        field.required = requiredMarker;
        field.requiredEvidence = 'explicit node-name marker';
      } else if (requiredMarker && optionalMarker) {
        diagnose(node.id, 'CONFLICTING_REQUIRED', 'Required and optional markers conflict; annotate this node.');
      }
      if (field.required === undefined) diagnose(node.id, 'UNKNOWN_REQUIRED', 'No unambiguous required/optional evidence.');
      if (!field.fieldType) diagnose(node.id, 'UNKNOWN_FIELD_TYPE', 'Field type is ambiguous; supply a node annotation.');
      if (field.options.length && !annotation?.options) diagnose(node.id, 'TEXT_OPTIONS', 'Child TEXT values are option candidates, not inferred control semantics.');
      (section?.fields ?? step?.fields ?? ast.fields).push(field);
      if (!step && !section) diagnose(node.id, 'ORPHAN_FIELD', 'Field has no Step or Section ancestor.');
    }
    for (const child of node.children ?? []) visit(child, step, section);
  };
  visit(document);
  for (const id of Object.keys(annotations)) {
    if (!seen.has(id)) diagnose(id, 'UNUSED_ANNOTATION', 'Annotation node was not present in the extracted subtree.');
  }
  if (!ast.steps.length) diagnose(document.id, 'NO_STEPS', 'No Step: nodes were identified; preserve raw metadata and add annotations.');
  return ast;
}

interface TokenState {
  accessToken: string;
  refreshToken: string;
  expiresAt: number;
  scopes: string[];
}
interface StateEntry { binding: string; expiresAt: number }
interface FigmaAuthorization { headers: Record<string, string>; source: 'oauth' | 'pat'; scopes: string[] }
interface FigmaFile {
  name?: string;
  version?: string;
  document?: FigmaNode;
  nodes?: Record<string, { document: FigmaNode; components?: Record<string, unknown> } | null>;
  components?: Record<string, unknown>;
}
export interface FigmaStatus {
  configured: boolean;
  oauthConfigured: boolean;
  authenticated: boolean;
  source: 'oauth' | 'pat' | null;
  scopes: string[];
  error?: string;
  user?: { id: string; handle?: string; email?: string; imgUrl?: string };
}

/** One shared local-workstation account; tokens never leave the backend. */
export class FigmaService {
  private readonly states = new Map<string, StateEntry>();
  private tokenOperation: Promise<void> = Promise.resolve();
  private readonly fetcher: typeof fetch;
  private readonly config: () => FigmaConfig;
  private readonly now: () => number;

  constructor(readonly databasePath: string, options: { fetch?: typeof fetch; config?: () => FigmaConfig; now?: () => number } = {}) {
    this.fetcher = options.fetch ?? ((...args: Parameters<typeof fetch>) => fetch(...args));
    this.config = options.config ?? loadFigmaConfig;
    this.now = options.now ?? Date.now;
  }

  private async database<T>(action: (db: WorkflowDatabase) => Promise<T>): Promise<T> {
    if (this.databasePath !== ':memory:') await mkdir(path.dirname(this.databasePath), { recursive: true });
    const db = await WorkflowDatabase.open(this.databasePath);
    try {
      // OAuth state is additionally encrypted with the client secret: SQLite/WAL/backups contain no plaintext tokens.
      if (this.databasePath !== ':memory:' && process.platform !== 'win32') await chmod(this.databasePath, 0o600);
      return await action(db);
    } finally { await db.close(); }
  }

  private async serialized<T>(action: () => Promise<T>): Promise<T> {
    const previous = this.tokenOperation;
    let release!: () => void;
    this.tokenOperation = new Promise<void>(resolve => { release = resolve; });
    await previous;
    try { return await action(); } finally { release(); }
  }

  private oauthConfig(): FigmaConfig & { clientId: string; clientSecret: string; redirectUri: string } {
    const config = this.config();
    if (!config.clientId || !config.clientSecret || !config.redirectUri) throw new FigmaError('Figma OAuth is not configured.', 503);
    return config as FigmaConfig & { clientId: string; clientSecret: string; redirectUri: string };
  }

  beginLogin(): { url: string; state: string; binding: string } {
    const config = this.oauthConfig();
    for (const [state, entry] of this.states) if (entry.expiresAt <= this.now()) this.states.delete(state);
    if (this.states.size >= MAX_STATES) throw new FigmaError('Too many pending sign-ins. Try again later.', 429);
    const state = randomBytes(32).toString('base64url');
    const binding = randomBytes(32).toString('base64url');
    this.states.set(state, { binding: createHash('sha256').update(binding).digest('hex'), expiresAt: this.now() + STATE_TTL_MS });
    const url = new URL('https://www.figma.com/oauth');
    url.search = new URLSearchParams({
      client_id: config.clientId, redirect_uri: config.redirectUri,
      scope: SCOPES.join(' '), state, response_type: 'code',
    }).toString();
    return { url: url.toString(), state, binding };
  }

  async completeLogin(state: string, binding: string, code?: string): Promise<void> {
    const entry = this.states.get(state);
    this.states.delete(state);
    if (!entry || entry.expiresAt <= this.now() || !binding ||
        entry.binding !== createHash('sha256').update(binding).digest('hex')) {
      throw new FigmaError('Invalid or expired Figma sign-in state.');
    }
    if (!code || code.length > 4096) throw new FigmaError('Figma sign-in was denied or returned no authorization code.');
    await this.serialized(async () => {
      const config = this.oauthConfig();
      const body = await this.tokenRequest('token', { code, grant_type: 'authorization_code', redirect_uri: config.redirectUri });
      await this.saveTokens(this.parseTokens(body));
    });
  }

  private async request(url: string, init: RequestInit, tokenRequest = false): Promise<Record<string, unknown>> {
    let response: Response;
    try {
      response = await this.fetcher(url, { ...init, redirect: 'error', signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS) });
    } catch {
      throw new FigmaError('Figma request timed out or could not be completed.', 502);
    }
    if (!response.ok) {
      // Do not propagate upstream bodies: OAuth errors may echo credentials.
      if (response.status === 429) {
        const retry = response.headers.get('retry-after');
        throw new FigmaError('Figma rate limit reached. Retry later.', 429, retry && /^\d{1,8}$/.test(retry) ? retry : undefined);
      }
      if ([401, 403].includes(response.status)) throw new FigmaError('Figma authorization failed. Check scopes or sign in again.', response.status);
      if (tokenRequest && response.status === 400) throw new FigmaError('Figma authorization expired or was denied. Sign in again.', 401);
      if (response.status === 404) throw new FigmaError('Figma file or node was not found or is not accessible.', 404);
      throw new FigmaError('Figma returned an unsuccessful response.', 502);
    }
    try {
      const body: unknown = await response.json();
      if (!body || typeof body !== 'object' || Array.isArray(body)) throw new Error();
      return body as Record<string, unknown>;
    } catch { throw new FigmaError('Figma returned an invalid JSON response.', 502); }
  }

  private async tokenRequest(endpoint: 'token' | 'refresh', parameters: Record<string, string>): Promise<Record<string, unknown>> {
    const config = this.oauthConfig();
    return this.request(`${config.apiBaseUrl}/oauth/${endpoint}`, {
      method: 'POST',
      headers: {
        Authorization: `Basic ${Buffer.from(`${config.clientId}:${config.clientSecret}`).toString('base64')}`,
        'Content-Type': 'application/x-www-form-urlencoded',
      },
      body: new URLSearchParams(parameters).toString(),
    }, true);
  }

  private parseTokens(body: Record<string, unknown>, previous?: TokenState): TokenState {
    const accessToken = body.access_token;
    const refreshToken = body.refresh_token ?? previous?.refreshToken;
    const expires = body.expires_in;
    if (typeof accessToken !== 'string' || !accessToken || typeof refreshToken !== 'string' || !refreshToken ||
      typeof expires !== 'number' || !Number.isFinite(expires) || expires <= 0 || expires > 365 * 86400) {
      throw new FigmaError('Figma returned an invalid token response.', 502);
    }
    const scopes = typeof body.scope === 'string' ? body.scope.split(/[ ,]+/).filter(Boolean) : previous?.scopes ?? SCOPES;
    return { accessToken, refreshToken, expiresAt: this.now() + expires * 1000, scopes };
  }

  private async saveTokens(tokens: TokenState): Promise<void> {
    const config = this.oauthConfig();
    const salt = randomBytes(32);
    const iv = randomBytes(12);
    const key = Buffer.from(hkdfSync('sha256', config.clientSecret, salt, 'matrix-figma-tokens-v1', 32));
    const cipher = createCipheriv('aes-256-gcm', key, iv);
    const data = Buffer.concat([cipher.update(JSON.stringify(tokens), 'utf8'), cipher.final()]);
    const encrypted = [salt, iv, cipher.getAuthTag(), data].map(part => part.toString('base64')).join('.');
    await this.database(db => db.setSyncState(TOKEN_KEY, encrypted));
  }

  private async readTokens(): Promise<TokenState | undefined> {
    if (!this.config().clientSecret) return undefined;
    const value = await this.database(db => db.getSyncState(TOKEN_KEY));
    if (!value) return undefined;
    try {
      const [salt, iv, tag, data] = value.split('.').map(part => Buffer.from(part, 'base64'));
      const key = Buffer.from(hkdfSync('sha256', this.oauthConfig().clientSecret, salt, 'matrix-figma-tokens-v1', 32));
      const decipher = createDecipheriv('aes-256-gcm', key, iv);
      decipher.setAuthTag(tag);
      const tokens = JSON.parse(Buffer.concat([decipher.update(data), decipher.final()]).toString('utf8')) as TokenState;
      if (!tokens.accessToken || !tokens.refreshToken || !Number.isFinite(tokens.expiresAt) || !Array.isArray(tokens.scopes)) throw new Error();
      return tokens;
    } catch { throw new FigmaError('Stored Figma sign-in cannot be read. Disconnect and sign in again.', 401); }
  }

  private async authorization(): Promise<FigmaAuthorization> {
    return this.serialized(async (): Promise<FigmaAuthorization> => {
      let tokens = await this.readTokens();
      if (tokens) {
        if (tokens.expiresAt <= this.now() + 60_000) {
          try {
            tokens = this.parseTokens(await this.tokenRequest('refresh', { refresh_token: tokens.refreshToken }), tokens);
            await this.saveTokens(tokens);
          } catch (error) {
            if (error instanceof FigmaError && [400, 401, 403].includes(error.status)) await this.deleteTokens();
            throw error;
          }
        }
        return { headers: { Authorization: `Bearer ${tokens.accessToken}` }, source: 'oauth', scopes: tokens.scopes };
      }
      const pat = this.config().personalAccessToken;
      if (pat) return { headers: { 'X-Figma-Token': pat }, source: 'pat', scopes: [] };
      throw new FigmaError('Connect Figma or configure a server-side FIGMA_PERSONAL_ACCESS_TOKEN.', 401);
    });
  }

  private async deleteTokens(): Promise<void> {
    await this.database(db => db.deleteSyncState(TOKEN_KEY));
  }

  async logout(): Promise<void> {
    await this.serialized(async () => { this.states.clear(); await this.deleteTokens(); });
  }

  async status(): Promise<FigmaStatus> {
    const config = this.config();
    const base: FigmaStatus = {
      configured: Boolean(config.clientId || config.personalAccessToken), oauthConfigured: Boolean(config.clientId),
      authenticated: false, source: null, scopes: [],
    };
    if (!config.clientSecret && !config.personalAccessToken) return base;
    let auth: Awaited<ReturnType<FigmaService['authorization']>>;
    try { auth = await this.authorization(); }
    catch (error) {
      if (error instanceof FigmaError && error.status === 401) return { ...base, error: error.message };
      throw error;
    }
    let user: Record<string, unknown>;
    try { user = await this.request(`${config.apiBaseUrl}/me`, { headers: auth.headers }); }
    catch (error) {
      if (error instanceof FigmaError && [401, 403].includes(error.status)) {
        return { ...base, source: auth.source, scopes: auth.scopes, error: error.message };
      }
      throw error;
    }
    if (typeof user.id !== 'string') throw new FigmaError('Figma returned an invalid user.', 502);
    return {
      ...base, authenticated: true, source: auth.source, scopes: auth.scopes,
      user: {
        id: user.id, handle: typeof user.handle === 'string' ? user.handle : undefined,
        email: typeof user.email === 'string' ? user.email : undefined,
        imgUrl: typeof user.img_url === 'string' ? user.img_url : undefined,
      },
    };
  }

  async extract(input: string | FigmaExtractInput, annotations: FigmaAnnotations = {}): Promise<FigmaExtraction> {
    const { fileKey, nodeId } = parseFigmaInput(input);
    validateFigmaAnnotations(annotations);
    const runId = typeof input === 'object' ? input.runId : undefined;
    const workflowNodeId = typeof input === 'object' ? input.workflowNodeId ?? 'figma-extract' : 'figma-extract';
    const supplemental = typeof input === 'object' ? input.supplementalSchema ?? {} : {};
    if (typeof workflowNodeId !== 'string' || !/^[a-zA-Z0-9_.:-]{1,128}$/.test(workflowNodeId)) throw new FigmaError('Invalid workflowNodeId.');
    try { validateSupplemental(supplemental); }
    catch (error) { throw new FigmaError(error instanceof Error ? error.message : 'Invalid supplemental schema.'); }
    if (runId !== undefined && (!Number.isSafeInteger(runId) || runId <= 0)) throw new FigmaError('runId must be a positive integer.');
    const auth = await this.authorization();
    const endpoint = `${this.config().apiBaseUrl}/files/${fileKey}${nodeId ? `/nodes?ids=${encodeURIComponent(nodeId)}` : ''}`;
    const file = await this.request(endpoint, { headers: auth.headers }) as FigmaFile;
    const nodeResult = nodeId ? file.nodes?.[nodeId] : undefined;
    const document = nodeId ? nodeResult?.document : file.document;
    if (!document) throw new FigmaError('Figma node was not found in the response.', 404);
    const ast = compileFigmaAst(document, annotations, nodeResult?.components ?? file.components);
    const result = {
      ...ast, fileKey, nodeId, name: file.name ?? fileKey, version: file.version,
      extractedAt: new Date(this.now()).toISOString(),
    };
    return this.database(async db => {
      if (runId !== undefined && !await db.get('SELECT id FROM workflow_runs WHERE id = ?', [runId])) {
        throw new FigmaError('Workflow run was not found.', 404);
      }
      const actualRunId = runId ?? await db.createRun(`figma:${fileKey}${nodeId ? `#${nodeId}` : ''}`);
      // Normalize optional properties into actual JSON before generic schema/value persistence.
      const data = JSON.parse(JSON.stringify(result)) as typeof result;
      let artifactId: number;
      try { artifactId = await persistJson(db, actualRunId, workflowNodeId, data, supplemental); }
      catch (error) {
        if (error instanceof Error && !('code' in error)) throw new FigmaError(error.message, 422);
        throw error;
      }
      const extraction = { ...data, runId: actualRunId, artifactId };
      await saveArtifact(db, actualRunId, envelope(workflowNodeId, extraction, supplemental),
        revision({ fileKey, nodeId, annotations, supplementalSchema: supplemental }));
      return extraction;
    });
  }
}

const services = new Map<string, FigmaService>();
let defaultDatabasePath = path.resolve('output', 'workflow.db');

/** Register routes once with the same database path used by the workflow runner. */
export function getFigmaService(databasePath = defaultDatabasePath): FigmaService {
  const key = path.resolve(databasePath);
  let service = services.get(key);
  if (!service) { service = new FigmaService(key); services.set(key, service); }
  return service;
}

export function configureFigmaService(databasePath: string): FigmaService {
  defaultDatabasePath = path.resolve(databasePath);
  return getFigmaService(defaultDatabasePath);
}

export async function extractFigma(input: string | FigmaExtractInput, annotations?: FigmaAnnotations): Promise<FigmaExtraction> {
  return getFigmaService(typeof input === 'object' ? input.databasePath : undefined).extract(input, annotations);
}
