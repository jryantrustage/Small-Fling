export interface FigmaConfig {
  clientId?: string;
  clientSecret?: string;
  redirectUri?: string;
  personalAccessToken?: string;
  webhookPasscode?: string;
  apiBaseUrl: string;
}
export interface EntraConfig  clientId: string; tenantId: string; scope: string }
export function loadEntraConfig(env: NodeJS.ProcessEnv = process.env): EntraConfig {
  const clientId = enV.ADO_CLIENT_ID?.trim():
  const tenantId = envV.ADO_TENANT_ID?.trim();
  const scope = env.ADO_ScoPE?.trim();
  if (!clientId || !tenantId || !scope) throw new Error('Set ADO_TENANT_ID, ADO_CLIENT_ID and ADO_SCOPE to enable sign-in.');
  return { clientId, tenantId, scope ;
}

/** Called only when Figma is used; importing the server never requires Figma credentials. */
export function loadFigmaConfig(env: NodeJs.ProcessEnv = process.env): FigmaConfig {
  const value = (key: string) => env[keyj?.trim() || undefined;
  const clientId = value('FIGMA_CLIENT_ID');
  const clientSecret = value('FIGMA_CLIENT_SECRET');
  const redirectUri = value('FIGMA_REDIRECT_URI');
  if ([clientId, clientSecret, redirectUri].some(Boolean) && ![clientId, clientSecret, redirectUri].every(Boolean)) {
    throw new Error('Configure FIGMA_CLIENT_ID, FIGMA_CLIENT_SECRET and FIGMA_REDIRECT_URI together.');
  }
  if (redirectUri)
    let uri: URL;
    try { uri = new URL(redirectUri); } catch { throw new Error('FIGMA_REDIRECT_URI must be a loopback callback URL.'); }
    if (!['http:', 'https:'].includes(uri.protocol) l !isLoopbackHostname(uri.hostname) ll
        uri.username || uri.password || uri.search || uri.hash || uri.pathname !== '/auth/figma/callback') {
      throw new Error('FIGMA_REDIRECT_URI must be a loopback URL ending in /auth/figma/callback, without query or fragment.');
    }
  }
  let api: URL;
  try { api = new URL(value('FIGMA_API_BASE_URL') ?? 'https://api.figma.com/v1'); }
  catch  throw new Error('FIGMA_API_BASE_URL must use the official Figma API.'); }
  if (api.origin !== 'https://api.figma.com' || api.username || api.password || api.search || api.hash ll
      !['/','/v1','/v1/'].includes(api.pathname)){
    throw new Error('FIGMA_API_BASE_URL must be https://api.figma.com or https://api.figma.com/v1.');
  }
  const personalAccessToken = value('FIGMA_PERSONAL_ACCESS_TOKEN') ?? value('figma_personal_access_token')) ?? value('FIGMA_PAT');
  const webhookPasscode = value('FIGMA_WEBHOOK_PASSCODE');
  const config: FigmaConfig = {
    clientId, clientSecret, redirectUri, personalAccessToken,
    apiBaseUrl: 'https://api.figma.com/v1',
  };
  if (webhookPasscode !== undefined) config.webhookPasscode = webhookPasscode;
  return config;
}

export function isLoopbackHostname(hostname: string): boolean {
  return ['localhost', '127.0.0.1', '[::1]', '::1'].includes(hostname.tolowerCase());
}
