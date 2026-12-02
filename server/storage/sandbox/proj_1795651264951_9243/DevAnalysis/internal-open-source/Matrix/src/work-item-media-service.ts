import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { downloadAttachment, type AzureDevOpsAuth } from './azure-devops-service.js';
import { LoggerService } from './logger-service.js';
import type { MediaAsset } from './types.js';

const IMG_SRC_PATTERN = /<img\b[^>]*\bsrc\s*=\s*"([^"]+)"[^>]*>/gi;
const ATTACHMENT_ID_PATTERN = /_apis\/wit\/attachments\/([0-9a-fA-F-]+)/;

function guessExtension(sourceUrl: string, contentType?: string): string {
  const fileNameMatch = /[?&]fileName=([^&]+)/i.exec(sourceUrl);
  if (fileNameMatch) {
    const ext = path.extname(decodeURIComponent(fileNameMatch[1]));
    if (ext) return ext;
  }
  if (contentType?.includes('png')) return '.png';
  if (contentType?.includes('gif')) return '.gif';
  if (contentType?.includes('jpeg')) return '.jpg';
  return '.bin';
}

/**
 * Downloads every ADO attachment image referenced in `html`, saves it under
 * `{mediaRootDir}/{workItemId}/`, and rewrites the HTML to point at the local
 * relative path instead of the authenticated ADO attachment URL. Keeping the
 * image binary out of the HTML (i.e. no Base64 inlining) preserves SQLite
 * full-text-search performance and DOM render speed.
 */
export async function persistWorkItemImages(
  workItemId: number,
  html: string,
  auth: AzureDevOpsAuth,
  mediaRootDir: string,
): Promise<{ html: string; assets: MediaAsset[] }> {
  if (!html) return { html, assets: [] };

  const workItemMediaDir = path.join(mediaRootDir, String(workItemId));
  const assets: MediaAsset[] = [];
  const rewritten = new Map<string, string>();

  const sources = new Set<string>();
  for (const match of html.matchAll(IMG_SRC_PATTERN)) {
    sources.add(match[1]);
  }

  for (const sourceUrl of sources) {
    const attachmentIdMatch = ATTACHMENT_ID_PATTERN.exec(sourceUrl);
    if (!attachmentIdMatch) continue; // not an ADO attachment (already local, external, etc.)
    const attachmentId = attachmentIdMatch[1];

    try {
      const binary = await downloadAttachment(sourceUrl, auth);
      const fileName = `${attachmentId}${guessExtension(sourceUrl)}`;
      await mkdir(workItemMediaDir, { recursive: true });
      await writeFile(path.join(workItemMediaDir, fileName), binary);

      const relativePath = `/media/${workItemId}/${fileName}`;
      rewritten.set(sourceUrl, relativePath);
      assets.push({ workItemId, attachmentId, fileName, relativePath, sourceUrl });
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      LoggerService.trace('warn', 'work-item-media', `Skipping image for work item ${workItemId}: ${message}`);
    }
  }

  let sanitizedHtml = html;
  for (const [sourceUrl, relativePath] of rewritten) {
    sanitizedHtml = sanitizedHtml.split(sourceUrl).join(relativePath);
  }

  return { html: sanitizedHtml, assets };
}
