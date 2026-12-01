import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { mkdir, rm } from 'node:fs/promises';
import { get as httpGet } from 'node:http';
import type { AddressInfo } from 'node:net';
import path from 'node:path';
import test from 'node:test';
import express from 'express';
import { loadFigmaConfig } from './config.js';
import { WorkflowDatabase } from './database.js';
import { registerFigmaRoutes } from './figma-routes.js';
import {
  compileFigmaAst, configureFigmaService, extractFigma, FigmaError, FigmaService,
  parseFigmaInput, validateFigmaAnnotations, type FigmaNode,
} from './figma-service.js';

const config = () => loadFigmaConfig({
  FIGMA_CLIENT_ID: 'test-client', FIGMA_CLIENT_SECRET: 'test-client-secret',
  FIGMA_REDIRECT_URI: 'http://localhost:3000/auth/figma/callback',
});
const patConfig = () => loadFigmaConfig({ FIGMA_PAT: 'test-pat' });
const json = (body: unknown, status = 200, headers?: HeadersInit) => new Response(JSON.stringify(body), { status, headers });
const mockFetch = (handler: (url: string, init: RequestInit) => Response | Promise<Response>): typeof fetch =>
  async (input, init) => handler(String(input), init ?? {});
const tokens = (extra: Record<string, unknown> = {}) => ({
  access_token: 'oauth-access-secret', refresh_token: 'oauth-refresh-secret',
  expires_in: 3600, scope: 'file_content:read current_user:read', ...extra,
});
const document: FigmaNode = {
  id: '0:0', type: 'DOCUMENT', name: 'Document',
  children: [{
    id: '1:0', type: 'FRAME', name: 'Step: Checkout',
    children: [{
      id: '2:0', type: 'FRAME', name: 'Section: Address',
      children: [{
        id: '3:0', type: 'INSTANCE', name: 'Field: Country [type: select] [required]', componentId: '99:0',
        absoluteBoundingBox: { x: 5, y: 10, width: 100, height: 40 },
        componentProperties: { variant: { value: 'Default' } },
        children: [
          { id: '3:1', type: 'TEXT', name: 'Option', characters: 'Canada' },
          { id: '3:2', type: 'FRAME', name: 'Options', children: [{ id: '3:3', type: 'TEXT', name: 'Option', characters: 'USA' }] },
        ],
      }, { id: '4:0', type: 'FRAME', name: 'Field: Postal code' }],
    }],
  }],
};
const figmaFile = () => ({ name: 'Checkout design', version: 'v1', document, components: { '99:0': { name: 'Country picker' } } });

async function fixture(action: (databasePath: string) => Promise<void>): Promise<void> {
  const directory = path.resolve(`.figma-test-${randomUUID()}`);
  await mkdir(directory);
  try { await action(path.join(directory, 'workflow.db')); }
  finally { await rm(directory, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 }); }
}

async function signIn(service: FigmaService): Promise<void> {
  const login = service.beginLogin();
  await service.completeLogin(login.state, login.binding, 'test-code');
}

test('configuration is optional, lazy, trimmed, and defaults to the official API', () => {
  assert.deepEqual(loadFigmaConfig({}), {
    apiBaseUrl: 'https://api.figma.com/v1', clientId: undefined, clientSecret: undefined,
    redirectUri: undefined, personalAccessToken: undefined,
  });
  assert.equal(loadFigmaConfig({ FIGMA_PAT: '  server-only  ' }).personalAccessToken, 'server-only');
  assert.equal(loadFigmaConfig({ FIGMA_API_BASE_URL: 'https://api.figma.com/' }).apiBaseUrl, 'https://api.figma.com/v1');
});

test('configuration rejects partial OAuth credentials without echoing secrets', () => {
  for (const env of [
    { FIGMA_CLIENT_ID: 'id' }, { FIGMA_CLIENT_SECRET: 'do-not-echo' },
    { FIGMA_CLIENT_ID: 'id', FIGMA_REDIRECT_URI: 'http://localhost:3000/auth/figma/callback' },
  ]) {
    assert.throws(() => loadFigmaConfig(env), error => error instanceof Error && !error.message.includes('do-not-echo'));
  }
});

test('configuration accepts only exact loopback callback URLs', () => {
  const base = { FIGMA_CLIENT_ID: 'id', FIGMA_CLIENT_SECRET: 'secret' };
  for (const uri of [
    'https://example.com/auth/figma/callback', 'http://localhost.evil.test/auth/figma/callback',
    'http://user:pass@localhost/auth/figma/callback', 'http://localhost/callback',
    'http://localhost/auth/figma/callback?x=1', 'http://localhost/auth/figma/callback#fragment', 'not-a-url',
  ]) assert.throws(() => loadFigmaConfig({ ...base, FIGMA_REDIRECT_URI: uri }));
  for (const host of ['localhost', '127.0.0.1', '[::1]']) {
    const uri = `http://${host}:3000/auth/figma/callback`;
    assert.equal(loadFigmaConfig({ ...base, FIGMA_REDIRECT_URI: uri }).redirectUri, uri);
  }
});

test('configuration cannot forward credentials to alternate API origins or paths', () => {
  for (const url of [
    'https://evil.test', 'http://api.figma.com', 'https://api.figma.com.evil.test',
    'https://user:secret@api.figma.com', 'https://api.figma.com/v1?token=secret',
    'https://api.figma.com/v1#fragment', 'https://api.figma.com/v2', 'not-a-url',
  ]) assert.throws(() => loadFigmaConfig({ FIGMA_API_BASE_URL: url }));
});

test('file inputs validate official URLs, file keys, and normalize node-id', () => {
  assert.deepEqual(parseFigmaInput('AbC123'), { fileKey: 'AbC123', nodeId: undefined });
  for (const type of ['file', 'design', 'proto', 'board']) {
    assert.deepEqual(parseFigmaInput(`https://www.figma.com/${type}/AbC123/title?node-id=12-34`), { fileKey: 'AbC123', nodeId: '12:34' });
  }
  assert.deepEqual(parseFigmaInput({ fileKey: 'AbC123', nodeId: '12:34' }), { fileKey: 'AbC123', nodeId: '12:34' });
  assert.deepEqual(parseFigmaInput({ fileKey: 'AbC123', nodeId: 'I12-34;56-78' }), { fileKey: 'AbC123', nodeId: 'I12:34;56:78' });
  for (const input of [
    'https://evil.test/design/AbC123', 'http://figma.com/file/AbC123', 'https://figma.com.evil.test/file/AbC123',
    'https://user:secret@figma.com/file/AbC123', 'https://figma.com:444/file/AbC123',
    'https://figma.com/community/AbC123', '../secrets', 'AbC123?evil=1',
    { fileKey: 'abc', nodeId: '../bad' }, { fileKey: 'wrong', url: 'https://figma.com/file/right' },
  ]) assert.throws(() => parseFigmaInput(input), FigmaError);
});

test('AST preserves hierarchy, text options, required evidence, bounds, component and raw metadata', () => {
  const ast = compileFigmaAst(document, {}, figmaFile().components);
  assert.equal(ast.metadata.raw, document);
  assert.equal(ast.steps[0].label, 'Checkout');
  const section = ast.steps[0].sections[0];
  assert.equal(section.label, 'Address');
  const [country, postal] = section.fields;
  assert.equal(country.required, true);
  assert.equal(country.requiredEvidence, 'explicit node-name marker');
  assert.equal(country.fieldType, 'select');
  assert.deepEqual(country.options, ['Canada', 'USA']);
  assert.deepEqual(country.metadata.boundingBox, { x: 5, y: 10, width: 100, height: 40 });
  assert.deepEqual(country.metadata.component, { name: 'Country picker' });
  assert.deepEqual(country.metadata.componentProperties, { variant: { value: 'Default' } });
  assert.equal(country.metadata.raw.name, 'Field: Country [type: select] [required]');
  assert.equal(postal.required, undefined);
  assert.equal(postal.fieldType, undefined);
  assert(ast.diagnostics.some(item => item.nodeId === postal.nodeId && item.code === 'UNKNOWN_REQUIRED'));
  assert(ast.diagnostics.some(item => item.code === 'TEXT_OPTIONS'));
});

test('annotations resolve semantics by node ID without guessing and diagnose unused overrides', () => {
  const ast = compileFigmaAst(document, {
    '4:0': { fieldType: 'text', required: false, label: 'ZIP', options: [], description: 'Supplemental specification' },
    '3:0': { required: false, options: ['France'] },
    '9:9': { kind: 'field' },
  });
  const [country, postal] = ast.steps[0].sections[0].fields;
  assert.equal(country.required, false);
  assert.deepEqual(country.options, ['France']);
  assert.equal(postal.required, false);
  assert.equal(postal.requiredEvidence, 'node annotation');
  assert.equal(postal.label, 'ZIP');
  assert.equal(postal.metadata.annotation?.description, 'Supplemental specification');
  assert(ast.diagnostics.some(item => item.code === 'UNUSED_ANNOTATION'));
  assert(!ast.diagnostics.some(item => item.nodeId === '4:0' && item.code === 'UNKNOWN_REQUIRED'));
});

test('annotations can identify unnamed controls or ignore a subtree; orphan fields remain visible', () => {
  const ast = compileFigmaAst({
    id: '0:0', name: 'Root', type: 'DOCUMENT', children: [
      { id: '1:0', name: 'Frame 1', type: 'FRAME' },
      { id: '2:0', name: 'Section: Unparented', type: 'FRAME', children: [{ id: '3:0', name: 'Field: Hidden', type: 'FRAME' }] },
    ],
  }, { '1:0': { kind: 'field', required: true }, '2:0': { kind: 'ignore' } });
  assert.equal(ast.fields[0].nodeId, '1:0');
  assert.equal(ast.sections.length, 0);
  assert(ast.diagnostics.some(item => item.code === 'ORPHAN_FIELD'));
  assert(ast.diagnostics.some(item => item.code === 'NO_STEPS'));
  assert.equal(ast.metadata.raw.name, 'Root');
});

test('required/optional markers never imply a default and conflicting evidence is diagnosed', () => {
  for (const [name, expected] of [
    ['Field: A*', true], ['Field: B (optional)', false], ['Field: C', undefined],
    ['Field: D [required] (optional)', undefined],
  ] as const) {
    const ast = compileFigmaAst({ id: '1:1', type: 'FRAME', name });
    assert.equal(ast.fields[0].required, expected);
    if (name.includes('D')) assert(ast.diagnostics.some(item => item.code === 'CONFLICTING_REQUIRED'));
  }
});

test('annotation validation rejects malformed overrides', () => {
  for (const value of [null, [], 'wrong', { invalid: {} }, { '1:2': [] }, { '1:2': { required: 'yes' } },
    { '1:2': { options: [2] } }, { '1:2': { kind: 'button' } }, { '1:2': { label: 42 } }]) {
    assert.throws(() => validateFigmaAnnotations(value), FigmaError);
  }
});

test('compiler rejects malformed or excessively nested API documents safely', () => {
  assert.throws(() => compileFigmaAst({ id: '0:0' } as FigmaNode), /invalid document/);
  const root: FigmaNode = { id: '0:0', type: 'DOCUMENT', name: 'Root' };
  let leaf = root;
  for (let index = 1; index < 260; index++) {
    const child = { id: `0:${index}`, type: 'FRAME', name: 'Nested' };
    leaf.children = [child];
    leaf = child;
  }
  assert.throws(() => compileFigmaAst(root), (error: unknown) => error instanceof FigmaError && error.status === 413);
});

test('OAuth state is browser-bound, one-use, expiring and bounded', async () => {
  let now = 1000;
  const service = new FigmaService('unused.db', {
    config, now: () => now, fetch: mockFetch(() => { throw new Error('Must not exchange invalid state'); }),
  });
  const login = service.beginLogin();
  const url = new URL(login.url);
  assert.equal(url.origin, 'https://www.figma.com');
  assert.equal(url.searchParams.get('scope'), 'file_content:read current_user:read');
  assert.equal(url.searchParams.get('redirect_uri'), config().redirectUri);
  await assert.rejects(service.completeLogin(login.state, 'wrong-binding', 'code'), /state/);
  await assert.rejects(service.completeLogin(login.state, login.binding, 'code'), /state/);
  const denied = service.beginLogin();
  await assert.rejects(service.completeLogin(denied.state, denied.binding), /denied/);
  await assert.rejects(service.completeLogin(denied.state, denied.binding, 'code'), /state/);
  const expired = service.beginLogin();
  now += 10 * 60_000;
  await assert.rejects(service.completeLogin(expired.state, expired.binding, 'code'), /state/);
  for (let i = 0; i < 100; i++) service.beginLogin();
  assert.throws(() => service.beginLogin(), (error: unknown) => error instanceof FigmaError && error.status === 429);
  now += 10 * 60_000;
  assert.doesNotThrow(() => service.beginLogin());
});

test('OAuth tokens are persisted encrypted, survive restart, and status exposes only sanitized identity/scopes', async () => fixture(async databasePath => {
  const fetcher = mockFetch((url, init) => {
    assert.equal(init.redirect, 'error');
    assert(init.signal);
    if (url.endsWith('/oauth/token')) {
      assert.equal(init.method, 'POST');
      assert(new Headers(init.headers).get('authorization')?.startsWith('Basic '));
      assert.equal(new URLSearchParams(String(init.body)).get('code'), 'test-code');
      return json(tokens());
    }
    assert.equal(new Headers(init.headers).get('authorization'), 'Bearer oauth-access-secret');
    return json({ id: 'user-id', handle: 'Designer', email: 'designer@example.test', access_token: 'must-not-leak' });
  });
  const service = new FigmaService(databasePath, { config, fetch: fetcher });
  await signIn(service);
  const db = await WorkflowDatabase.open(databasePath);
  try {
    const row = await db.get<{ value: string }>('SELECT value FROM catalog.settings WHERE key LIKE ?', ['figma.oauth%']);
    assert(row);
    for (const secret of ['oauth-access-secret', 'oauth-refresh-secret', 'test-client-secret']) assert(!row.value.includes(secret));
  } finally { await db.close(); }
  const restarted = new FigmaService(databasePath, { config, fetch: fetcher });
  const status = await restarted.status();
  assert.equal(status.authenticated, true);
  assert.equal(status.source, 'oauth');
  assert.equal(status.user?.handle, 'Designer');
  assert.deepEqual(status.scopes, ['file_content:read', 'current_user:read']);
  assert(!JSON.stringify(status).includes('must-not-leak'));
  assert(!JSON.stringify(status).includes('oauth-access-secret'));
  await restarted.logout();
  assert.equal((await restarted.status()).authenticated, false);
}));

test('concurrent requests refresh once and persist rotated refresh tokens', async () => fixture(async databasePath => {
  let now = 1000;
  let refreshes = 0;
  const service = new FigmaService(databasePath, {
    config, now: () => now,
    fetch: mockFetch((url, init) => {
      if (url.endsWith('/oauth/token')) return json(tokens());
      if (url.endsWith('/oauth/refresh')) {
        const refreshToken = new URLSearchParams(String(init.body)).get('refresh_token');
        assert.equal(refreshToken, refreshes === 0 ? 'oauth-refresh-secret' : 'rotated-refresh-secret');
        refreshes++;
        return json(tokens({ access_token: `renewed-${refreshes}`, refresh_token: 'rotated-refresh-secret' }));
      }
      assert.equal(new Headers(init.headers).get('authorization'), `Bearer renewed-${refreshes}`);
      return json({ id: 'user' });
    }),
  });
  await signIn(service);
  now += 3600_000;
  await Promise.all([service.status(), service.status()]);
  assert.equal(refreshes, 1);
  now += 3600_000;
  await service.status();
  assert.equal(refreshes, 2);
}));

test('refresh responses may retain the previous refresh token and revoked refresh credentials are removed', async () => fixture(async databasePath => {
  let now = 1000;
  let refreshes = 0;
  const service = new FigmaService(databasePath, {
    config, now: () => now,
    fetch: mockFetch((url, init) => {
      if (url.endsWith('/oauth/token')) return json(tokens());
      if (url.endsWith('/oauth/refresh')) {
        assert.equal(new URLSearchParams(String(init.body)).get('refresh_token'), 'oauth-refresh-secret');
        refreshes++;
        if (refreshes > 1) return json({ error: 'invalid_grant', secret: 'do-not-leak' }, 400);
        return json({ access_token: 'renewed', expires_in: 3600 });
      }
      return json({ id: 'user' });
    }),
  });
  await signIn(service);
  now += 3600_000;
  assert.equal((await service.status()).authenticated, true);
  now += 3600_000;
  assert.equal((await service.status()).authenticated, false);
  assert.equal((await service.status()).authenticated, false);
  assert.equal(refreshes, 2);
}));

test('PAT uses X-Figma-Token, never Bearer, and remains a server fallback after OAuth logout', async () => fixture(async databasePath => {
  const combinedConfig = () => ({ ...config(), personalAccessToken: 'test-pat' });
  let oauth = false;
  const service = new FigmaService(databasePath, {
    config: combinedConfig,
    fetch: mockFetch((url, init) => {
      if (url.endsWith('/oauth/token')) { oauth = true; return json(tokens()); }
      const headers = new Headers(init.headers);
      assert.equal(headers.get('authorization'), oauth ? 'Bearer oauth-access-secret' : null);
      assert.equal(headers.get('x-figma-token'), oauth ? null : 'test-pat');
      return json({ id: 'user' });
    }),
  });
  assert.equal((await service.status()).source, 'pat');
  await signIn(service);
  assert.equal((await service.status()).source, 'oauth');
  await service.logout();
  oauth = false;
  assert.equal((await service.status()).source, 'pat');
}));

test('revoked credentials leave status/configuration available so the UI can reconnect', async () => fixture(async databasePath => {
  const service = new FigmaService(databasePath, {
    config, fetch: mockFetch(url => url.endsWith('/oauth/token') ? json(tokens()) : json({ secret: 'do-not-leak' }, 401)),
  });
  await signIn(service);
  const status = await service.status();
  assert.equal(status.authenticated, false);
  assert.equal(status.oauthConfigured, true);
  assert.equal(status.source, 'oauth');
  assert(status.error?.includes('authorization failed'));
  assert(!status.error?.includes('do-not-leak'));
  assert.doesNotThrow(() => service.beginLogin());
}));

test('extraction persists AST and metadata, creates or reuses runs, and handles node IDs', async () => fixture(async databasePath => {
  const service = new FigmaService(databasePath, {
    config: patConfig,
    fetch: mockFetch((url, init) => {
      assert.equal(new Headers(init.headers).get('x-figma-token'), 'test-pat');
      if (url.includes('/nodes?')) {
        assert(url.endsWith('/files/AbC123/nodes?ids=3%3A0'));
        return json({ name: 'Checkout design', version: 'v2', nodes: { '3:0': { document: document.children![0].children![0].children![0], components: figmaFile().components } } });
      }
      return json(figmaFile());
    }),
  });
  const result = await service.extract({
    url: 'https://www.figma.com/design/AbC123/Checkout', workflowNodeId: 'convert-figma-1',
    supplementalSchema: { fields: { '/fileKey': { type: 'string', required: true } } },
  });
  assert(result.runId > 0);
  assert(result.artifactId > 0);
  assert.equal(result.steps.length, 1);
  const selected = await service.extract({ fileKey: 'AbC123', nodeId: '3-0', runId: result.runId }, { '3:0': { required: false } });
  assert.equal(selected.runId, result.runId);
  assert.equal(selected.nodeId, '3:0');
  assert.equal(selected.fields[0].required, false);
  assert.deepEqual(selected.fields[0].metadata.component, { name: 'Country picker' });
  const db = await WorkflowDatabase.open(databasePath);
  try {
    const rows = await db.all<{ run_id: number; node_id: string; payload_json: string }>('SELECT run_id, node_id, payload_json FROM json_documents ORDER BY id');
    assert.equal(rows.length, 2);
    assert.equal(rows[0].run_id, result.runId);
    assert.equal(rows[0].node_id, 'convert-figma-1');
    assert.equal(JSON.parse(rows[0].payload_json).fileKey, 'AbC123');
    assert.equal(JSON.parse(rows[0].payload_json).version, 'v1');
    assert(!rows[0].payload_json.includes('test-pat'));
    const artifacts = await db.all<{ node_id: string; envelope_json: string }>('SELECT node_id, envelope_json FROM node_artifacts ORDER BY id');
    assert.equal(artifacts.length, 2);
    assert.equal(artifacts[0].node_id, 'convert-figma-1');
    assert.equal(JSON.parse(artifacts[0].envelope_json).data.artifactId, result.artifactId);
    assert.equal(JSON.parse(artifacts[0].envelope_json).schema.properties.fileKey.annotation.required, true);
  } finally { await db.close(); }
  await assert.rejects(service.extract({ fileKey: 'AbC123', runId: -1 }), /positive integer/);
  await assert.rejects(service.extract({ fileKey: 'AbC123', runId: 999999 }), /run was not found/);
  await assert.rejects(service.extract({ fileKey: 'AbC123', supplementalSchema: { fields: { '/missing': { required: true } } } }),
    (error: unknown) => error instanceof FigmaError && error.status === 422);
}));

test('missing nodes, HTTP errors, rate limits, invalid JSON, and timeouts have safe errors', async () => fixture(async databasePath => {
  const cases: { response?: Response; throws?: boolean; status: number; retryAfter?: string }[] = [
    { response: json({ nodes: { '3:0': null } }), status: 404 },
    { response: json({ secret: 'do-not-leak' }, 401), status: 401 },
    { response: json({ secret: 'do-not-leak' }, 403), status: 403 },
    { response: json({ secret: 'do-not-leak' }, 404), status: 404 },
    { response: json({ secret: 'do-not-leak' }, 500), status: 502 },
    { response: json({}, 429, { 'Retry-After': '60' }), status: 429, retryAfter: '60' },
    { response: new Response('not json'), status: 502 },
    { response: json([]), status: 502 },
    { throws: true, status: 502 },
  ];
  for (const item of cases) {
    const service = new FigmaService(databasePath, {
      config: patConfig, fetch: mockFetch((_url, init) => {
        assert(init.signal);
        assert.equal(init.redirect, 'error');
        if (item.throws) throw new DOMException('do-not-leak', 'TimeoutError');
        return item.response!;
      }),
    });
    await assert.rejects(service.extract({ fileKey: 'abc', nodeId: '3:0' }), error =>
      error instanceof FigmaError && error.status === item.status && error.retryAfter === item.retryAfter && !error.message.includes('do-not-leak'));
  }
}));

test('disabled Figma requires no credentials and does not call upstream', async () => {
  const service = new FigmaService('unused.db', {
    config: () => loadFigmaConfig({}), fetch: mockFetch(() => { throw new Error('Must not fetch'); }),
  });
  assert.equal((await service.status()).configured, false);
  assert.throws(() => service.beginLogin(), /not configured/);
  await assert.rejects(service.extract('abc'), /Connect Figma/);
});

test('routes register locally, validate callback/cookie/state, reject cross-origin requests, and share runner auth', async () => fixture(async databasePath => {
  const keys = ['FIGMA_CLIENT_ID', 'FIGMA_CLIENT_SECRET', 'FIGMA_REDIRECT_URI', 'FIGMA_PAT', 'FIGMA_API_BASE_URL'] as const;
  const saved = keys.map(key => process.env[key]);
  const realFetch = globalThis.fetch;
  const app = express();
  app.use(express.json());
  app.post('/api/auth/login', (_req, res) => { res.json({ unchangedEntra: true }); });
  registerFigmaRoutes(app, databasePath);
  const server = app.listen(0, '127.0.0.1');
  await new Promise<void>(resolve => server.once('listening', resolve));
  const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  process.env.FIGMA_CLIENT_ID = 'id';
  process.env.FIGMA_CLIENT_SECRET = 'secret';
  process.env.FIGMA_REDIRECT_URI = `${base}/auth/figma/callback`;
  delete process.env.FIGMA_PAT;
  delete process.env.FIGMA_API_BASE_URL;
  globalThis.fetch = mockFetch((url, init) => {
    if (!url.startsWith('https://api.figma.com/')) return realFetch(url, init);
    if (url.endsWith('/oauth/token')) return json(tokens());
    assert.equal(new Headers(init.headers).get('authorization'), 'Bearer oauth-access-secret');
    return json(url.endsWith('/me') ? { id: 'user', handle: 'Designer' } : figmaFile());
  });
  try {
    const initial = await realFetch(`${base}/auth/figma/status`);
    assert.equal(initial.headers.get('cache-control'), 'no-store');
    assert.equal((await initial.json() as { authenticated: boolean }).authenticated, false);
    const forbidden = await realFetch(`${base}/auth/figma/logout`, { method: 'POST', headers: { Origin: 'https://evil.test' } });
    assert.equal(forbidden.status, 403);
    const dnsRebindStatus = await new Promise<number | undefined>((resolve, reject) => {
      httpGet(`${base}/auth/figma/status`, { headers: { Host: 'evil.test' } }, response => {
        response.resume();
        resolve(response.statusCode);
      }).on('error', reject);
    });
    assert.equal(dnsRebindStatus, 403);
    const login = await realFetch(`${base}/auth/figma/login`, { redirect: 'manual' });
    assert.equal(login.status, 302);
    assert.match(login.headers.get('set-cookie')!, /HttpOnly/i);
    assert.match(login.headers.get('set-cookie')!, /SameSite=Lax/i);
    const cookie = login.headers.get('set-cookie')!.split(';')[0];
    const state = new URL(login.headers.get('location')!).searchParams.get('state');
    const callbackUrl = `${base}/auth/figma/callback?code=test-code&state=${state}`;
    const callback = await realFetch(callbackUrl, { headers: { Cookie: cookie }, redirect: 'manual' });
    assert.equal(callback.status, 302);
    assert.equal(callback.headers.get('location'), '/?figma=connected');
    const replay = await realFetch(callbackUrl, { headers: { Cookie: cookie }, redirect: 'manual' });
    assert.equal(replay.status, 400);
    const status = await realFetch(`${base}/auth/figma/status`);
    assert.equal((await status.json() as { authenticated: boolean }).authenticated, true);
    configureFigmaService(databasePath);
    assert.equal((await extractFigma('https://figma.com/file/abc/title')).fileKey, 'abc');
    const extracted = await realFetch(`${base}/api/figma/extract`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ fileKey: 'abc' }),
    });
    assert.equal(extracted.status, 200);
    assert((await extracted.json() as { runId: number }).runId > 0);
    const invalid = await realFetch(`${base}/api/figma/extract`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ fileKey: 'abc', databasePath: 'not-used', nodeId: 42 }),
    });
    assert.equal(invalid.status, 400);
    const entra = await realFetch(`${base}/api/auth/login`, { method: 'POST' });
    assert.deepEqual(await entra.json(), { unchangedEntra: true });
    assert.equal((await realFetch(`${base}/auth/figma/logout`, { method: 'POST' })).status, 200);
    await assert.rejects(extractFigma('abc'), /Connect Figma/);
  } finally {
    globalThis.fetch = realFetch;
    keys.forEach((key, index) => { if (saved[index] === undefined) delete process.env[key]; else process.env[key] = saved[index]; });
    await new Promise<void>((resolve, reject) => server.close(error => error ? reject(error) : resolve()));
  }
}));
