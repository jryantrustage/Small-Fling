import assert from 'node:assert/strict';
import test from 'node:test';
import { request } from './api.js';

test('workflow reads recover from an empty startup response', async context => {
  const fetchMock = context.mock.method(globalThis, 'fetch');
  fetchMock.mock.mockImplementationOnce(async () => new Response('', { status: 503 }), 0);
  fetchMock.mock.mockImplementationOnce(async () => Response.json({ activeId: 'main', workflows: [] }), 1);
  assert.deepEqual(await request('/api/workflows'), { activeId: 'main', workflows: [] });
  assert.equal(fetchMock.mock.callCount(), 2);
});

test('workflow reads recover from a temporary connection failure', async context => {
  const fetchMock = context.mock.method(globalThis, 'fetch');
  fetchMock.mock.mockImplementationOnce(async () => { throw new TypeError('fetch failed'); }, 0);
  fetchMock.mock.mockImplementationOnce(async () => Response.json({ nodes: [] }), 1);
  assert.deepEqual(await request('/api/workflow/graph'), { nodes: [] });
  assert.equal(fetchMock.mock.callCount(), 2);
});

test('persistent empty responses produce a readable connection message', async context => {
  const fetchMock = context.mock.method(globalThis, 'fetch', async () => new Response(''));
  await assert.rejects(request('/api/workflows'), /local server is starting or unavailable/);
  assert.equal(fetchMock.mock.callCount(), 3);
});

test('client errors are not retried', async context => {
  const fetchMock = context.mock.method(globalThis, 'fetch', async () => Response.json({ error: 'Workflow not found.' }, { status: 404 }));
  await assert.rejects(request('/api/workflows/missing'), /Workflow not found/);
  assert.equal(fetchMock.mock.callCount(), 1);
});

test('mutations are never repeated after an empty response', async context => {
  const fetchMock = context.mock.method(globalThis, 'fetch', async () => new Response('', { status: 502 }));
  await assert.rejects(request('/api/workflows', { method: 'POST' }), /local server/);
  assert.equal(fetchMock.mock.callCount(), 1);
});
