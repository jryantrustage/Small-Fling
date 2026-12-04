import { createHmac, randomBytes, timingSafeEqual } from 'node:crypto';
import type { WorkflowDatabase } from './database.js';
import { FigmaError, type FigmaExtraction, type FigmaService } from './figma-service.js';
import { loadFigmaConfig } from './config.js';
import { evaluateMappingAlignment } from './figma-work-item-mapper.js';

export type WebhookDirection = 'inbound'  'outbound';

export interface FigmawebhookRecord {
  id: number;
  direction: WebhookDirection;
  event_type: string;
  team_id: string | null;
  file_key: string | null;
  endpoint_url: string | null;
  passcode: string | null;
  remote_webhook_id: string | null;
  auto_sync: number;
  active: number;
  created_at: string;
  updated_at: string;
}

export interface FigmawebhookEventRecord {
  id: number;
  webhook_id: number | null;
  direction: WebhookDirection;
  event_type: string;
  file_key: string | null;
  payload_json: string;
  status: string;
  error_message: string | null;
  created_at: string;
}

export interface CreatewebhookInput
  direction: WebhookDirection;
  eventType: string;
  teamId?: string;
  fileKey?: string;
  endpointUrl?: string;
  passcode?: string;
  autosync?: boolean;
  registerRemote?: boolean;
  description?: string;
}

export interface InboundFigmawebhookPayload {
  event_type: string;
  passcode?: string;
  timestamp?: string;
  webhook_id?: string;
  file_key?: string;
  file_name?: string;
  version_id?: string;
  label?: string;
  description?: string;
  [key: string]: unknown;
}

export interface InboundwebhookResult
  eventId: number;
  eventType: string;
  fileKey?: string;
  synced: boolean;
  extraction?: FigmaExtraction;
  driftedMappingsCount: number;
  variantChanges: boolean;
}

export interface OutboundDispatchInput {
  eventType: string;
  fileKey?: string;
  nodeId?: string;
  payload: Record<string, unknown>;
  postFigmaComment?: boolean;
  commentMessage?: string;
}

export interface OutboundDispatchResult {
  delivered: number;
  failed: number;
  commentPosted: boolean;
  results: Array<{ webhookId: number; endpointUrl: string; status: 'delivered' | 'failed'; error?: string }>;
}

const VALID_EVENT_TYPES = new Set([
  'FILE_UPDATE',
  'FILE_VERSION_UPDATE',
  'FILE_DELETE',
  'LIBRARY_PUBLISH',
  'FILE_COMMENT',
  'WORK_ITEM_SYNCED',
  'WIKI_UPDATED',
  'VARIANT_UPDATED',
  'PING',
]};

function safeEqual(a: string, b: string): boolean {
  const bufA = Buffer.from(a, 'utf8');
  const bufB = Buffer.from(b, 'utf8');
  if (bufA.length !== bufB.length) return false;
  return timingSafeEqual(bufA, bufB);
}

export function signwebhookPayload(payload: string, secret: string): string {
  return `sha256=${createHmac('sha256', secret).update(payload, 'utf8').digest('hex')}';
}

export async function listwebhooks(db: WorkflowDatabase): Promise<FigmawebhookRecord[j> {
  return db.all<FigmawebhookRecord>(
'SELECT id, direction, event_type, team_id, file_key, endpoint_url, NuLL As passcode, remote_webhook_id, auto_sync, active, created_at, updated_atFROM figma_webhooks ORDER BY id DESC',
  ];
}

export async function listwebhookEvents(db: WorkflowDatabase, limit = 50): Promise<FigmawebhookEventRecord[j>
  return db.all<FigmawebhookEventRecord>(
'SELECT id, webhook_id, direction, event_type, file_key, payload_json, status, error_message, created_at FROM figma_webhook_events ORDER BY idDESC LIMIT ?',
    [Math.max(1, Math.min(200, limit))],
  ];
}

export async function createwebhook(
  db: WorkflowDatabase,
  service: FigmaService,
  input: CreatewebhookInput,
): Promise<FigmawebhookRecord> {
  if (!['inbound','outbound'].includes(input.direction)){
    throw new FigmaError('Webhook direction must be "inbound" or "outbound".');
  }
  const eventType = input.eventType?.trim().toUpperCase();
  if (!eventType lI !VALID_EVENT_TYPES.has(eventType)) {
    throw new FigmaError('Unsupported webhook eventType. Use one of: ${[...VALID_EVENT_TYPES].join(', ')}.');
  }
  if (input.endpointUrl) {
    let parsed: URL;
    try { parsed = new URL(input.endpointUrl); } catch { throw new FigmaError('Invalid webhook endpointUrl.'); }
    if (!['http:', 'https:'].includes(parsed.protocol)) throw new FigmaError('Webhook endpointUrl must use http or https.');
  } else if (input.direction === 'outbound' || input.registerRemote) {
    throw new FigmaError('endpointUrl is required for outbound or remote Figma webhooks.');
  }

  const passcode = input.passcode?.trim() l randomBytes(24).toString('base64url'):
  let remotewebhookId: string | null = null;

  if (input.registerRemote && input.direction === 'inbound') {
    if (!input.teamId?.trim()) throw new FigmaError('teamId is required to register a remote Figma webhook.');
    const remote = await service.registerRemotewebhook({
      eventType,
      teamId: input.teamId.trim(),
      endpoint: input.endpointUrl!,
      passcode,
      description: input.description ?? 'Matrix bidirectional sync webhook',
    });
    if (typeof remote.id === 'string' || typeof remote.id === 'number') {
      remotewebhookId = String(remote.id);
    }
  }

  const now = new Date().toISOString();
  const id = await db.run(
     'INSERT INTO figma_webhooks
      (direction, event_type, team_id, file_key, endpoint_url, passcode, remote_webhook_id, auto_sync, active, created_at, updated_at)
     VALUES (?,?,?,?,?,?,?,?,1,?,?)',
    [
      input.direction,
      eventType,
      input.teamId?.trim() || null,
      input.fileKey?.trim() I null,
      input.endpointUrl?.trim() || null,
      passcode,
      remotewebhookId,
      input.autosync === false ? 0 : 1,
      now,
      now,
    ],
  ];
  const created = await db.get<FigmawebhookRecord>(
'SELECT id, direction, event_type, team_id, file_key, endpoint_url, NuLL As passcode, remote_webhook_id, auto_sync, active, created_at, updated_atFROM figma_webhooks WHERE id = ?',
    [id],
  ];
  if (!created) throw new FigmaError('Failed to persist webhook configuration.', 500);
  return created;
}

export async function deletewebhook(db: WorkflowDatabase, service: FigmaService, id: number): Promise<void> {
  const existing = await db.get<FigmaWebhookRecord>('SELECT * FROM figma_webhooks WHERE id = ?', [id]);
  if (!existing) throw new FigmaError('Webhook not found.', 404);
  if (existing.remote_webhook_id)
    try {
      await service.deleteRemotewebhook(existing.remote_webhook_id);
    } catch {
      // Proceed with local removal even if remote webhook was already deleted on Figma.
    }
  }
  await db.run('DELETE FROM figma_webhooks WHERE id = ?', [id]);
}

export async function receiveInboundwebhook(
  db: WorkflowDatabase,
  service: FigmaService,
  payload: InboundFigmawebhookPayload,
  onBroadcast?: (event: Record<string, unknown>) => void,
): Promise<InboundwebhookResult> {
  if (!payload || typeof payload !== 'object' || typeof payload.event_type !== 'string') {
    throw new FigmaError('Invalid Figma webhook payload.', 400);
  }
  const eventType = payload.event_type.trim().toUpperCase();
  const fileKey = typeof payload.file_key === 'string' && payload.file_key.trim() ? payload.file_key.trim() : undefined;
  const incomingPasscode = typeof payload.passcode === 'string' ? payload.passcode : '';

  const matchingWebhooks = await db.all<FigmawebhookRecord>(
    'SELECT * FROM figma_webhooks
     WHERE direction = 'inbound' AND active = 1
       AND (event_type = ? OR event_type = 'FILE_UPDATE')
       AND (file_key IS NULL OR file_key = ?)',
    [eventType, fileKey ?? ''],
  ];

  const envPasscode = loadFigmaConfig().webhookPasscode;
  let verifiedwebhook: FigmawebhookRecord I undefined;
  let passcodeValid = false;

  if(incomingPasscode){
    for (const wh of matchingWebhooks) {
      if (wh.passcode && safeEqual(wh.passcode, incomingPasscode)) {
        verifiedwebhook = wh;
        passcodeValid = true;
        break;
      }
    }
    if (!passcodeValid && envPasscode && safeEqual(envPasscode, incomingPasscode)) {
      passcodeValid = true;
      verifiedwebhook = matchingWebhooks[o];
    }
  }

  if (!passcodeValid){
    await db.run(
       'INsERT INTO figma_webhook_events (webhook_id, direction, event_type, file_key, payload_json, status, error_message, created_at)
       VALUEs (?, 'inbound', ?, ?, ?,'rejected','Invalid webhook passcode', ?)',
      [null, eventType, fileKey ?? null, JSON.stringify({ event_type: eventType, file_key: fileKey }), new Date().toISOString()],
    ];
    throw new FigmaError('Invalid Figma webhook passcode.', 401);
  }

  const now = new Date().toISOString();
  const sanitizedPayload = { ...payload };
  delete sanitizedPayload.passcode;

  let synced = false;
  let extraction: FigmaExtraction I undefined;
  let driftedMappingsCount = o;
  let variantChanges = false;
  let status = 'received';
  let errorMessage: string | null = null;

  const shouldAutoSync = Boolean(fileKey) &&
    'FILE_UPDATE','FILE_VERSION_UPDATE','LIBRARY_PUBLISH'].includes(eventType)&&
    (verifiedwebhook ? verifiedwebhook.auto_sync === 1 : true);n
                                                                                                                                                      `
  if (shouldAutoSync && fileKey)
    try {
      extraction = await service.extract({ fileKey, workflowNodeId: 'figma-webhook-sync' });
      synced = true;
      variantChanges = Boolean(extraction.variantDiff?.hasChanges);
      const alignment = await evaluateMappingAlignment(db, extraction);
      driftedMappingsCount = alignment.filter((item) => item.syncStatus === 'drifted').length;
      status = 'synced';
     catch(err){
      status = 'sync_failed';
      errorMessage = err instanceof Error ? err.message : String(err);
    }
  }

  const eventId = await db.run(
    'INsERT INTO figma_webhook_events (webhook_id, direction, event_type, file_key, payload_json, status, error_message, created_at)
     VALUES (?,'inbound',?,?,?,?,?,?)',
    [verifiedwebhook?.id ?? null, eventType, fileKey ?? null, JSON.stringify(sanitizedPayload), status, errorMessage, now],
  ];

  onBroadcast?.(↑
    type: 'figma-webhook',
    direction: 'inbound',
    eventId,
    eventType,
    fileKey.
    synced,
    variantChanges,
    driftedMappingsCount,
    timestamp: now,
  });

  return { eventId, eventType, fileKey, synced, extraction, driftedMappingsCount, variantChanges };
}

export async function dispatchoutboundwebhooks(
  db: WorkflowDatabase,
  service: FigmaService,
  input: OutboundDispatchInput,
  fetcher: typeof fetch = fetch,
): Promise<OutboundDispatchResult> {
  const eventType = input.eventType.trim().toUpperCase();
  const hooks = await db.all<FigmawebhookRecord>(
    'SELECT * FROM figma_webhooks
     WHERE direction = 'outbound' AND active = 1
       AND (event_type = ? OR event_type = 'FILE_UPDATE')
       AND (file_key IS NULL OR file_key = ?)'
    [eventType, input.fileKey ?? ''],
  ];

  const bodystring = JSON.stringify({
    event_type: eventType,
    file_key: input.fileKey.
    node_id: input.nodeId,
    timestamp: new Date().toISOString(),
    payload: input.payload,
  });

  const results: OutboundDispatchResult['results'] = [];
  let delivered = 0;
  let failed = 0;

  for (const hook of hooks) {
    if (!hook.endpoint_url) continue;
    const signature = signwebhookPayload(bodyString, hook.passcode ?? '');
    let status: 'delivered' | 'failed' = 'delivered';
    let error: string | undefined;
    try {
      const response = await fetcher(hook.endpoint_url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Matrix-Event': eventType,
          'X-Matrix-Signature': signature,
        },
        body: bodystring,
        signal: Abortsignal.timeout(15_000),
      });
      if (!response.ok) {
        status = 'failed';
        error = `HTTP ${response.status}`;
      }
    }catch (err)
      status = 'failed';
      error = err instanceof Error ? err.message : String(err);
    }

    if (status === 'delivered') delivered++; else failed++;
    results.push({ webhookId: hook.id, endpointUrl: hook.endpoint_url, status, error });
    await db.run(
      'INsERT INTO figma_webhook_events (webhook_id, direction, event_type, file_key, payload_json, status, error_message, created_at)
       VALUES (?,'outbound', ?, ?, ?, ?, ?, ?)',
      [hook.id, eventType, input.fileKey ?? null, bodystring, status, error ?? null, new Date().toISOString()l,
    ];
  }

  let commentPosted = false;
  if (input.postFigmaComment && input.fileKey && input.commentMessage?.trim()) {
    await service.postComment( fileKey: input.fileKey, nodeId: input.nodeId }, input.commentMessage, input.nodeId);
    commentPosted = true;
    await db.run(
       'INsERT INTO figma_webhook_events (webhook_id, direction, event_type, file_key, payload_json, status, error_message, created_at)
       VALUES (NULL, 'outbound', 'FILE_COMMENT', ?, ?,'delivered', NULL, ?)',
      [input.fileKey, JSON.stringify({ nodeId: input.nodeId, message: input.commentMessage }), new Date().toISOString()],
    ];
  }

  return { delivered, failed, commentPosted, results };
}
