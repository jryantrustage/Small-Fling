import React, { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react';
import { ChevronDown, RefreshCw } from 'lucide-react';

interface WorksheetColumn {
  column: number;
  label: string;
}

interface RowsResponse {
  rowCount: number;
  rows: Array<{ row: number; values: unknown[] }>;
}

type LoadStage = 'files' | 'read' | 'parse' | 'convert' | 'controls';
interface StageProgress { done: number; total: number; sheet?: string }
interface OutlineSheet { name: string; rowCount: number; columns: WorksheetColumn[] }
type OutlineMessage =
  | { type: 'progress'; stage: 'read' | 'parse' | 'convert'; done: number; total: number; sheet?: string }
  | { type: 'outline'; sheets: OutlineSheet[]; cached: boolean; parseMs: number; bytes: number }
  | { type: 'error'; error: string };

const STAGES: Array<{ id: LoadStage; label: string; unit: (done: number, total: number) => string }> = [
  { id: 'files', label: 'Find workbook files', unit: (done) => `${done} file(s)` },
  { id: 'read', label: 'Read file', unit: (done, total) => `${formatBytes(done)} / ${formatBytes(total)}` },
  { id: 'parse', label: 'Parse workbook', unit: (done, total) => `${done} / ${total}` },
  { id: 'convert', label: 'Convert worksheets', unit: (done, total) => `${done} / ${total} sheets` },
  { id: 'controls', label: 'Build sheet & column controls', unit: (done, total) => `${done} / ${total} sheets` },
];

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

const LoadProgress: React.FC<{ progress: Partial<Record<LoadStage, StageProgress>>; stages: LoadStage[]; failed: boolean }> = ({ progress, stages, failed }) => {
  const visible = STAGES.filter((stage) => stages.includes(stage.id));
  const fraction = (id: LoadStage) => { const p = progress[id]; return !p ? 0 : p.total === 0 ? (p.done > 0 ? 1 : 0) : Math.min(1, p.done / p.total); };
  const overall = visible.reduce((sum, stage) => sum + fraction(stage.id), 0) / visible.length;
  const current = visible.find((stage) => fraction(stage.id) < 1);
  return (
    <div className={`load-progress ${failed ? 'load-progress-failed' : ''}`} role="progressbar" aria-label="Workbook loading progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(overall * 100)}>
      <div className="load-progress-summary">
        <span>{failed ? `Failed during: ${current?.label ?? 'loading'}` : current ? `Step ${visible.indexOf(current) + 1} of ${visible.length}: ${current.label}${progress[current.id]?.sheet ? ` - ${progress[current.id]!.sheet}` : ''}` : 'Ready'}</span>
        <span>{Math.round(overall * 100)}%</span>
      </div>
      <div className="load-progress-track"><div className="load-progress-fill" style={{ width: `${overall * 100}%` }} /></div>
      <ol className="load-progress-steps">
        {visible.map((stage) => {
          const p = progress[stage.id];
          const value = fraction(stage.id);
          const state = value >= 1 ? 'done' : stage === current ? (failed ? 'failed' : 'active') : 'pending';
          return (
            <li key={stage.id} className={`load-step load-step-${state}`}>
              <span className="load-step-icon">{state === 'done' ? '✓' : state === 'failed' ? '!' : state === 'active' ? '…' : '○'}</span>
              <span className="load-step-label">{stage.label}</span>
              <span className="load-step-track"><span style={{ width: `${value * 100}%` }} /></span>
              <span className="load-step-count">{p ? stage.unit(p.done, p.total) : 'waiting'}</span>
            </li>
          );
        })}
      </ol>
    </div>
  );
};

export interface ConvertWorkbookConfig {
  selectedFile?: string;
  selectedSheet?: string;
  selectedColumns?: number[];
  selectedSheets?: string[];
  sheetSelections?: Record<string, { selectedColumns?: number[]; rowStart?: number; rowEnd?: number }>;
  rowStart?: number;
  rowEnd?: number;
}

interface ConvertWorkbookPanelProps {
  config: ConvertWorkbookConfig;
  onChange: (patch: ConvertWorkbookConfig) => void;
}

/** "Convert Workbook to JSON" node's custom form: pick a file from /input, a sheet inside it, which
 * columns/row range to include, preview the transformed rows on demand, and optionally persist that
 * conversion into the local DB right away instead of waiting for the next full workflow run. */
export const ConvertWorkbookPanel: React.FC<ConvertWorkbookPanelProps> = ({ config, onChange }) => {
  const pickerId = useId();
  const pickerTriggerRef = useRef<HTMLButtonElement>(null);
  const [files, setFiles] = useState<string[] | null>(null);
  const [loadingFiles, setLoadingFiles] = useState(false);
  const [filesError, setFilesError] = useState<string | null>(null);
  const [pickerOpen, setPickerOpen] = useState(!config.selectedFile);
  const [fileSearch, setFileSearch] = useState('');
  const [outline, setOutline] = useState<OutlineSheet[] | null>(null);
  const [outlineInfo, setOutlineInfo] = useState<{ cached: boolean; parseMs: number; bytes: number } | null>(null);
  const [progress, setProgress] = useState<Partial<Record<LoadStage, StageProgress>>>({});
  const [activeSheet, setActiveSheet] = useState(config.selectedSheet ?? '');
  const [rows, setRows] = useState<RowsResponse | null>(null);
  const [loadingRows, setLoadingRows] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadFiles = useCallback(async () => {
    setLoadingFiles(true);
    setFilesError(null);
    setProgress((prev) => ({ ...prev, files: { done: 0, total: 1 } }));
    try {
      const res = await fetch('/api/input-files', { cache: 'no-store' });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error ?? `Listing failed (${res.status})`);
      const list = (body as string[]).filter((name) => !name.startsWith('~$'));
      setFiles(list);
      setProgress((prev) => ({ ...prev, files: { done: list.length, total: list.length } }));
    } catch (err) {
      setFiles([]);
      setFilesError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoadingFiles(false);
    }
  }, []);

  useEffect(() => {
    void loadFiles();
  }, [loadFiles]);

  const selectFile = useCallback((file: string) => {
    setPickerOpen(false);
    setActiveSheet('');
    setRows(null);
    onChange({
      selectedFile: file || undefined,
      selectedSheet: undefined,
      selectedSheets: undefined,
      selectedColumns: undefined,
      rowStart: undefined,
      rowEnd: undefined,
      sheetSelections: {},
    });
  }, [onChange]);

  const filteredFiles = useMemo(() => {
    if (!files) return [];
    const q = fileSearch.trim().toLowerCase();
    return q ? files.filter((f) => f.toLowerCase().includes(q)) : files;
  }, [files, fileSearch]);

  useEffect(() => {
    setOutline(null);
    setOutlineInfo(null);
    if (!config.selectedFile) return;
    const controller = new AbortController();
    setProgress((previous) => ({ files: previous.files, read: { done: 0, total: 0 } }));
    setError(null);
    (async () => {
      const response = await fetch(`/api/input-files/${encodeURIComponent(config.selectedFile!)}/outline`, { signal: controller.signal });
      if (!response.ok || !response.body) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.error ?? `Loading workbook failed (${response.status})`);
      }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      for (;;) {
        const { value, done } = await reader.read();
        buffer += decoder.decode(value, { stream: !done });
        const lines = buffer.split('\n');
        buffer = done ? '' : lines.pop() ?? '';
        for (const line of lines.filter(Boolean)) {
          const message = JSON.parse(line) as OutlineMessage;
          if (message.type === 'progress') setProgress((previous) => ({ ...previous, [message.stage]: { done: message.done, total: message.total, sheet: message.sheet } }));
          else if (message.type === 'error') throw new Error(message.error);
          else {
            const total = message.sheets.length;
            setProgress((previous) => ({ ...previous, controls: { done: total, total } }));
            setOutline(message.sheets);
            setOutlineInfo({ cached: message.cached, parseMs: message.parseMs, bytes: message.bytes });
          }
        }
        if (done) break;
      }
    })().catch((err) => { if (!controller.signal.aborted) setError(err instanceof Error ? err.message : String(err)); });
    return () => controller.abort();
  }, [config.selectedFile]);

  const sheets = useMemo(() => outline?.map((sheet) => sheet.name) ?? [], [outline]);
  const columns: WorksheetColumn[] = useMemo(() => outline?.find((sheet) => sheet.name === activeSheet)?.columns ?? [], [outline, activeSheet]);

  const activeSelection = useMemo(() => config.sheetSelections?.[activeSheet] ?? { selectedColumns: config.selectedColumns, rowStart: config.rowStart, rowEnd: config.rowEnd }, [activeSheet, config.rowEnd, config.rowStart, config.selectedColumns, config.sheetSelections]);
  const selectedSheets = useMemo(() => config.selectedSheets ?? (config.selectedSheet ? [config.selectedSheet] : sheets), [config.selectedSheet, config.selectedSheets, sheets]);

  useEffect(() => {
    if ((!activeSheet || (sheets.length > 0 && !sheets.includes(activeSheet))) && selectedSheets.length > 0) {
      setActiveSheet(selectedSheets[0]);
    } else if (!activeSheet && sheets.length > 0) {
      setActiveSheet(sheets[0]);
    }
  }, [activeSheet, selectedSheets, sheets]);

  const loadRows = useCallback((signal?: AbortSignal) => {
    if (!config.selectedFile || !activeSheet || !outline) return;
    setLoadingRows(true);
    setError(null);
    fetch(`/api/input-files/${encodeURIComponent(config.selectedFile)}/sheets/${encodeURIComponent(activeSheet)}/rows`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(activeSelection),
      signal,
    })
      .then(async (res) => { const body = await res.json(); if (!res.ok) throw new Error(body.error ?? `Preview failed (${res.status})`); return body as RowsResponse; })
      .then(setRows)
      .catch((err) => { if (!signal?.aborted) setError(err instanceof Error ? err.message : String(err)); })
      .finally(() => { if (!signal?.aborted) setLoadingRows(false); });
  }, [config.selectedFile, activeSheet, activeSelection, outline]);

  useEffect(() => {
    const controller = new AbortController();
    // Debounced so typing a row bound or toggling several columns issues one preview request.
    const timer = setTimeout(() => loadRows(controller.signal), 250);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [loadRows]);

  const updateSheetSelection = (sheet: string, patch: { selectedColumns?: number[]; rowStart?: number; rowEnd?: number }) => {
    const nextSheetSelections = { ...(config.sheetSelections ?? {}), [sheet]: { ...(config.sheetSelections?.[sheet] ?? {}), ...patch } };
    onChange({ ...config, selectedSheet: sheet, selectedSheets: selectedSheets.includes(sheet) ? selectedSheets : [...selectedSheets, sheet], sheetSelections: nextSheetSelections });
  };

  const toggleSheet = (sheet: string) => {
    const next = selectedSheets.includes(sheet) ? selectedSheets.filter((name) => name !== sheet) : [...selectedSheets, sheet];
    const nextActive = next.includes(activeSheet) ? activeSheet : next[0] ?? sheet;
    setActiveSheet(nextActive);
    onChange({ ...config, selectedSheet: nextActive || undefined, selectedSheets: next, selectedColumns: undefined, rowStart: undefined, rowEnd: undefined });
  };

  const toggleColumn = (column: number) => {
    const current = activeSelection.selectedColumns ?? columns.map((column) => column.column);
    const next = current.includes(column) ? current.filter((c) => c !== column) : [...current, column];
    updateSheetSelection(activeSheet, { selectedColumns: next });
  };

  const saveToDb = async () => {
    if (!config.selectedFile) return;
    setSaving(true);
    setSaveMessage(null);
    setError(null);
    try {
      const response = await fetch(`/api/input-files/${encodeURIComponent(config.selectedFile)}/convert`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...config, sheet: config.selectedSheet, selectedSheets }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body.error ?? `Save failed with status ${response.status}`);
      setSaveMessage(`Saved run #${body.runId} (${body.worksheetCount} worksheet(s)) to the local DB.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  };

  const loadingOutline = Boolean(config.selectedFile) && !outline;
  return (
    <div className="form-field">
      <div className="database-object-picker">
        <label id={`${pickerId}-label`}>Workbook file (from /input)</label>
        <div className="database-object-controls">
          <button
            ref={pickerTriggerRef}
            type="button"
            className="database-object-trigger"
            aria-labelledby={`${pickerId}-label ${pickerId}-selection`}
            aria-expanded={pickerOpen}
            aria-controls={`${pickerId}-options`}
            onClick={() => {
              const nextOpen = !pickerOpen;
              setPickerOpen(nextOpen);
              if (nextOpen) void loadFiles();
            }}
            data-tour-id='ConvertWorkbookPanel:ConvertWorkbookPanel:select:select-a-file'
          >
            <span id={`${pickerId}-selection`}>
              {files === null && loadingFiles
                ? 'Loading workbook files from /input…'
                : config.selectedFile || 'Select a file…'}
            </span>
            <ChevronDown size={16} />
          </button>
          <button
            type="button"
            className="workflow-icon-button"
            title="Refresh workbook files in /input"
            aria-label="Refresh workbook files in /input"
            disabled={loadingFiles}
            onClick={() => void loadFiles()}
          >
            <RefreshCw size={16} />
          </button>
        </div>
        {files === null ? (
          <LoadProgress progress={progress} stages={['files']} failed={false} />
        ) : files.length === 0 ? (
          <div className="modal-empty">{filesError ? `Could not list /input: ${filesError}` : 'No .xlsx/.xlsm/.xls files found in /input.'}</div>
        ) : (
          pickerOpen && (
            <div
              id={`${pickerId}-options`}
              className="database-object-options"
              onKeyDown={(event) => {
                if (event.key === 'Escape') {
                  event.preventDefault();
                  event.stopPropagation();
                  setPickerOpen(false);
                  pickerTriggerRef.current?.focus();
                }
              }}
            >
              {files.length > 3 && (
                <label>
                  Search workbook files
                  <input
                    type="search"
                    placeholder="Filter files in /input…"
                    value={fileSearch}
                    onChange={(event) => setFileSearch(event.target.value)}
                  />
                </label>
              )}
              <div className="database-object-list" role="listbox" aria-label="Workbook files in /input" aria-busy={loadingFiles}>
                <h4>Workbooks in /input ({filteredFiles.length})</h4>
                {filteredFiles.map((file) => (
                  <button
                    key={file}
                    type="button"
                    role="option"
                    aria-selected={file === config.selectedFile}
                    className="database-object-option"
                    aria-pressed={file === config.selectedFile}
                    onClick={() => selectFile(file)}
                  >
                    <span>{file}</span>
                    <small>{file === config.selectedFile ? 'selected' : 'workbook'}</small>
                  </button>
                ))}
                {!filteredFiles.length && (
                  <div role="status">No workbook files match your search.</div>
                )}
              </div>
            </div>
          )
        )}
      </div>

      {loadingOutline && <LoadProgress progress={progress} stages={['files', 'read', 'parse', 'convert', 'controls']} failed={Boolean(error)} />}

      {config.selectedFile && outline && (
        <>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
            <label style={{ marginBottom: 0 }}>
              Sheets ({selectedSheets.length} of {sheets.length} selected)
              {outlineInfo && <span className="load-progress-meta"> · {formatBytes(outlineInfo.bytes)} · {outlineInfo.cached ? 'cached' : `parsed in ${(outlineInfo.parseMs / 1000).toFixed(1)}s`}</span>}
            </label>
            {activeSheet && sheets.length > 1 && (
              <button
                type="button"
                className="chip-clear-btn"
                title={`Select only "${activeSheet}"`}
                onClick={() =>
                  onChange({
                    ...config,
                    selectedSheet: activeSheet,
                    selectedSheets: [activeSheet],
                  })
                }
                data-tour-id="ConvertWorkbookPanel:ConvertWorkbookPanel:button:only-active-sheet"
              >
                Only &ldquo;{activeSheet}&rdquo;
              </button>
            )}
          </div>
          {sheets.length === 0 ? (
            <div className="modal-empty">This workbook has no worksheets.</div>
          ) : (
            <div className="convert-sheet-picker">
              {outline.map(({ name: sheet, rowCount }) => (
                <label key={sheet} className={`convert-sheet-option ${activeSheet === sheet ? 'convert-sheet-option-active' : ''}`}>
                  <input type="checkbox" checked={selectedSheets.includes(sheet)} onChange={() => toggleSheet(sheet)} data-tour-id='ConvertWorkbookPanel:ConvertWorkbookPanel:input:checkbox' />
                  <button type="button" title={`${rowCount} row(s)`} onClick={() => { setActiveSheet(sheet); if (!selectedSheets.includes(sheet)) toggleSheet(sheet); }} data-tour-id='ConvertWorkbookPanel:ConvertWorkbookPanel:button:rows'>{sheet}</button>
                </label>
              ))}
            </div>
          )}
        </>
      )}

      {activeSheet && selectedSheets.includes(activeSheet) && columns.length > 0 && (
        <>
          <label>Columns to include for {activeSheet} ({activeSelection.selectedColumns?.length ?? columns.length} of {columns.length})</label>
          <div className="sheet-multiselect">
            {columns.map((col) => (
              <label key={col.column} className="sheet-multiselect-row">
                <input type="checkbox" checked={activeSelection.selectedColumns === undefined || activeSelection.selectedColumns.includes(col.column)} onChange={() => toggleColumn(col.column)} data-tour-id='ConvertWorkbookPanel:ConvertWorkbookPanel:input:checkbox-2' />
                {col.label}
              </label>
            ))}
          </div>

          <label>Row range</label>
          <div className="worksheet-preview-row-range">
            <input type="number" placeholder="Start row" value={activeSelection.rowStart ?? ''} onChange={(e) => updateSheetSelection(activeSheet, { rowStart: e.target.value ? Number(e.target.value) : undefined })} data-tour-id='ConvertWorkbookPanel:ConvertWorkbookPanel:input:start-row' />
            <span>to</span>
            <input type="number" placeholder={rows ? `End row (of ${rows.rowCount})` : 'End row'} value={activeSelection.rowEnd ?? ''} onChange={(e) => updateSheetSelection(activeSheet, { rowEnd: e.target.value ? Number(e.target.value) : undefined })} data-tour-id='ConvertWorkbookPanel:ConvertWorkbookPanel:input:end-row' />
          </div>

          <div className="worksheet-preview-header">
            <label style={{ margin: 0 }}>Transformed rows {rows ? `(showing ${rows.rows.length} of ${rows.rowCount})` : ''}</label>
            <button type="button" className="btn-icon" title="Refresh preview" onClick={() => loadRows()} disabled={loadingRows} data-tour-id='ConvertWorkbookPanel:ConvertWorkbookPanel:button:refresh-preview'>
              {loadingRows ? '…' : '↻'}
            </button>
          </div>
          <div className="worksheet-preview-scroll">
            <table className="worksheet-preview-table">
              <thead>
                <tr>
                  <th>Row</th>
                  {columns.filter((col) => activeSelection.selectedColumns === undefined || activeSelection.selectedColumns.includes(col.column)).map((col) => <th key={col.column}>{col.label}</th>)}
                </tr>
              </thead>
              <tbody>
                {(rows?.rows ?? []).map((row) => (
                  <tr key={row.row}>
                    <td>{row.row}</td>
                    {row.values.map((value, i) => <td key={i}>{value == null ? '' : String(value)}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="wiql-test-row">
            <button className="btn-secondary" onClick={saveToDb} disabled={saving} data-tour-id='ConvertWorkbookPanel:ConvertWorkbookPanel:button:saving'>{saving ? 'Saving…' : 'Save to Local DB'}</button>
            {saveMessage && <span className="wiql-test-result">{saveMessage}</span>}
          </div>
        </>
      )}

      {error && <div className="modal-error">{error}</div>}
    </div>
  );
};
