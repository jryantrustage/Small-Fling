import type { BundleMapArtifact, BundleMapFrame, BundleMapOcrLine, FrameData } from '../../types';

export type MapDrawerViewMode = 'image_ocr' | 'image_json' | 'ocr_only';

export function classifyMapOcrLineKind(text: string): 'marker' | 'fence' | 'heading' | 'key' | 'brace' | 'plain' {
  const s = (text || '').trim();
  if (/codescan_map_(start|end)/i.test(s)) return 'marker';
  if (s.startsWith('```')) return 'fence';
  if (s.startsWith('#') || s.startsWith('>')) return 'heading';
  if (/^"[^"]+"\s*:/.test(s)) return 'key';
  if (/^[\{\}\[\],]+$/.test(s)) return 'brace';
  return 'plain';
}

export function frameDataToBundleMapFrame(f: FrameData, idx: number): BundleMapFrame {
  return {
    page_index: Number(f.page_index || idx + 1),
    frame_id: String(f.frame_id || `map_f_${idx + 1}`),
    filename: String(f.filename || `${f.frame_id}.png`),
    file_size: Number(f.file_size || 0),
    image_url: String(f.image_url || `/api/frames/${f.frame_id}/image`),
    thumbnail_url: String(
      f.thumbnail_url || `/api/frames/${f.frame_id}/thumbnail?w=320&h=256&q=80&fmt=webp`
    ),
    top_line: Number(f.top_line || 0),
    safe_bottom_line: Number(f.safe_bottom_line || f.bottom_line || 0),
    bottom_line: Number(f.bottom_line || 0),
    lines_count: Number(f.extracted_line_count || 0),
    has_codescan_map_start: Boolean((f as any).has_codescan_map_start),
    has_codescan_map_end: Boolean((f as any).has_codescan_map_end),
    captured_at: String(f.created_at || ''),
    exists: f.image_available !== false,
  };
}

export function resolveImageSrc(apiBase: string, url?: string, cacheBust?: string): string {
  if (!url) return '';
  const base = url.startsWith('http') || url.startsWith('data:') ? url : `${apiBase}${url}`;
  if (!cacheBust) return base;
  return `${base}${base.includes('?') ? '&' : '?'}v=${encodeURIComponent(cacheBust)}`;
}

export function computeFrameGapIndices(mapFrames: BundleMapFrame[]): number[] {
  const idxs: number[] = [];
  for (let i = 1; i < mapFrames.length; i++) {
    const prev = mapFrames[i - 1];
    const cur = mapFrames[i];
    if (prev.bottom_line > 0 && cur.top_line > 0 && cur.top_line > prev.bottom_line + 1) {
      idxs.push(i);
    }
  }
  return idxs;
}

export interface PartitionedMapFrames {
  /** Frames that make up the recreated `map.json` block (CODESCAN_MAP_START .. CODESCAN_MAP_END) */
  mapJsonEntries: Array<{ frame: BundleMapFrame; globalIndex: number }>;
  /** Frames strictly outside CODESCAN_MAP_START .. CODESCAN_MAP_END (preamble / trailing) */
  outerEntries: Array<{ frame: BundleMapFrame; globalIndex: number }>;
}

/**
 * Partition `_map.md` captured frames into:
 * 1) frames that contribute to `map.json` (overlapping [map_start_line..map_end_line] or marked START..END), and
 * 2) any preamble/trailing frames strictly outside `map.json`.
 * If markers aren't separated (e.g. map_start_line <= 1 or capture still in progress), all frames belong to `map.json`.
 */
export function partitionMapFramesForJson(
  mapFrames: BundleMapFrame[],
  artifact?: BundleMapArtifact | null
): PartitionedMapFrames {
  if (!mapFrames || mapFrames.length === 0) {
    return { mapJsonEntries: [], outerEntries: [] };
  }

  // While live capture or pre-OCR is in progress (or when using a non-OCR placeholder),
  // keep ALL captured frames nested inside `map.json` rather than dumping them into "preamble map frames"!
  const ocrSrc = String(artifact?.ocr_lines_source || '').toLowerCase();
  const parseMode = String(artifact?.parse_mode || '').toLowerCase();
  const isPreOcrOrSynthetic =
    Boolean((artifact as any)?.live_capturing) ||
    ocrSrc === 'pending_ocr' ||
    ocrSrc === 'unscanned_captures' ||
    ocrSrc === 'blocked_by_gaps' ||
    ocrSrc === 'reconstructed_from_snapshot' ||
    parseMode === 'captured_pending_ocr' ||
    parseMode === 'capturing_live' ||
    parseMode === 'blocked_by_gaps' ||
    parseMode === 'frames_only';

  if (isPreOcrOrSynthetic) {
    return {
      mapJsonEntries: mapFrames.map((frame, globalIndex) => ({ frame, globalIndex })),
      outerEntries: [],
    };
  }

  const startLine = Number(artifact?.map_start_line || 0);
  const endLine = artifact?.stop_gate_triggered ? Number(artifact?.map_end_line || 0) : 0;
  const explicitStartIdx = mapFrames.findIndex((f) => Boolean(f.has_codescan_map_start));
  const explicitEndIdx = artifact?.stop_gate_triggered
    ? (() => {
        for (let i = mapFrames.length - 1; i >= 0; i--) {
          if (mapFrames[i].has_codescan_map_end) return i;
        }
        return -1;
      })()
    : -1;

  const mapJsonEntries: Array<{ frame: BundleMapFrame; globalIndex: number }> = [];
  const outerEntries: Array<{ frame: BundleMapFrame; globalIndex: number }> = [];

  for (let i = 0; i < mapFrames.length; i++) {
    const f = mapFrames[i];
    let belongsToJson = true;

    if (startLine > 1 && f.top_line > 0 && f.bottom_line > 0 && f.bottom_line < startLine) {
      belongsToJson = false;
    } else if (endLine > 0 && f.top_line > 0 && f.top_line > endLine) {
      belongsToJson = false;
    } else if (explicitStartIdx > 0 && i < explicitStartIdx && startLine <= 0) {
      belongsToJson = false;
    } else if (explicitEndIdx >= 0 && i > explicitEndIdx && endLine <= 0) {
      belongsToJson = false;
    }

    if (belongsToJson) {
      mapJsonEntries.push({ frame: f, globalIndex: i });
    } else {
      outerEntries.push({ frame: f, globalIndex: i });
    }
  }

  // Fallback safeguard: never leave mapJsonEntries empty when frames exist
  if (mapJsonEntries.length === 0) {
    return {
      mapJsonEntries: mapFrames.map((frame, globalIndex) => ({ frame, globalIndex })),
      outerEntries: [],
    };
  }

  return { mapJsonEntries, outerEntries };
}

export function isOcrLineInFrame(ln: BundleMapOcrLine, frame: BundleMapFrame | null): boolean {
  if (!frame) return false;
  if (ln.frame_id && ln.frame_id === frame.frame_id) return true;
  if (ln.page_index && ln.page_index === frame.page_index) return true;
  if (
    frame.top_line > 0 &&
    frame.bottom_line >= frame.top_line &&
    ln.line_number >= frame.top_line &&
    ln.line_number <= frame.bottom_line
  ) {
    return true;
  }
  return false;
}

export function triggerTextDownload(filename: string, content: string, mime: string): void {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
