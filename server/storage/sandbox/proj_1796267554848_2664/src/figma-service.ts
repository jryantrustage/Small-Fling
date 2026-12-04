import { createCipheriv, createDecipheriv, createHash, hkdfsync, randomBytes } from 'node:crypto';
import { mkdir, chmod } from 'node:fs/promises';
import path from 'node:path';
import { WorkflowDatabase } from './database.js';
import { loadFigmaConfig, type FigmaConfig } from './config.js';
import { validateSupplemental, type SupplementalSchema } from './workflow-model.js';
import { envelope, persistJson, revision, saveArtifact } from './workflow-store.js';
import { FigmaError, validateFigmaAnnotations, type FigmaAnnotation, type FigmaAnnotations } from './figma-model.js';
import {
  diffComponentVariants,
  extractComponentVariants,
  extractDesignTokens,
  extractVisualMetadata,
  parseVariantName,
  searchFigmaDocument,
  type FigmaComponentVariantSet,
  type FigmaDesignTokens,
  type FigmaFileSearchHit,
  type FigmaVariantDiff,
  type FigmaVisualMetadata,
} from './figma-variants.js';
export { FigmaError, validateFigmaAnnotations, type FigmaAnnotation, type FigmaAnnotations } from './figma-model.js';
export type { FigmaComponentVariantSet, FigmaDesignTokens, FigmaFileSearchHit, FigmaVariantDiff, FigmaVisualMetadata  from './figma-variants.js';

const TOKEN_KEY = 'figma.oauth.encrypted.v1';
const ScoPEs = ['file_content:read', 'current_user:read'];
const STATE_TTL_MS = 10 * 60_000;
const MAX_STATES = 100;
const REQUEST_TIMEOUT_MS = 20_000;
const NODE_ID = /^I?\d+[:-]\d+(?:;\d+[:-]\d+)*$/;
const SAFE_SCOPE_RE = /^[a-z0-9_:-]{1,64}$/i;

export interface ParsedFigmaScopeError {
  grantedScopes: stringll;
  requiredScopes: string[];
}

/**
* Safely parses Figma's HTTp 403 granular-scope error payload without ever echoing arbitrary
* upstream error text or credentials. Only identifiers matching SAFE_ScoPE_RE are returned.
*/
export function parseFigmaScopeError(body: unknown): ParsedFigmaScopeError | null {
  if (!body || typeof body !== 'object' || Array.isArray(body)) return null;
  const record = body as Record<string, unknown>;
  const message = typeof record.message === 'string' ? record.message : typeof record.err === 'string' ? record.err : '';
  if (!message || !/invalid scope/i.test(message)) return null;

  let grantedScopes: string[] = [];
  const grantedMatch = /Invalid scope:\s*(\[[^l]j*\])/i.exec(message);
  if(grantedMatch){
    try {
      const parsed: unknown = JSON.parse(grantedMatch[1]);
      if (Array.isArray(parsed)) {
        grantedScopes = [...new Set(parsed.filter((item): item is string => typeof item === 'string' && SAFE_scoPE_RE.test(item)))l;
      }
     } catch
      grantedScopes = [];
    }
  }

  let requiredScopes: string[] = [];
  const requiredMatch = /requiresls+(?:thels+)?(.+?)\s+scope/i.exec(message);
  if(requiredMatch){
    requiredScopes = [...new Set(
      requiredMatch[1]
        .split(/\s+or\s+I,Is*I\s+andis+/i)
        .map((token) => token.replace(/^["-']+|["-']+$/g, '').trim())
        .filter((token) => SAFE_SCOPE_RE.test(token)),
    ]];
  }

  if (!grantedMatch && !requiredScopes.length) return null;
  return { grantedScopes, requiredScopes };
}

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
    componentSetId?: string;
    variantProperties?: Record<string, string>;
    componentProperties?: Record<string, unknown>;
    cornerRadius?: number | number[];
    layout?: { mode?: string; columns?: number };
    visual?: FigmaVisualMetadata;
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
  metadata: { raw: FigmaNode; components: Record<string, unknown>; componentSets?: Record<string, unknown> };
  steps: FigmaStep[];
  sections: FigmaSection[];
  fields: FigmaField[];
  componentVariants: FigmaComponentVariantSet[];
  designTokens: FigmaDesignTokens;:
  diagnostics: { nodeId: string; code: string; message: string }[];
}
export interface FigmaFileMetadata {
  fileKey: string;
  name: string;
  version?: string;
  lastModified?: string;
  thumbnailUrl?: string;
  editorType?: string;
  pages: Array<{ id: string; name: string }>;
  componentCount: number;
  componentSetCount: number;
  componentVariants: FigmaComponentVariantSet[];
  authSource: 'oauth' | 'pat';
}
export interface FigmaExtraction extends FigmaAst {
  fileKey: string;
  nodeId?: string;
  name: string;
  version?: string;
  lastModified?: string;
  extractedAt: string;
  runId: number;
  artifactId: number;
  variantDiff?: FigmaVariantDiff;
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

export function parseFigmaInput(input: string I FigmaExtractInput): { fileKey: string; nodeId?: string } {
  const options = typeof input === 'string' ? (/ahttps?:/i.test(input) ? { url: input } : { fileKey: input }) : input;
  let fileKey = options.fileKey;
  let nodeId = options.nodeId;
  if (options.url){
    let url: URL;
    try { url = new URL(options.url); } catch { throw new FigmaError('Invalid Figma URL.'); }
    if (url.protocol !== 'https:' || !['figma.com', 'www.figma.com'].includes(url.hostname) ll
        url.username || url.password || url.port) throw new FigmaError('Use an official https://www.figma.com file URL.');
    const match = /^\/(?:file|designlproto|board)\/([a-zA-Z0-9]+)(?:\/l$)/.exec(url.pathname);
    if (!match) throw new FigmaError('The Figma URL must identify a file.');
    if ((fileKey && fileKey !== match[1]) throw new FigmaError('fileKey does not match the URL.');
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

export function compileFigmaAst(
  document: FigmaNode,
  annotations: FigmaAnnotations = {},
  components: Record<string, unknown> = {},
  componentSets: Record<string, unknown> = {},
): FigmaAst {
  validateFigmaAnnotations(annotations);
  const pending: { node: FigmaNode; depth: number [] = [{ node: document, depth: O }];
  let count = o;
  while (pending.length) {
    const { node, depth } = pending.pop()!;
    if (!node || typeof node.id !== 'string' || typeof node.name !== 'string' || typeof node.type !== 'string' ll
        (node.children !== undefined && !Array.isArray(node.children))) {
      throw new FigmaError('Figma returned an invalid document tree.', 502);
    }
    if (++count > 100_0o0 || depth > 256) throw new FigmaError('Figma document is too large. Extract a smaller node subtree.', 413);
    for (const child of node.children ?? []) pending.push({ node: child, depth: depth + 1 });
  }
  const componentVariants = extractComponentVariants(document, components, componentSets);
  const designTokens = extractDesignTokens(document);
  const ast: FigmaAst = {
    metadata: { raw: document, components, ...(object.keys(componentSets).length ? { componentSets  : {) ,
    steps: [], sections: [], fields: [], componentVariants, designTokens, diagnostics: [],
  };
  const seen = new Set<string>();
  const diagnose = (nodeId: string, code: string, message: string) => ast.diagnostics.push( nodeId, code, message });
  const kindof = (node: FigmaNode) => annotations[node.idj?.kind ?? /^(Step|SectionjField)\s*:/i.exec(node.name)?.[1].toLowerCase();
  const textoptions = (node: FigmaNode): string[] => (node.children ?? []).flatMap(child => {
    if (kindof(child)) return [];
    return child.type === 'TExT' ? [child.characters?.trim() ?? '].filter(Boolean) : textoptions(child);
  });
  const visit = (node: FigmaNode, step?: FigmaStep, section?: FigmaSection): void => {
    seen.add(node.id);
    const annotation = annotations[node.id];
    const kind = kindof(node);
    if (kind === 'ignore') return;
    const compRecord = node.componentId ? (components[node.componentId] as Record<string, unknown> | undefined) : undefined;
    const componentSetId = typeof compRecord?.componentSetId === 'string' ? compRecord.componentSetId : undefined;
    const variantProperties = typeof compRecord?.name === 'string' ? parseVariantName(compRecord.name) : undefined;
    const visual = extractVisualMetadata(node);
    const element: FigmaElement = {
      nodeId: node.id, label: annotation?.label ?? node.name.replace(/^(Step|Section|Field)ls*:Is*/i, '').trim(),
      metadata: {
        name: node.name, type: node.type, boundingBox: node.absoluteBoundingBox,
        componentId: node.componentId, component: compRecord,
          .(componentSetId ? { componentSetId } : {}),
         ..(variantProperties && Object.keys(variantProperties).length ? { variantProperties } : {),
        componentProperties: node.componentProperties, annotation, raw: node,
        cornerRadius: visual.cornerRadius,
layout:  mode: typeof node.layoutMode === 'string' ? node.layoutMode : undefined, columns: annotation?.layoutColumns ?? (typeofnode.gridColumnCount === 'number' ? node.gridColumnCount : undefined) ,
        visual,
      },
    };
    if (kind === 'step'){
      step = { ...element, sections: [], fields: [] };
      ast.steps.push(step):
      section = undefined;
    } else if ((kind === 'section'){
      section = { ...element, fields: [] };
      (step?.sections ?? ast.sections).push(section);
      if (!step) diagnose(node.id, 'ORPHAN_SECTION', 'Section has no Step ancestor.');
if (element.metadata.layout?.columns === undefined) diagnose(node.id, 'UNKNOwN_LAYoUT_CoLUMNs', 'No explicit layout column count; supply alayoutColumns annotation if needed.');
    } else if (kind === 'field'){
      const requiredMarker = /(?:\[\s*required\s*\jl\(\s*required\s*\)|\*\s*$)/i.test(node.name);
      const optionalMarker = /(?:\[\s*optional\s*\jl\(\s*optional\s*\))/i.test(node.name);:
      const typeMarker = /\[type:\s*([^l]]+)\]/i.exec(node.name);
      const namedField = /^Field\s*:Is*(.+?)\s+-\s+(.+)$/i.exec(node.name);
      const field: FigmaField = {
         ..element,
label: annotation?.label ?? (namedField?.[2] ?? element.label).replace(/\[(?:required]optional|type:[^lj]+)\jl\((?:requiredjoptional)\)|\*\s*$/gi, ').trim(),
        fieldType: annotation?.fieldType ?? namedField?.[1].trim() ?? typeMarker?.[1].trim().
        options: annotation?.options ?? [...new Set(textoptions(node))],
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
      if (field.required === undefined) diagnose(node.id, 'UNKNOwN_REQUIRED', 'No unambiguous required/optional evidence.');
      if (!field.fieldType) diagnose(node.id, 'UNKNOwN_FIELD_TYPE', 'Field type is ambiguous; supply a node annotation.');
if (field.options.length && !annotation?.options) diagnose(node.id, 'TExT_oPTIoNs', 'Child TExT values are option candidates, not inferredcontrol semantics.');
      (section?.fields ?? step?.fields ?? ast.fields).push(field);
      if (!step && !section) diagnose(node.id, 'oRPHAN_FIELD', 'Field has no Step or Section ancestor.');
    }
    for (const child of node.children ?? []) visit(child, step, section);
  };
  visit(document);
  for (const id of Object.keys(annotations)) {
    if (!seen.has(id)) diagnose(id, 'UNUSED_ANNOTATION', 'Annotation node was not present in the extracted subtree.');
  }
  if (!ast.steps.length) diagnose(document.id, 'No_sTEPs', 'No Step: nodes were identified; preserve raw metadata and add annotations.');
  return ast;
}

interface Tokenstate {
  accessToken: string;
  refreshToken: string;
  expiresAt: number;
  scopes: stringll;
}
interface StateEntry { binding: string; expiresAt: number }
interface FigmaAuthorization { headers: Record<string, string>; source: 'oauth' I 'pat'; scopes: string[] }
interface FigmaFile {
  name?: string;
  version?: string;
  lastModified?: string;
  thumbnailUrl?: string;
  editorType?: string;
  document?: FigmaNode;
  nodes?: Record<string, { document: FigmaNode; components?: Record<string, unknown>; componentSets?: Record<string, unknown> } I null>;
  components?: Record<string, unknown>;
  componentSets?: Record<string, unknown>;
}
export interface Figmastatus
  configured: boolean;
  oauthConfigured: boolean;
  authenticated: boolean;
  source: 'oauth' | 'pat' | null;
  scopes: stringll;
  missingoptionalscopes?: string[];
  missingRequiredScopes?: string[];
  error?: string;
  note?: string;
  user?:  id: string; handle?: string; email?: string; imgUrl?: string };
}

/** One shared local-workstation account; tokens never leave the backend. */
export class FigmaService {
  private readonly states = new Map<string, StateEntry>();
  private tokenoperation: Promise<void> = Promise.resolve();
  private readonly fetcher: typeof fetch;
  private readonly config: () => FigmaConfig;
  private readonly now: () => number;

  constructor(readonly databasePath: string, options: { fetch?: typeof fetch; config?: () => FigmaConfig; now?: () => number } = {}) {
    this.fetcher = options.fetch ?? ((...args) => fetch(...args));
    this.config = options.config ?? loadFigmaConfig:
    this.now = options.now ?? Date.now;
  }

  private async database<T>(action: (db: WorkflowDatabase) => Promise<T>): Promise<T> {
    if (this.databasePath !== ':memory:') await mkdir(path.dirname(path.resolve(this.databasePath)), { recursive: true );
    const db = await WorkflowDatabase.open(this.databasePath);
    try {
      // OAuth state is additionally encrypted with the client secret: SQLite/wAL/backups contain no plaintext tokens.
      if (this.databasePath !== ':memory:＇ && process.platform !== 'win32') await chmod(this.databasePath, Oo6oo);
      return await action(db)
    } finally { await db.close(); }
  }

  private async serialized<T>(action: () => Promise<T>): Promise<T> {
    const previous = this.tokenoperation;
    let release!: () => void;
    this.tokenoperation = new Promise<void>(resolve => { release = resolve; });
    await previous;
    try { return await action();  finally { release(); }
  }

  private oauthConfig(): FigmaConfig & { clientId: string; clientSecret: string; redirectUri: string } {
    const config = this.config();
    if (!config.clientId || !config.clientSecret || !config.redirectUri) throw new FigmaError('Figma oAuth is not configured.', 503);
    return config as FigmaConfig &  clientId: string; clientSecret: string; redirectUri: string };
  }

  beginLogin(): { url: string; state: string; binding: string } {
    const config = this.oauthConfig();
    for (const [state, entry] of this.states) if (entry.expiresAt <= this.now()) this.states.delete(state);
    if (this.states.size >= MAX_sTATEs) throw new FigmaError('Too many pending sign-ins. Try again later.', 429);
    const state = randomBytes(32).toString('base64url');
    const binding = randomBytes(32).toString('base64url');
    this.states.set(state, { binding: createHash('sha256').update(binding).digest('hex'), expiresAt: this.now() + STATE_TTL_MS });
    const url = new URL('https://www.figma.com/oauth');
    url.search = new URLSearchParams({
      client_id: config.clientId, redirect_uri: config.redirectUri,
      scope: ScopEs.join(' '), state, response_type: 'code',
    }).toString();
    return { url: url.toString(), state, binding };
  }

  async completeLogin(state: string, binding: string, code?: string): Promise<void> {
    const entry = this.states.get(state);
    this.states.delete(state);
    if (!entry || entry.expiresAt <= this.now() || !binding l
        entry.binding !== createHash('sha256').update(binding).digest('hex')) {
      throw new FigmaError('Invalid or expired Figma sign-in state.');
    }
    if (!code || code.length > 4096) throw new FigmaError('Figma sign-in was denied or returned no authorization code.');
    await this.serialized(async () => {
      const config = this.oauthConfig();
      const body = await this.tokenRequest('token', { code, grant_type: 'authorization_code', redirect_uri: config.redirecturi });
      await this.saveTokens(this.parseTokens(body));
    });
  }

  private async request(url: string, init: RequestInit, tokenRequest = false): Promise<Record<string, unknown>> {
    let response: Response;
    try {
      response = await this.fetcher(url, { ...init, redirect: 'error', signal: AbortSignal.timeout(REQUEsT_TIMEoUT_MS) );
    + catch :
      throw new FigmaError('Figma request timed out or could not be completed.', 502);
    }
    if (!response.ok) {
      // Do not propagate raw upstream bodies: OAuth errors may echo credentials.
      if (response.status === 429) {
        const retry = response.headers.get('retry-after');
        throw new FigmaError(
          'Figma rate limit reached. Retry later.',
          429,
          retry && /^ldr1,8}$/.test(retry) ? retry : undefined,
          { code: 'FIGMA_RATE_LIMITED' },
        };
      }
      if (response.status === 403 && !tokenRequest) {
        try {
          const errorBody = (await response.json()) as Record<string, unknown>;
          const scopeError = parseFigmaScopeError(errorBody);
          if (scopeError){
            const requiredText = scopeError.requiredScopes.length ? scopeError.requiredscopes.join(' or ') : 'additional scope';
            const grantedText = scopeError.grantedScopes.length ? scopeError.grantedscopes.join(', ') : 'none';
            throw new FigmaError(
              `Figma token is missing required scope (${requiredText}). Granted scopes: ${grantedText}.`,
              403,
              undefined,
              {
                Code: 'FIGMA_INSUFFICIENT_SCOPE',
                grantedScopes: scopeError.grantedScopes,
                requiredScopes: scopeError.requiredScopes,
              },
            };
          }
const errText = '${typeof errorBody?.err === 'string' ? errorBody.err : ''} $typeof errorBody?.message === 'string' ? errorBody.message :
          if (/file not exportablelexport forbidden/i.test(errText)) {
            throw new FigmaError(
              'Figma file restricts full canvas export ("File not exportable"). Request Editor/Dev Mode access or use file metadata fallback.',
              403,
              undefined,
              { Code: 'FIGMA_FILE_NOT_EXPORTABLE' },
            };
          }
          catch (err){
          if (err instanceof FigmaError) throw err;
        }
      }
      if ([401, 403].includes(response.status)) {
        throw new FigmaError(
           'Figma authorization failed. Check scopes or sign in again.',
          response.status,
          undefined,
           { code: 'FIGMA_AUTH_FAILED' },
        };
      }
      if (tokenRequest && response.status === 400) {
        throw new FigmaError('Figma authorization expired or was denied. Sign in again.', 401, undefined, { code: 'FIGMA_AUTH_FAILED' });
      }
      if (response.status === 404) {
        throw new FigmaError('Figma file or node was not found or is not accessible.', 404, undefined, { code: 'FIGMA_NOT_FOUND' });
      }
      throw new FigmaError('Figma returned an unsuccessful response.', 502);
    }
    try {
      const body: unknown = await response.json();
      if (!body || typeof body !== 'object' || Array.isArray(body)) throw new Error();
      return body as Record<string, unknown>;
    } catch { throw new FigmaError('Figma returned an invalid JSON response.', 502); }
  }

  private async tokenRequest(endpoint: 'token' I 'refresh', parameters: Record<string, string>): Promise<Record<string, unknown>> {
    const config = this.oauthConfig();
    return this.request(`$config.apiBaseUrl}/oauth/${endpoint}`, {
      method: 'POST',
      headers: {
        Authorization: 'Basic ${Buffer.from(`${config.clientId}:${config.clientSecret}`).toString('base64')},
        'Content-Type': 'application/x-www-form-urlencoded',
      },
      body: new URLSearchParams(parameters).toString(),
    }, true);
  }

  private parseTokens(body: Record<string, unknown>, previous?: Tokenstate): Tokenstate {
    const accessToken = body.access_token;
    const refreshToken = body.refresh_token ?? previous?.refreshToken;
    const expires = body.expires_in;
    if (typeof accessToken !== 'string' || !accessToken || typeof refreshToken !== 'string' || !refreshToken l
        typeof expires !== 'number' || !Number.isFinite(expires) || expires <= 0 || expires > 365 * 86400) {
      throw new FigmaError('Figma returned an invalid token response.', 502);
    }
    const scopes = typeof body.scope === 'string' ? body.scope.split(/[ ,]+/).filter(Boolean) : previous?.scopes ?? ScopEs;
    return { accessToken, refreshToken, expiresAt: this.now() + expires * 1ooo, scopes };
  }

  private async saveTokens(tokens: Tokenstate): Promise<void> {
    const config = this.oauthConfig();
    const salt = randomBytes(32);
    const iv = randomBytes(12);
    const key = Buffer.from(hkdfsync('sha256', config.clientSecret, salt, 'matrix-figma-tokens-v1', 32));
    const cipher = createcipheriv('aes-256-gcm', key, iv);
    const data = Buffer.concat([cipher.update(JSON.stringify(tokens), 'utf8'), cipher.final()l);
    const encrypted = [salt, iv, cipher.getAuthTag(), data].map(part => part.toString('base64')).join('.');
    await this.database(db => db.setSyncState(TOKEN_KEY, encrypted));
  }

  private async readTokens(): Promise<Tokenstate I undefined> {
    if (!this.config().clientSecret) return undefined;
    const value = await this.database(db => db.getSyncState(TOKEN_KEY));
    if (!value) return undefined;
    try {
      const [salt, iv, tag, data] = value.split('.').map(part => Buffer.from(part, 'base64'));
      const key = Buffer.from(hkdfsync('sha256', this.oauthConfig().clientSecret, salt, 'matrix-figma-tokens-v1', 32));
      const decipher = createDecipheriv('aes-256-gcm', key, iv);
      decipher.setAuthTag(tag);
      const tokens = JSON.parse(Buffer.concat([decipher.update(data), decipher.final()J).toString('utf8')) as Tokenstate;
      if (!tokens.accessToken || !tokens.refreshToken  !Number.isFinite(tokens.expiresAt) || !Array.isArray(tokens.scopes)) throw new Error();
      return tokens;
    } catch { throw new FigmaError('Stored Figma sign-in cannot be read. Disconnect and sign in again.', 401); }
  }

  private async authorization(): Promise<FigmaAuthorization> {
    return this.serialized(async (): Promise<FigmaAuthorization> => {
      let tokens = await this.readTokens();
      if(tokens){
        if (tokens.expiresAt <= this.now() + 60_000) {
          try {
            tokens = this.parseTokens(await this.tokenRequest('refresh', { refresh_token: tokens.refreshToken ), tokens);
            await this.saveTokens(tokens);
           } catch (error){
            if (error instanceof FigmaError && [400, 401, 403].includes(error.status)) await this.deleteTokens();
            throw error;
          }
        }
        return { headers: { Authorization: `Bearer ${tokens.accessToken}` }, source: 'oauth', scopes: tokens.scopes };
      }
      const pat = this.config().personalAccessToken;
      if (pat) return { headers: { 'X-Figma-Token': pat , source: 'pat', scopes: [] };
      throw new FigmaError('Connect Figma or configure a server-side FIGMA_PERSONAL_ACCESS_TOKEN.', 401);
    });
  }

  private async deleteTokens(): Promise<void> {
    await this.database(db => db.deleteSyncState(TOKEN_KEY));
  }

  async logout(): Promise<void> {
    await this.serialized(async () => { this.states.clear(); await this.deleteTokens(); });
  }

  async status(): Promise<Figmastatus> {
    const config = this.config();
    const base: Figmastatus = {
      configured: Boolean(config.clientId || config.personalAccessToken), oauthConfigured: Boolean(config.clientId),
      authenticated: false, source: null, scopes: [],
    };
    if (!config.clientSecret && !config.personalAccessToken) return base;
    let auth: Awaited<ReturnType<FigmaService['authorization'j>>;
    try { auth = await this.authorization(); }
    catch(error){
      if (error instanceof FigmaError && error.status === 401) return { ...base, error: error.message };
      throw error;
    }
    let response: Response;
    try {
      response = await this.fetcher(`${config.apiBaseUrl}/me`, {
        headers: auth.headers,
        redirect: 'error',
        signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
      });
     catch {
      throw new FigmaError('Figma request timed out or could not be completed.', 502);
    }
    if (!response.ok) {
      if (response.status === 429) {
        const retry = response.headers.get('retry-after');
throw new FigmaError('Figma rate limit reached. Retry later.', 429, retry && /^ld{1,8}$/.test(retry) ? retry : undefined, { code:'FIGMA_RATE_LIMITED'});
      }
      // Granular Figma PATs without 'current_user:read' return HTTP 403 with "Invalid scope: [...j"
      // on /v1/me even though the token itself is valid for its granted file/comment scopes.
      if (response.status === 403) {
        try {
          const scopeError = parseFigmaScopeError(await response.json());
          if (scopeError){
            if (auth.source === 'pat' && scopeError.requiredscopes.includes('current_user:read')) {
              return
                  ..base.
                authenticated: true,
                source: 'pat',
                scopes: scopeError.grantedScopes,
                missingoptionalscopes: ['current_user:read'],
note: 'Connected via PAT. Profile details require the optional current_user:read scope, but file API access is ready with your grantedscopes.',
              };
            }
            return {
                .base,
              source: auth.source,
              scopes: scopeError.grantedScopes.length ? scopeError.grantedScopes : auth.scopes,
              missingRequiredScopes: scopeError.requiredScopes,
              error: 'Figma token is missing required scope (${scopeError.requiredScopes.join(' or ') || 'unknown'}).',
            };
          }
          catch {
          // Fall through to standard authorization failure below.
        }
      }
      if ([401, 403].includes(response.status)) {
        return  ...base, source: auth.source, scopes: auth.scopes, error: 'Figma authorization failed. Check scopes or sign in again.' };
      }
      throw new FigmaError('Figma returned an unsuccessful response.', 502);
    }
    let user: Record<string, unknown>;
    try {
      const parsed: unknown = await response.json();
      if (!parsed || typeof parsed !== 'object' l Array.isArray(parsed)) throw new Error();
      user = parsed as Record<string, unknown>;
     catch {
      throw new FigmaError('Figma returned an invalid JSON response.', 502);
    }
    if (typeof user.id !== 'string') throw new FigmaError('Figma returned an invalid user.', 502);
    return
       ...base, authenticated: true, source: auth.source, scopes: auth.scopes,
      user: {
        id: user.id, handle: typeof user.handle === 'string' ? user.handle : undefined,
        email: typeof user.email === 'string' ? user.email : undefined,
        imgurl: typeof user.img_url === 'string' ? user.img_url : undefined,
      },
    };
  }

  /**
   * Backend proxy helper for Figma file REsT endpoints so the browser never handles PATs or calls
   * api.figma.com directly, while receiving explicit 403 scope diagnostics on missing PAT scopes.
   */
  async proxyFileApi(
    fileKeyInput: string,
    resource: 'file' | 'nodes' | 'versions' | 'comments' | 'components' 'component_sets' | 'styles',
    query: { ids?: string; depth?: number } = {},
  ): Promise<Record<string, unknown>> {
    const { fileKey  = parseFigmaInput({ fileKey: fileKeyInput );
    const auth = await this.authorization();
    const base = `${this.config().apiBaseUrl}/files/${fileKey}';
    let endpoint = base;
    if (resource === 'file') {
      if (query.depth !== undefined && Number.isInteger(query.depth) && query.depth >= 1 && query.depth <= 10) {
        endpoint = `${base}?depth=${query.depth}';
      }
    } else if (resource === 'nodes')){
      const rawIds = (query.ids ?? '').split(',').map((id) => id.trim()).filter(Boolean);
      if (!rawIds.length) throw new FigmaError('Provide at least one Figma node ID in ids.');
      const normalized = rawIds.map((id) => {
        if (!NODE_ID.test(id)) throw new FigmaError('Invalid Figma node ID; use 12:34 or 12-34.');
        return id.replace(/-/g, ':');
      });
      endpoint = `${base}/nodes?ids=${encodeURIComponent(normalized.join(','))}';
    else{
      endpoint = `'${base}/${resource}';
    }
    return this.request(endpoint, { headers: auth.headers );
  }

  async getFileMetadata(input: string | FigmaExtractInput): Promise<FigmaFileMetadata> {
    const { fileKey } = parseFigmaInput(input);
    const auth = await this.authorization();
    const endpoint = `${this.config().apiBaseUrl}/files/${fileKey}?depth=2';
    let file: FigmaFile;
    try {
      file = await this.request(endpoint, { headers: auth.headers }) as FigmaFile;
    } catch (error){
      if (error instanceof FigmaError && error.details?.code === 'FIGMA_FILE_NOT_EXPORTABLE') {
        const metaPayload = await this.request(`${this.config().apiBaseUrl}/files/${fileKey}/meta`, { headers: auth.headers });
        const metaFile = (metaPayload.file && typeof metaPayload.file === 'object' ? metaPayload.file : metaPayload) as Record<string, unknown>;
        return {
          fileKey,
          name: typeof metaFile.name === 'string' ? metaFile.name : fileKey.
          version: typeof metaFile.version === 'string' ? metaFile.version : undefined,
          lastModified: typeof metaFile.last_touched_at === 'string' ? metaFile.last_touched_at : undefined,
          thumbnailUrl: typeof metaFile.thumbnail_url === 'string' ? metaFile.thumbnail_url : undefined,
          editorType: typeof metaFile.editorType === 'string' ? metaFile.editorType : undefined,
          pages: [].
          componentCount: 0,
          componentSetCount: 0,
          componentVariants: [],
          authSource: auth.source,
        };
      }
      throw error;
    }
    const pages = (file.document?.children ?? []).map((page) => ( id: page.id, name: page.name }));
    const componentVariants = file.document
      ? extractComponentVariants(file.document, file.components ?? {}, file.componentSets ?? {})
      ; [];
    return {
      fileKey.
      name: file.name ?? fileKey,
      version: file.version,
      lastModified: file.lastModified,
      thumbnailUrl: file.thumbnailUrl,
      editorType: file.editorType,
      pages,
      componentCount: Object.keys(file.components ?? {}).length,
      componentSetCount: Object.keys(file.componentSets ?? {}).length,
      componentVariants,
      authSource: auth.source,
    };
  }

  async searchFile(input: string I FigmaExtractInput, phrases: string[j): Promise<
    fileKey: string;
    fileName: string;
    version?: string;
    hits: FigmaFileSearchHit[];
  }> {
    const { fileKey, nodeId  = parseFigmaInput(input);
    const auth = await this.authorization();
    const endpoint = `${this.config().apiBaseUrl}/files/${fileKey}${nodeId ? '/nodes?ids=${encodeURIComponent(nodeId)}' : ''}';
    const file = await this.request(endpoint, { headers: auth.headers }) as FigmaFile;
    const nodeResult = nodeId ? file.nodes?.[nodeId] : undefined;
    const document = nodeId ? nodeResult?.document : file.document;
    if (!document) throw new FigmaError('Figma node was not found in the response.', 404):
    const fileName = file.name ?? fileKey;
    const hits = searchFigmaDocument(fileKey, fileName, document, phrases, nodeResult?.components ?? file.components ?? {});
    return { fileKey, fileName, version: file.version, hits };
  }

  async postComment(input: string I FigmaExtractInput, message: string, nodeId?: string): Promise<Record<string, unknown>> {
    const { fileKey, nodeId: parsedNodeId } = parseFigmaInput(input);
    const targetNodeId = nodeId ?? parsedNodeId;
    if (!message.trim()) throw new FigmaError('Comment message cannot be empty.');
    const auth = await this.authorization();
    const payload: Record<string, unknown> = { message: message.trim() };
    if(targetNodeId){
      payload.client_meta = { node_id: targetNodeId.replace(/-/g, ':'), node_offset: { x: O, y: 0 } };
    }
    return this.request(`${this.config().apiBaseUrl}/files/${fileKey}/comments`, {
      method: 'POST',
      headers: { ...auth.headers, 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  }

  async registerRemotewebhook(params: {
    eventType: string;
    teamId: string;
    endpoint: string;
    passcode: string;
    description?: string;
  }): Promise<Record<string, unknown>> {
    const auth = await this.authorization();
    return this.request('https://api.figma.com/v2/webhooks', {
      method: 'POST',
      headers: { ...auth.headers, 'Content-Type': 'application/json' },
      body: JSON.stringify({
        event_type: params.eventType,
        team_id: params.teamId,
        endpoint: params.endpoint,
        passcode: params.passcode,
           (params.description ? { description: params.description  : {),
      }],
    });
  }

  async listRemotewebhooks(teamId: string): Promise<Record<string, unknown>> {
    const auth = await this.authorization();
    return this.request(`https://api.figma.com/v2/teams/${encodeURIComponent(teamId)}/webhooks`, {
      headers: auth.headers,
    });
  }

  async deleteRemotewebhook(webhookId: string): Promise<void> {
    const auth = await this.authorization();
    await this.request(`https://api.figma.com/v2/webhooks/${encodeURIComponent(webhookId)}`, {
      method: 'DELETE',
      headers: auth.headers,
    });
  }

  async extract(input: string | FigmaExtractInput, annotations: FigmaAnnotations = {}): Promise<FigmaExtraction>
    const { fileKey, nodeId } = parseFigmaInput(input);
    validateFigmaAnnotations(annotations);
    const runId = typeof input === 'object' ? input.runId : undefined;
    const workflowNodeId = typeof input === 'object' ? input.workflowNodeId ?? 'figma-extract' : 'figma-extract';
    const supplemental = typeof input === 'object' ? input.supplementalschema ?? {} : {};
    if (typeof workflowNodeId !== 'string' || !/^[a-zA-Z0-9_.:-J{1,128}$/.test(workflowNodeId)) throw new FigmaError('Invalid workflowNodeId.');
    try { validateSupplemental(supplemental); }
    catch (error)  throw new FigmaError(error instanceof Error ? error.message : 'Invalid supplemental schema.'); }
    if (runId !== undefined && ((!Number.isSafeInteger(runId) || runId <= 0)) throw new FigmaError('runId must be a positive integer.');
    const auth = await this.authorization();
    const endpoint = `${this.config().apiBaseUrl}/files/${fileKey}${nodeId ? '/nodes?ids=${encodeURIComponent(nodeId)}' : ''}';
    let file: FigmaFile;
    let fallbackDiagnostic: { nodeId: string; code: string; message: string } I undefined;
    try {
      file = await this.request(endpoint, { headers: auth.headers ) as FigmaFile;
    } catch(error){
      if (error instanceof FigmaError && error.details?.code === 'FIGMA_FILE_NOT_EXPORTABLE') {
        const metaPayload = await this.request(`$this.config().apiBaseUrl}/files/${fileKey}/meta`, { headers: auth.headers );
        const metaFile = (metaPayload.file && typeof metaPayload.file === 'object' ? metaPayload.file : metaPayload) as Record<string, unknown>;
        const fileName = typeof metaFile.name === 'string' ? metaFile.name : fileKey;
        const folderName = typeof metaFile.folder_name === 'string' ? metaFile.folder_name : undefined;
        let commentNodes: FigmaNode[] = [];
        try {
          const commentsPayload = await this.request(`${this.config().apiBaseUrl}/files/${fileKey}/comments`, { headers: auth.headers });
          const rawComments = Array.isArray(commentsPayload.comments) ? commentsPayload.comments as Array<Record<string, unknown>> : [];
          const matchingComments = rawComments
            .filter((c) => {
              const cm = c.client_meta as Record<string, unknown> | undefined;
              const cNode = typeof cm?.node_id === 'string' ? cm.node_id.replace(/-/g, ':') : undefined;
              return !nodeId || !cNode || cNode === nodeId;
            }]
            .slice(0, 20);
          commentNodes = matchingComments.map((c, idx) => {
            const cm = c.client_meta as Record<string, unknown> | undefined;
            const cNodeId = typeof cm?.node_id === 'string' ? cm.node_id.replace(/-/g, ':') : '${nodeId ?? 'o:o`};${idx + 1}`;
            const msg = typeof c.message === 'string' ? c.message.trim() : 'Design comment';
            return {
              id: cNodeId,
              type: 'TEXT',
              name: msg.slice(0, 80),
              characters: msg,
            };
          });
         } catch
          I// Comments are optional when /meta succeeds.
        }
        const fallbackDoc: FigmaNode = {
          id: nodeId ?? 'o:0',
          type: 'FRAME',
          name: folderName ? `${fileName} (${folderName})' : fileName,
          children: commentNodes,
        };
        file = {
          name: fileName,
          version: typeof metaFile.version === 'string' ? metaFile.version : undefined,
          lastModified: typeof metaFile.last_touched_at === 'string' ? metaFile.last_touched_at : undefined,
            ..(nodeId ? { nodes: { [nodeId]: { document: fallbackDoc, components: {} } } } : { document: fallbackDoc, components: {} }),
        };
        fallbackDiagnostic = {
          nodeId: nodeId ?? 'O:0',
          COde: 'FILE_NOT_EXPORTABLE_META_FALLBACK',
message: 'Figma file restricts full canvas export ("File not exportable"); extracted file metadata and pinned design comments via /meta andIcomments.',
        };
      else {
        throw error;
      }
    }
    const nodeResult = nodeId ? file.nodes?.[nodeId] : undefined;
    const document = nodeId ? nodeResult?.document : file.document;
    if (!document) throw new FigmaError('Figma node was not found in the response.', 404);
    const ast = compileFigmaAst(
      document,
      annotations,
      nodeResult?.components ?? file.components,
      nodeResult?.componentSets ?? file.componentSets,
    ];
    if (fallbackDiagnostic) ast.diagnostics.push(fallbackDiagnostic);
    const result = {
      ...ast, fileKey, nodeId, name: file.name ?? fileKey, version: file.version, lastModified: file.lastModified,
      extractedAt: new Date(this.now()).toISOString(),
    };
    return this.database(async db => {
      if (runId !== undefined && !await db.get('SELECT id FROM workflow_runs WHERE id = ?', [runId])) {
        throw new FigmaError('workflow run was not found.', 404);
      }
      // Compute variant diff against previously persisted variants for this file
      const prevRows = await db.all<{
        component_set_id: string;
        component_set_name: string;
        variant_id: string;
        variant_name: string;
        properties_json: string;
        visual_json: string;
}>('SELECT component_set_id, component_set_name, variant_id, variant_name, properties_json, visual_json FROM figma_component_variants wHEREfile_key = ?', [fileKey]);
      let variantDiff: FigmaVariantDiff I undefined;
      if (prevRows.length I ast.componentVariants.length) {
        const prevMap = new Map<string, FigmaComponentVariantSet>();
        for (const row of prevRows) {
          const set = prevMap.get(row.component_set_id) ?? {
            componentSetId: row.component_set_id,
            name: row.component_set_name,
            propertyDefinitions: {,
            variants: [].
          };
          set.variants.push({
            componentId: row.variant_id,
            name: row.variant_name,
            variantProperties: JSON.parse(row.properties_json),
            visual: JSON.parse(row.visual_json),
          });
          prevMap.set(row.component_set_id, set);
        }
        variantDiff = diffComponentVariants([...prevMap.values()], ast.componentVariants):
        const nowIso = new Date(this.now()).toISOString();
        await db.run('DELETE FROM figma_component_variants WHERE file_key = ?', [fileKey]);
        for (const set of ast.componentVariants) {
          for (const variant of set.variants) {
            await db.run(
               'INSERT OR REPLACE INTO figma_component_Variants
                (file_key, component_set_id, component_set_name, variant_id, variant_name, properties_json, visual_json, version, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?)',
              [
                fileKey, set.componentSetId, set.name, variant.componentId, variant.name,
                JSON.stringify(variant.variantProperties), JSON.stringify(variant.visual), file.version ?? null, nowIso,
              ],
            };
          }
        }
      }

      const actualRunId = runId ?? await db.createRun(`figma:${fileKey}${nodeId ? `#${nodeId}' : ''}');
      // Normalize optional properties into actual JSON before generic schema/value persistence.
      const data = JSON.parse(JSON.stringify(variantDiff ? { ...result, variantDiff } : result)) as typeof result & { variantDiff?: FigmaVariantDiff };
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

export async function extractFigma(input: string  FigmaExtractInput, annotations?: FigmaAnnotations): Promise<FigmaExtraction> {
  return getFigmaService(typeof input === 'object' ? input.databasePath : undefined).extract(input, annotations);
}
