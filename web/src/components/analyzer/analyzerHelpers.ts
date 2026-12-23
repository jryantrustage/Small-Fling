import type { HierarchicalLineRecord } from '../../types/dag';
import { normalizeRelPath } from '../../utils/formatters';

export interface VfsFileEntry {
  index?: number;
  path: string;
  normalized_path: string;
  ext: string;
  size?: number;
  expected_size?: number;
  actual_size?: number;
  size_delta?: number;
  size_matches?: boolean;
  expected_lines: number;
  actual_lines: number;
  line_count_delta?: number;
  lines_matches?: boolean;
  line_count_matches?: boolean;
  expected_chars?: number;
  actual_chars?: number;
  chars_delta?: number;
  chars_matches?: boolean;
  has_start_marker?: boolean;
  has_end_marker?: boolean;
  markers_paired?: boolean;
  all_metrics_match?: boolean;
  distinct_verification?: {
    size?: { expected: number; actual: number; delta: number; matches: boolean };
    lines?: { expected: number; actual: number; delta: number; matches: boolean };
    chars?: { expected: number; actual: number; delta: number; matches: boolean };
    markers?: {
      start_md_line: number;
      end_md_line: number;
      has_start_marker: boolean;
      has_end_marker: boolean;
      paired: boolean;
    };
    all_match?: boolean;
    mismatch_reasons?: string[];
  };
  mismatch_reasons?: string[];
  content: string;
  tag_start_md_line?: number;
  start_md_line: number;
  end_md_line: number;
  source_frame_ids: string[];
  tag_status: string;
  renamed_from?: string | null;
  part_number?: number;
  total_parts?: number;
  part_start_line?: number;
  part_end_line?: number;
  pre_compile_fixes_count?: number;
  col0_risk_lines?: number[];
}

export interface CompilerDiagnostic {
  file: string;
  line: number;
  column: number;
  code: number;
  category: string;
  message: string;
  global_md_line: number;
  frame_id?: string;
  snippet?: string;
}

export interface LineLoupeData {
  status: string;
  global_md_line: number;
  frame_id: string;
  ink_pixels: number;
  blank_locked: boolean;
  current_ocr_text: string;
  rapidocr_text: string;
  vlm_re_transcription: string;
  re_transcribed_text: string;
  symbol_repair_candidates: string[];
  cropped_data_url: string;
}

export interface FindVfsFileOptions {
  fuzzy?: boolean;
  bundleMargin?: boolean;
  partNumber?: number;
  gutterLine?: number;
  frameId?: string;
}

export function findVfsFile(
  vfsFiles: VfsFileEntry[],
  targetPath?: string | null,
  bundleLine?: number | null,
  options?: FindVfsFileOptions
): VfsFileEntry | undefined {
  if (!vfsFiles.length) return undefined;
  const clean = normalizeRelPath(targetPath);

  if (clean) {
    const exact = vfsFiles.find(
      (f) => normalizeRelPath(f.normalized_path) === clean || normalizeRelPath(f.path) === clean
    );
    if (exact) return exact;

    if (options?.fuzzy) {
      const cleanLower = clean.toLowerCase();
      const ciMatch = vfsFiles.find(
        (f) =>
          normalizeRelPath(f.normalized_path).toLowerCase() === cleanLower ||
          normalizeRelPath(f.path).toLowerCase() === cleanLower
      );
      if (ciMatch) return ciMatch;

      const suffixMatch = vfsFiles.find((f) => {
        const np = normalizeRelPath(f.normalized_path).toLowerCase();
        const fp = normalizeRelPath(f.path).toLowerCase();
        return np.endsWith(`/${cleanLower}`) || fp.endsWith(`/${cleanLower}`) || cleanLower.endsWith(`/${np}`);
      });
      if (suffixMatch) return suffixMatch;
    }
  }

  const bl = Number(bundleLine || 0);
  if (bl > 0) {
    const byBundle = vfsFiles.find((f) => {
      if (options?.bundleMargin) {
        const lo = Math.max(1, (f.tag_start_md_line ?? f.start_md_line) - 2);
        const hi = (f.end_md_line || f.start_md_line + f.actual_lines) + 1;
        return bl >= lo && bl <= hi;
      }
      const s = Number(f.tag_start_md_line || f.start_md_line || 0);
      const e = Number(f.end_md_line || 0);
      return s > 0 && e >= s && bl >= s && bl <= e;
    });
    if (byBundle) return byBundle;
  }

  if (options?.gutterLine && options.gutterLine > 0 && options.partNumber) {
    const gl = options.gutterLine;
    const pn = options.partNumber;
    const byPart = vfsFiles.find((f) => {
      if ((f.part_number ?? 1) !== pn) return false;
      return (
        f.part_start_line != null &&
        f.part_end_line != null &&
        gl >= Math.max(1, f.part_start_line - 2) &&
        gl <= f.part_end_line + 1
      );
    });
    if (byPart) return byPart;
  }

  if (options?.frameId) {
    const fid = options.frameId;
    const byFrame = vfsFiles.find((f) => Array.isArray(f.source_frame_ids) && f.source_frame_ids.includes(fid));
    if (byFrame) return byFrame;
  }

  if (clean && options?.fuzzy) {
    const baseNameLower = clean.toLowerCase().split('/').pop() || clean.toLowerCase();
    return vfsFiles.find((f) => (normalizeRelPath(f.normalized_path).toLowerCase().split('/').pop() || '') === baseNameLower);
  }

  return undefined;
}

export function resolveFrameIdForLine(
  lineRec: HierarchicalLineRecord | null | undefined,
  bundleLine: number,
  gutterLine: number,
  lineToFrameMap: Record<string, any>,
  sourceFrameIds?: string[]
): string {
  if (lineRec?.frame_id) return lineRec.frame_id;
  if (bundleLine > 0) {
    const l2f = lineToFrameMap[String(bundleLine)];
    if (typeof l2f === 'string' && l2f) return l2f;
    if (l2f && typeof l2f === 'object' && l2f.frame_id) return String(l2f.frame_id);
  }
  if (Array.isArray(sourceFrameIds) && sourceFrameIds.length > 0) {
    for (const sfid of sourceFrameIds) {
      const m = /^frame_(\d+)_(\d+)/.exec(sfid);
      if (m && gutterLine >= Number(m[1]) && gutterLine <= Number(m[2])) {
        return sfid;
      }
    }
    return sourceFrameIds[0];
  }
  return '';
}

export function formatDiagCode(code: number | string): string {
  const s = String(code);
  return /^[A-Z]+/.test(s) ? s : `TS${s}`;
}

export function buildSandboxPreviewHtml(params: {
  vfsFiles: VfsFileEntry[];
  editorLines: string[];
  activeFile: VfsFileEntry | null;
  errorCount: number;
}): string {
  const { vfsFiles, editorLines, activeFile, errorCount } = params;
  const cssContent = vfsFiles
    .filter((f) => f.ext === 'css')
    .map((f) => f.content)
    .join('\n');
  const selectedCode = editorLines.join('\n');
  const fileLabel = activeFile ? activeFile.normalized_path || activeFile.path : 'No file selected';

  return `<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  body { margin: 0; padding: 14px; background: #0d1117; color: #e6edf3; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, monospace; font-size: 12px; }
  .sb-card { background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 12px; margin-bottom: 10px; }
  .sb-badge { display: inline-block; padding: 2px 7px; border-radius: 999px; font-size: 10px; font-weight: 700; background: ${errorCount === 0 ? 'rgba(0,255,157,0.15)' : 'rgba(248,81,73,0.18)'}; color: ${errorCount === 0 ? '#00ff9d' : '#f85149'}; border: 1px solid ${errorCount === 0 ? 'rgba(0,255,157,0.4)' : 'rgba(248,81,73,0.4)'}; }
  pre { margin: 8px 0 0; padding: 8px; background: #090d13; border: 1px solid #21262d; border-radius: 6px; overflow-x: auto; font-size: 11px; color: #79c0ff; }
  ${cssContent}
</style>
</head>
<body>
  <div class="sb-card">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
      <strong style="color:#58a6ff;">Sandbox VFS Runtime</strong>
      <span class="sb-badge">${errorCount === 0 ? '✔ AST COMPILABLE' : `${errorCount} TS DIAGNOSTIC(S)`}</span>
    </div>
    <div style="color:#8b949e;font-size:11px;">Active Module: <code style="color:#00ff9d;">${fileLabel}</code> (${editorLines.length} lines)</div>
    <div style="color:#8b949e;font-size:11px;margin-top:3px;">VFS Bundle: ${vfsFiles.length} file(s) mounted in memory &amp; disk</div>
    <pre>${selectedCode.slice(0, 600).replace(/</g, '&lt;').replace(/>/g, '&gt;')}</pre>
  </div>
</body>
</html>`;
}
