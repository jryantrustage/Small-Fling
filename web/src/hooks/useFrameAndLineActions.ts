import { useState, useCallback } from 'react';
import type { Dispatch, MutableRefObject, SetStateAction } from 'react';
import type { FrameData, LineData, TokenStats } from '../types';
import type { TelemetryData, TelemetryEvent } from '../TelemetryToaster';
import type { SequentialRescanStatus } from '../components/workspace/CaptureWorkspacePanes';
import { api, apiJson, getActiveApiBase } from '../utils/apiClient';
import { useLatestRef } from './useLatestRef';

export interface UseFrameAndLineActionsParams {
  frames: FrameData[];
  setFrames: Dispatch<SetStateAction<FrameData[]>>;
  sortedFrames: FrameData[];
  activeFrame: FrameData | null;
  selectedFrameId: string | null;
  setSelectedFrameId: Dispatch<SetStateAction<string | null>>;
  ocrInspectImageId: string;
  setOcrInspectImageId: Dispatch<SetStateAction<string>>;
  documentData: { total_lines: number; issue_count: number; min_line: number; max_line: number; lines: LineData[] };
  setDocumentData: Dispatch<SetStateAction<{ total_lines: number; issue_count: number; min_line: number; max_line: number; lines: LineData[] }>>;
  setTokenStats: Dispatch<SetStateAction<TokenStats>>;
  setTelemetry: Dispatch<SetStateAction<TelemetryData>>;
  selectedFrameIds: Set<string>;
  setSelectedFrameIds: Dispatch<SetStateAction<Set<string>>>;
  selectedLineNumbers: Set<number>;
  setSelectedLineNumbers: Dispatch<SetStateAction<Set<number>>>;
  sequentialRescanStatus: SequentialRescanStatus;
  setSequentialRescanStatus: Dispatch<SetStateAction<SequentialRescanStatus>>;
  scrollToLineRef: MutableRefObject<((lineNumber: number) => void) | null>;
  analyzingProjectIdRef?: MutableRefObject<string | null>;
  fetchData: () => Promise<void>;
  addTelemetryEvent: (category: TelemetryEvent['category'], message: string, data?: any, dag?: TelemetryEvent['dag']) => void;
  confirm: (opts: { title: string; message: string; variant?: 'info' | 'warning' | 'danger'; confirmText?: string }) => Promise<boolean>;
  showAlert: (opts: { title: string; message: string; variant?: 'info' | 'warning' | 'danger' }) => Promise<unknown>;
}

export function useFrameAndLineActions(p: UseFrameAndLineActionsParams) {
  const [lazyFromLine, setLazyFromLine] = useState<number>(1);
  const [lazyToLine, setLazyToLine] = useState<number>(60);
  const [lazyFromInput, setLazyFromInput] = useState<string>('1');
  const [lazyToInput, setLazyToInput] = useState<string>('60');
  const [lazyWindowSize, setLazyWindowSize] = useState<number>(50);
  const [followCurrentProcess, setFollowCurrentProcess] = useState<boolean>(true);
  const [isLoadingLazyLines, setIsLoadingLazyLines] = useState<boolean>(false);

  const [isBatchDeletingFrames, setIsBatchDeletingFrames] = useState(false);
  const [reprocessingFrameId, setReprocessingFrameId] = useState<string | null>(null);
  const [deletingFrameId, setDeletingFrameId] = useState<string | null>(null);
  const [selectedLine, setSelectedLine] = useState<LineData | null>(null);
  const [isBatchDeletingLines, setIsBatchDeletingLines] = useState(false);
  const [editingLine, setEditingLine] = useState<LineData | null>(null);
  const [editText, setEditText] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [filterMode, setFilterMode] = useState<'all' | 'issues'>('all');
  const [isScanningOcr, setIsScanningOcr] = useState(false);
  const [scanStatusMsg, setScanStatusMsg] = useState('');

  const pRef = useLatestRef(p);

  const fetchLazyLines = useCallback(async (from?: number, to?: number, follow?: boolean, explicitProjectId?: string) => {
    try {
      setIsLoadingLazyLines(true);
      const params = new URLSearchParams();
      const targetPid = explicitProjectId || pRef.current.analyzingProjectIdRef?.current || null;
      const effectiveFollow = Boolean(follow && !targetPid);
      if (effectiveFollow) params.set('follow_current', 'true');
      else {
        if (from !== undefined && from > 0) params.set('from_line', String(from));
        if (to !== undefined && to > 0) params.set('to_line', String(to));
      }
      if (targetPid) params.set('project_id', targetPid);
      params.set('limit', String(lazyWindowSize));
      const res = await api(`/api/document/lines?${params.toString()}`);
      if (res.ok) {
        const d = await res.json();
        if (d && Array.isArray(d.lines)) {
          pRef.current.setDocumentData((prev) => ({
            ...prev,
            total_lines: d.total_lines ?? prev.total_lines,
            min_line: d.min_line ?? prev.min_line,
            max_line: d.max_line ?? prev.max_line,
            lines: d.lines,
          }));
          if (d.from_line) {
            setLazyFromLine(d.from_line);
            setLazyFromInput(String(d.from_line));
            if (!follow && pRef.current.scrollToLineRef.current) pRef.current.scrollToLineRef.current(d.from_line);
          }
          if (d.to_line) {
            setLazyToLine(d.to_line);
            setLazyToInput(String(d.to_line));
          }
        }
      }
    } catch (e) {
      console.error('[App] fetchLazyLines error:', e);
    } finally {
      setIsLoadingLazyLines(false);
    }
  }, [lazyWindowSize, pRef]);

  const handleScanFrameOcr = async () => {
    const cur = pRef.current;
    if (!cur.activeFrame) return;
    setIsScanningOcr(true);
    setScanStatusMsg('Scanning with local model...');
    try {
      const res = await api(`/api/frames/${cur.activeFrame.frame_id}/scan`, { method: 'POST' });
      if (res.ok) {
        const d = await res.json();
        setScanStatusMsg(`Scan OK: ${d.extracted_line_count} lines`);
        const doc = await apiJson<any>('/api/document');
        if (doc) { cur.setDocumentData(doc); if (doc.token_stats) cur.setTokenStats(doc.token_stats); }
      } else setScanStatusMsg('Scan error');
    } catch { setScanStatusMsg('Scan failed'); }
    finally { setIsScanningOcr(false); }
  };

  const handleSaveLineEdit = async () => {
    if (!editingLine) return;
    const res = await api(`/api/lines/${editingLine.line_number}/edit`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: editText }) });
    if (res.ok) { setEditingLine(null); await pRef.current.fetchData(); }
  };

  const handleDeleteFrame = async (id: string, e?: React.MouseEvent | React.TouchEvent) => {
    e?.stopPropagation();
    const cur = pRef.current;
    const ok = await cur.confirm({ title: 'Delete Frame', message: 'Delete this frame from the document? Invalid lines will be replaced and frontier will recover.', variant: 'danger', confirmText: 'Delete & Recover' });
    if (!ok) return;
    setDeletingFrameId(id);
    try {
      const idx = cur.sortedFrames.findIndex((f) => f.frame_id === id);
      const fallbackFrame = idx > 0 ? cur.sortedFrames[idx - 1] : (cur.sortedFrames.length > 1 ? cur.sortedFrames[1] : null);
      const res = await api(`/api/frames/${id}`, { method: 'DELETE' });
      if (res.ok || res.status === 404) {
        const data = await res.json().catch(() => null);
        cur.setFrames((prev) => prev.filter((f) => f.frame_id !== id));
        if (cur.selectedFrameId === id) cur.setSelectedFrameId(fallbackFrame?.frame_id || null);
        if (cur.ocrInspectImageId === id) cur.setOcrInspectImageId(fallbackFrame?.frame_id || '');
        if (data?.recovery?.frontier_bottom_line !== undefined) cur.setTelemetry((prev) => ({ ...prev, current_bottom_line: data.recovery.frontier_bottom_line }));
        await cur.fetchData();
      }
    } finally { setDeletingFrameId(null); }
  };

  const handleReprocessFrame = async (id: string, e?: React.MouseEvent) => {
    e?.stopPropagation();
    setReprocessingFrameId(id);
    try { await api(`/api/frames/${id}/reprocess`, { method: 'POST' }); await pRef.current.fetchData(); }
    finally { setReprocessingFrameId(null); }
  };

  const handleReprocessAllFailed = async () => {
    for (const f of pRef.current.frames.filter((fr) => fr.status.startsWith('error'))) await handleReprocessFrame(f.frame_id);
  };

  const handleUpdateFramePosition = async (id: string, delta: number) => {
    const cur = pRef.current;
    const target = cur.frames.find((f) => f.frame_id === id);
    if (!target) return;
    const newOffset = (target.custom_offset_y || 0) + delta;
    cur.setFrames((prev) => prev.map((f) => (f.frame_id === id ? { ...f, custom_offset_y: newOffset } : f)));
    await api(`/api/frames/${id}/position`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ custom_offset_y: newOffset }) });
  };

  const handleToggleSelectFrame = (fid: string, e: React.MouseEvent | React.ChangeEvent) => {
    e.stopPropagation();
    pRef.current.setSelectedFrameIds((prev) => { const next = new Set(prev); if (next.has(fid)) next.delete(fid); else next.add(fid); return next; });
  };

  const handleToggleSelectAllFrames = () => {
    const cur = pRef.current;
    cur.setSelectedFrameIds((prev) => (prev.size === cur.frames.length ? new Set() : new Set(cur.frames.map((f) => f.frame_id))));
  };

  const handleDeleteSelectedFrames = async () => {
    const cur = pRef.current;
    if (cur.selectedFrameIds.size === 0) return;
    const count = cur.selectedFrameIds.size;
    if (!(await cur.confirm({ title: 'Batch Delete Captured Frames', message: `Are you sure you want to permanently delete ${count} selected frame(s)? This will remove their OCR lines from the document.` }))) return;
    setIsBatchDeletingFrames(true);
    try {
      const res = await api('/api/frames/batch-delete', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ frame_ids: Array.from(cur.selectedFrameIds) }) });
      if (res.ok) {
        if (cur.selectedFrameId && cur.selectedFrameIds.has(cur.selectedFrameId)) cur.setSelectedFrameId(null);
        cur.setSelectedFrameIds(new Set());
        await cur.fetchData();
        cur.addTelemetryEvent('FRAME', `Batch deleted ${count} captured frame(s) ✔`);
      } else await cur.showAlert({ title: 'Error', message: 'Failed to delete selected frames' });
    } catch (err: any) { await cur.showAlert({ title: 'Error', message: `Batch delete error: ${err.message}` }); }
    finally { setIsBatchDeletingFrames(false); }
  };

  const handleToggleSelectLine = (ln: number, e: React.MouseEvent | React.ChangeEvent) => {
    e.stopPropagation();
    pRef.current.setSelectedLineNumbers((prev) => { const next = new Set(prev); if (next.has(ln)) next.delete(ln); else next.add(ln); return next; });
  };

  const handleToggleSelectAllLines = () => {
    const cur = pRef.current;
    const allLns = (cur.documentData?.lines || []).map((l) => l.line_number);
    cur.setSelectedLineNumbers((prev) => (prev.size === allLns.length ? new Set() : new Set(allLns)));
  };

  const handleDeleteSelectedLines = async () => {
    const cur = pRef.current;
    if (cur.selectedLineNumbers.size === 0) return;
    const count = cur.selectedLineNumbers.size;
    if (!(await cur.confirm({ title: 'Batch Delete Verified Lines', message: `Are you sure you want to delete ${count} selected line(s) from the document?` }))) return;
    setIsBatchDeletingLines(true);
    try {
      const res = await api('/api/lines/batch-delete', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ line_numbers: Array.from(cur.selectedLineNumbers) }) });
      if (res.ok) {
        if (selectedLine && cur.selectedLineNumbers.has(selectedLine.line_number)) setSelectedLine(null);
        cur.setSelectedLineNumbers(new Set());
        await cur.fetchData();
        cur.addTelemetryEvent('SYSTEM', `Batch deleted ${count} line(s) ✔`);
      } else await cur.showAlert({ title: 'Error', message: 'Failed to delete selected lines' });
    } catch (err: any) { await cur.showAlert({ title: 'Error', message: `Batch delete error: ${err.message}` }); }
    finally { setIsBatchDeletingLines(false); }
  };

  const handleStartSequentialRescanAllFrames = async () => {
    const cur = pRef.current;
    if (cur.sequentialRescanStatus.is_running) return;
    try {
      const res = await fetch(`${getActiveApiBase()}/api/ocr/rescan-all-frames`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ frame_ids: cur.selectedFrameIds.size > 0 ? Array.from(cur.selectedFrameIds) : undefined, clear_existing: false }),
      });
      if (res.ok) cur.setSequentialRescanStatus((prev) => ({ ...prev, is_running: true }));
    } catch (e) { console.error('Failed to start sequential frame rescan', e); }
  };

  const handleCancelSequentialRescan = async () => {
    try { await fetch(`${getActiveApiBase()}/api/ocr/cancel-rescan-all-frames`, { method: 'POST' }); } catch {}
  };

  return {
    lazyFromLine, setLazyFromLine, lazyToLine, setLazyToLine,
    lazyFromInput, setLazyFromInput, lazyToInput, setLazyToInput,
    lazyWindowSize, setLazyWindowSize, followCurrentProcess, setFollowCurrentProcess,
    isLoadingLazyLines, setIsLoadingLazyLines, fetchLazyLines,
    isBatchDeletingFrames, reprocessingFrameId, deletingFrameId,
    selectedLine, setSelectedLine, isBatchDeletingLines,
    editingLine, setEditingLine, editText, setEditText,
    searchQuery, setSearchQuery, filterMode, setFilterMode,
    isScanningOcr, scanStatusMsg,
    handleScanFrameOcr, handleSaveLineEdit, handleDeleteFrame, handleReprocessFrame,
    handleReprocessAllFailed, handleUpdateFramePosition,
    handleToggleSelectFrame, handleToggleSelectAllFrames, handleDeleteSelectedFrames,
    handleToggleSelectLine, handleToggleSelectAllLines, handleDeleteSelectedLines,
    handleStartSequentialRescanAllFrames, handleCancelSequentialRescan,
  };
}

export type FrameAndLineActionsController = ReturnType<typeof useFrameAndLineActions>;
