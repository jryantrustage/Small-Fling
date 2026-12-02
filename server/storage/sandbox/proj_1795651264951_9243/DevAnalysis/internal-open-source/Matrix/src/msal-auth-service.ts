import { exec } from 'node:child_process';
import { PublicClientApplication } from '@azure/msal-node';
import type { AuthenticationResult, Configuration } from '@azure/msal-node';
import { LoggerService } from './logger-service.js';

export interface EntraAuthConfig {
  clientId: string;
  tenantId: string;
  scope: string;
}
let sessionIdentity: { user: string; scopes: string[]; expiresOn: string | null } | null = null;
export function getEntraSessionStatus() {
  const authenticated = Boolean(sessionIdentity && (!sessionIdentity.expiresOn || Date.parse(sessionIdentity.expiresOn) > Date.now()));
  return { authenticated, user: sessionIdentity?.user ?? null, scopes: sessionIdentity?.scopes ?? [], expiresOn: sessionIdentity?.expiresOn ?? null };
}
export function clearEntraSession(): void { sessionIdentity = null; }

function openSystemBrowser(url: string): void {
  const command = process.platform === 'win32' ? `start "" "${url}"` : process.platform === 'darwin' ? `open "${url}"` : `xdg-open "${url}"`;
  exec(command);
}

/**
 * Opens the system browser for interactive Entra ID sign-in and returns the acquired access token.
 * Throws if authentication does not yield a valid bearer token; callers must not proceed on failure.
 */
export async function acquireEntraToken(config: EntraAuthConfig): Promise<string> {
  LoggerService.trace('info', 'entra-auth', 'Starting interactive Entra ID sign-in.', { tenantId: config.tenantId, scope: config.scope });

  const msalConfig: Configuration = {
    auth: {
      clientId: config.clientId,
      authority: `https://login.microsoftonline.com/${config.tenantId}`,
    },
  };

  const pca = new PublicClientApplication(msalConfig);

  let response: AuthenticationResult | null;
  try {
    response = await pca.acquireTokenInteractive({
      scopes: [config.scope],
      openBrowser: async (url: string) => openSystemBrowser(url),
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    LoggerService.trace('critical', 'entra-auth', `Interactive Entra ID sign-in failed: ${message}`);
    LoggerService.dumpError({
      source: 'cli',
      timestamp: new Date().toISOString(),
      errorName: 'EntraAuthenticationError',
      errorMessage: message,
      stack: error instanceof Error ? error.stack : undefined,
    });
    throw new Error(`Entra ID authentication failed: ${message}`);
  }

  if (!response || !response.accessToken || response.accessToken.trim() === '') {
    const message = 'Entra ID authentication did not return a valid bearer token.';
    LoggerService.trace('critical', 'entra-auth', message);
    throw new Error(message);
  }

  LoggerService.trace('info', 'entra-auth', `Entra ID authentication succeeded; valid bearer token received for ${response.account?.username ?? 'unknown user'}.`, {
    expiresOn: response.expiresOn?.toISOString(),
  });

  sessionIdentity = { user: response.account?.username ?? response.account?.name ?? 'Authenticated account', scopes: response.scopes, expiresOn: response.expiresOn?.toISOString() ?? null };
  return response.accessToken;
}
