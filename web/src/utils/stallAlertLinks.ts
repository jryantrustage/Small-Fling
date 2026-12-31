export interface AlertMapTarget {
  bundleId?: string;
  bundleName?: string;
  mapFileName?: string;
  pageIndex?: number;
  lineNumber?: number;
}

export interface AlertPartTarget {
  bundleId?: string;
  projectId?: string;
  bundleName?: string;
  partNumber?: number;
  partFileName?: string;
  lineNumber?: number;
}

export interface AlertNavigationInput {
  bundle_id?: string | null;
  project_id?: string | null;
  project_name?: string | null;
  map_file_name?: string | null;
  map_page?: number | null;
  map_line?: number | null;
  part_number?: number | null;
  part_label?: string | null;
  part_file_name?: string | null;
  part_line?: number | null;
  active_file_name?: string | null;
  file_name?: string | null;
  line_label?: string | null;
  map_summary?: string | null;
  title?: string | null;
  message?: string | null;
  stall_reason?: string | null;
  root_cause?: string | null;
  halt_error?: string | null;
  activity_headline?: string | null;
}

export interface AlertNavigationTargets {
  mapTarget: AlertMapTarget | null;
  partTarget: AlertPartTarget | null;
}

export type AlertTextToken =
  | { kind: 'text'; text: string }
  | { kind: 'map'; text: string; target: AlertMapTarget }
  | { kind: 'part'; text: string; target: AlertPartTarget };

function parsePositiveInt(raw?: string | number | null): number | undefined {
  if (typeof raw === 'number') {
    return Number.isFinite(raw) && raw > 0 ? Math.floor(raw) : undefined;
  }
  if (!raw) return undefined;
  const cleaned = String(raw).replace(/,/g, '').trim();
  const n = Number.parseInt(cleaned, 10);
  return Number.isFinite(n) && n > 0 ? n : undefined;
}

export function deriveBundleNameFromMapFile(mapFileName?: string | null): string | undefined {
  if (!mapFileName) return undefined;
  const cleaned = mapFileName.trim().replace(/^['"]|['"]$/g, '');
  const stripped = cleaned.replace(/_?map\.md$/i, '').trim();
  return stripped || undefined;
}

export function parseAlertNavigationTargets(input: AlertNavigationInput): AlertNavigationTargets {
  const combined = [
    input.title,
    input.message,
    input.stall_reason,
    input.root_cause,
    input.halt_error,
    input.activity_headline,
    input.active_file_name,
    input.file_name,
    input.line_label,
    input.part_label,
    input.map_summary,
  ]
    .filter(Boolean)
    .join(' ');

  const mapFileMatch = combined.match(/([A-Za-z0-9_.\-]+_map\.md)/i);
  const scanPageMatch = combined.match(/Scanning\s+'[^']*_map\.md'\s*(\d+)\s*\/\s*\d+/i);
  const mapPgMatch = combined.match(/\bMap\s+Pg\s*(\d+)\b/i);
  const mapLnMatch = combined.match(/\bMap\s+Ln\s*([\d,]+)/i);
  const partFileMatch = combined.match(/([A-Za-z0-9_.\-]+_part(\d+)\.md)/i);
  const partLabelMatch = `${input.part_label || ''} ${combined}`.match(/\bPart\s*(\d+)(?:\s*\/\s*\d+)?\b/i);
  const frontierLnMatch = combined.match(/\bfrontier\s+Ln\s*([\d,]+)/i);
  const lnMatch = combined.match(/\bLn\s*([\d,]+)(?:\s*\/\s*[\d,]+)?/i);

  const mapFileName = (input.map_file_name || mapFileMatch?.[1] || '').trim() || undefined;
  const bundleId = (input.bundle_id || '').trim() || undefined;
  const bundleName =
    (input.project_name || '').trim() ||
    deriveBundleNameFromMapFile(mapFileName) ||
    undefined;

  const mapPage =
    parsePositiveInt(input.map_page) ??
    parsePositiveInt(scanPageMatch?.[1]) ??
    parsePositiveInt(mapPgMatch?.[1]);

  const mapLine =
    parsePositiveInt(input.map_line) ??
    parsePositiveInt(mapLnMatch?.[1]) ??
    (mapPage && mapFileName ? mapPage : undefined);

  const partFileName = (input.part_file_name || partFileMatch?.[1] || '').trim() || undefined;
  const partNumber =
    parsePositiveInt(input.part_number) ??
    parsePositiveInt(partFileMatch?.[2]) ??
    parsePositiveInt(partLabelMatch?.[1]);

  const partLine =
    parsePositiveInt(input.part_line) ??
    parsePositiveInt(frontierLnMatch?.[1]) ??
    parsePositiveInt(lnMatch?.[1]);

  const projectId = (input.project_id || '').trim() || undefined;

  const mapTarget: AlertMapTarget | null =
    mapFileName || bundleId || mapPage || mapLine
      ? {
          bundleId,
          bundleName,
          mapFileName,
          pageIndex: mapPage,
          lineNumber: mapLine,
        }
      : null;

  const partTarget: AlertPartTarget | null =
    projectId || partFileName || (bundleName && partNumber) || (bundleId && partNumber)
      ? {
          bundleId,
          projectId,
          bundleName,
          partNumber,
          partFileName,
          lineNumber: partLine,
        }
      : null;

  return { mapTarget, partTarget };
}

/**
 * Tokenizes alert/stall prose into plain text spans and clickable links for:
 *  - `*_map.md`, `Scanning '..._map.md' 1344/1570`, `Map Pg 65`
 *  - `*_partN.md`, `Part 2/9`, `Ln 11,844/29,052`, `frontier Ln 11,844`
 */
export function tokenizeAlertTextWithLinks(
  text: string,
  baseInput: AlertNavigationInput
): AlertTextToken[] {
  if (!text) return [];
  const base = parseAlertNavigationTargets(baseInput);
  const pattern =
    /(Scanning\s+'[A-Za-z0-9_.\-]+_map\.md'\s*\d+\s*\/\s*\d+|[A-Za-z0-9_.\-]+_map\.md|\bMap\s+(?:Pg|Ln)\s*[\d,]+|[A-Za-z0-9_.\-]+_part\d+\.md|\bPart\s*\d+(?:\s*\/\s*\d+)?|\bfrontier\s+Ln\s*[\d,]+|\bLn\s*[\d,]+(?:\s*\/\s*[\d,]+)?)/gi;

  const tokens: AlertTextToken[] = [];
  let cursor = 0;
  let match: RegExpExecArray | null;

  while ((match = pattern.exec(text)) !== null) {
    const start = match.index;
    const raw = match[0];
    if (start > cursor) {
      tokens.push({ kind: 'text', text: text.slice(cursor, start) });
    }

    const lower = raw.toLowerCase();
    if (lower.includes('_map.md') || lower.startsWith('map pg') || lower.startsWith('map ln')) {
      const mFile = raw.match(/([A-Za-z0-9_.\-]+_map\.md)/i)?.[1] || base.mapTarget?.mapFileName;
      const scanPg = raw.match(/(\d+)\s*\/\s*\d+/)?.[1];
      const pgNum = lower.startsWith('map pg')
        ? parsePositiveInt(raw.match(/[\d,]+/)?.[0])
        : parsePositiveInt(scanPg) ?? base.mapTarget?.pageIndex;
      const lnNum = lower.startsWith('map ln')
        ? parsePositiveInt(raw.match(/[\d,]+/)?.[0])
        : parsePositiveInt(scanPg) ?? base.mapTarget?.lineNumber;
      tokens.push({
        kind: 'map',
        text: raw,
        target: {
          bundleId: base.mapTarget?.bundleId,
          bundleName: base.mapTarget?.bundleName || deriveBundleNameFromMapFile(mFile),
          mapFileName: mFile,
          pageIndex: pgNum,
          lineNumber: lnNum,
        },
      });
    } else {
      const pFile = raw.match(/([A-Za-z0-9_.\-]+_part(\d+)\.md)/i);
      const pNo = pFile?.[2]
        ? parsePositiveInt(pFile[2])
        : lower.startsWith('part ')
        ? parsePositiveInt(raw.match(/\d+/)?.[0])
        : base.partTarget?.partNumber;
      const lnNum =
        lower.includes('ln ')
          ? parsePositiveInt(raw.match(/[\d,]+/)?.[0])
          : base.partTarget?.lineNumber;
      tokens.push({
        kind: 'part',
        text: raw,
        target: {
          bundleId: base.partTarget?.bundleId,
          projectId: base.partTarget?.projectId,
          bundleName: base.partTarget?.bundleName,
          partNumber: pNo,
          partFileName: pFile?.[1] || base.partTarget?.partFileName,
          lineNumber: lnNum,
        },
      });
    }

    cursor = start + raw.length;
  }

  if (cursor < text.length) {
    tokens.push({ kind: 'text', text: text.slice(cursor) });
  }
  return tokens;
}
