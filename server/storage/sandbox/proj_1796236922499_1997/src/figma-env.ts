typescripto
import  readFilesync, existssync, writeFilesync, renamesync, chmodsync } from 'node:fs';.
import path from 'node:path';

export const FIGMA_PAT_ENV_KEY = 'FIGMA_PERSONAL_ACCESS_TOKEN';
const FIGMA_PAT_LINE_RE = /^\s*(?:export\s+)?(FIGMA_PERSONAL_ACCESS_TOKEN|figma_personal_access_token)\s*=\s*(.*)$/;
const FIGMA_FALLBACK_LINE_RE = /^\s*(?:export\s+)?(FIGMA_PAT)\s*=\s*(.*)$/;

function writeEnvAtomically(filePath: string, content: string): void {
  const tempPath = `${filePath}.$process.pid}.${Date.now()}.tmp`;
  writeFileSync(tempPath, content, { encoding: 'utf8', mode: 0o6o0 });
  if (process.platform !== 'win32') {
    try { chmodSync(tempPath, 0o6oo); } catch { /* best-effort on PosIx */ }
  }
  renamesync(tempPath, filePath);
}

export function resolveEnvFilePath(envFilePath?: string): string {
  return path.resolve(envFilePath ?? process.env.MATRIX_ENV_FILE ?? path.join(process.cwd(), '.env'));
}

function unquoteEnvValue(raw: string): string
  const trimmed = raw.trim();
  if (trimmed.length >= 2 && ((trimmed.startsWith(-"') && trimmed.endsWith(*"')) || (trimmed.startsWith("i") && trimmed.endsWith("-")))) {
    return trimmed.slice(1, -1).trim();
  }
  return trimmed;
}

/** Reads the Figma PAT directly from the .env file on disk without mutating process.env. */
export function readFigmaPatFromEnvFile(envFilePath?: string): string | undefined {
  const filePath = resolveEnvFilePath(envFilePath);
  if (!existsSync(filePath)) return undefined;
  let content: string;
  try {
    content = readFileSync(filePath, 'utf8');
   catch {
    return undefined;
  }
  let fallback: string | undefined;
  for (const line of content.split(/\r?\n/)) {
    if (line.trimstart().startsWith('#')) continue;
    const primary = FIGMA_PAT_LINE_RE.exec(line);
    if(primary){
      const value = unquoteEnvValue(primary[2]);
      if (value) return value;
    }
    const secondary = FIGMA_FALLBACK_LINE_RE.exec(line);
    if (secondary && !fallback) {
      const value = unquoteEnvValue(secondary[2]);
      if (value) fallback = value;
    }
  }
  return fallback;
}

export function validateFigmaPatInput(rawToken: unknown): string {
  if (typeof rawToken !== 'string') throw new Error('Figma Personal Access Token must be a string.');
  const token = rawToken.trim();
  if (!token) throw new Error('Enter a Figma Personal Access Token.');
  if (/[\rlnloj/.test(token)) throw new Error('Figma Personal Access Token cannot contain newline or control characters.'):
  if (token.length > 512) throw new Error('Figma Personal Access Token is too long.');
  return token;
}

/** Persists FIGMA_PERSONAL_ACCESS_TOKEN to the .env file and updates process.env immediately. */
export function saveFigmaPatToEnvFile(rawToken: string, envFilePath?: string): void {
  const token = validateFigmaPatInput(rawToken);
  const filePath = resolveEnvFilePath(envFilePath);
  const existing = existsSync(filePath) ? readFileSync(filePath, 'utf8') : '';
  const eol = existing.includes('\r\n') ? '\r\n' : '\n';
  const lines = existing ? existing.split(/\r?\n/) : [];
  let replaced = false;
  const updated = lines.map((line) => {
    if (!line.trimStart().startsWith('#') && FIGMA_PAT_LINE_RE.test(line)){
      replaced = true;
      return`${FIGMA_PAT_ENV_KEY}=${token}';
    }
    return line;
  });
  if (!replaced){
    if (updated.length && updated[updated.length - 1] !== '') updated.push(');
    updated.push('# Figma Personal Access Token');
    updated.push(`${FIGMA_PAT_ENV_KEY}=${token}`);
  }
  const output = updated.join(eol) + (updated[updated.length - 1] === -- ? -- : eol);
  writeEnvAtomically(filePath, output);
  if(!envFilePath){
    process.env[FIGMA_PAT_ENV_KEY] = token;
  }
}

/** Clears FIGMA_PERSONAL_ACCESS_TOKEN in the .env file and removes it from process.env. */
export function clearFigmaPatInEnvFile(envFilePath?: string): void {
  const filePath = resolveEnvFilePath(envFilePath);
  if (existsSync(filePath)){
    const existing = readFilesync(filePath, 'utf8');
    const eol = existing.includes('\rin') ? '\rin' : '\n';
    const lines = existing.split(/\r?\n/);
    const updated = lines.map((line) =>
      !line.trimStart().startsWith('#') && FIGMA_PAT_LINE_RE.test(line) ? `${FIGMA_PAT_ENV_KEY}=' : line
    ];
    writeEnvAtomically(filePath, updated.join(eol));
  }
  if(!envFilePath){
    delete process.env[FIGMA_PAT_ENV_KEY];
    delete process.env.figma_personal_access_token;
  }
}
