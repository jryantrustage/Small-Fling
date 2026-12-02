import React, { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { AlertTriangle, Check, ChevronDown, ChevronRight, Database, Download, FileInput, FilePlus2, GitBranch, Pencil, RefreshCw, Trash2, X } from 'lucide-react';
import { request } from '../api';
import type { RunSummary } from './types';

export interface WorkflowToolbarProps {
  disabled: boolean;
  onWorkflowChanged?: (activeId: string) => void;
  summary?: RunSummary | null;
  runError?: string | null;
  filtersOpen?: boolean;
}

export const WorkflowToolbar: React.FC<WorkflowToolbarProps> = ({
  disabled,
  onWorkflowChanged,
  summary,
  runError,
  filtersOpen = true,
}) => {
  const [catalog, setCatalog] = useState<{ activeId: string; workflows: Array<{ id: string; name: string; schema_name?: string; database_file?: string }> }>({ activeId: '', workflows: [] });
  const [loading, setLoading] = useState(true);
  const [error, onError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingName, setEditingName] = useState('');
  const [cardMinimized, setCardMinimized] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [deletePopoverPos, setDeletePopoverPos] = useState<{ top: number; left: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const deleteBtnRefs = useRef<Record<string, HTMLButtonElement | null>>({});
  const hoverCloseTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const clearHoverCloseTimer = () => {
    if (hoverCloseTimer.current) {
      clearTimeout(hoverCloseTimer.current);
      hoverCloseTimer.current = null;
    }
  };

  const openDeletePopover = (workflowId: string) => {
    clearHoverCloseTimer();
    const btn = deleteBtnRefs.current[workflowId];
    if (btn) {
      const rect = btn.getBoundingClientRect();
      const cardWidth = 256;
      const left = Math.max(10, Math.min(window.innerWidth - cardWidth - 12, rect.left));
      const top = Math.min(window.innerHeight - 170, rect.bottom + 6);
      setDeletePopoverPos({ top, left });
    }
    setConfirmDeleteId(workflowId);
  };

  const scheduleCloseDeletePopover = (workflowId: string) => {
    clearHoverCloseTimer();
    hoverCloseTimer.current = setTimeout(() => {
      setConfirmDeleteId(prev => (prev === workflowId ? null : prev));
    }, 240);
  };

  useEffect(() => {
    const onEnsureGuideLayout = () => setCardMinimized(false);
    window.addEventListener('matrix:ensure-guide-layout', onEnsureGuideLayout);
    return () => {
      clearHoverCloseTimer();
      window.removeEventListener('matrix:ensure-guide-layout', onEnsureGuideLayout);
    };
  }, []);
  useEffect(() => {
    let cancelled = false;
    let retry: ReturnType<typeof setTimeout>;
    const load = async (silent = false) => {
      if (!silent) setLoading(true);
      try {
        const body = await request<typeof catalog>('/api/workflows');
        if (!cancelled) {
          setCatalog(prev => {
            if (prev.activeId && prev.activeId !== body.activeId) {
              onWorkflowChanged?.(body.activeId);
              window.dispatchEvent(new CustomEvent('matrix:workflow-switched', { detail: { activeId: body.activeId } }));
            }
            return body;
          });
          setEditingId(prev => (prev && !body.workflows.some(w => w.id === prev) ? null : prev));
          setConfirmDeleteId(prev => (prev && !body.workflows.some(w => w.id === prev) ? null : prev));
          if (!silent) onError(null);
        }
      } catch (error) {
        if (!cancelled && !silent) {
          onError(error instanceof Error ? error.message : String(error));
          retry = setTimeout(() => void load(), 5000);
        }
      } finally { if (!cancelled && !silent) setLoading(false); }
    };
    void load();
    const interval = setInterval(() => { if (!busy) void load(true); }, 5000);
    const onFocus = () => { if (!busy) void load(true); };
    window.addEventListener('focus', onFocus);
    return () => {
      cancelled = true;
      clearTimeout(retry);
      clearInterval(interval);
      window.removeEventListener('focus', onFocus);
    };
  }, [reload]);

  const operation = async (url: string, body?: unknown, download = false, method = 'POST') => {
    setBusy(true);
    try {
      const result = await request<{ name?: string; id?: string; activeId?: string }>(
        url,
        download ? undefined : { method, headers: { 'Content-Type': 'application/json' }, body: body === undefined && method === 'DELETE' ? undefined : JSON.stringify(body ?? {}) }
      );
      if (download && result.name) {
        const href = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], { type: 'application/json' }));
        const anchor = document.createElement('a');
        anchor.href = href; anchor.download = `${result.name.replace(/[^a-zA-Z0-9_-]+/g, '-') || 'workflow'}.json`;
        anchor.click(); URL.revokeObjectURL(href);
      } else {
        const updated = await request<typeof catalog>('/api/workflows');
        setCatalog(updated);
        onError(null);
        setEditingId(null);
        setConfirmDeleteId(null);
        onWorkflowChanged?.(updated.activeId);
        window.dispatchEvent(new CustomEvent('matrix:workflow-switched', { detail: { activeId: updated.activeId } }));
      }
    } catch (error) {
      onError(error instanceof Error ? error.message : String(error));
      try {
        const updated = await request<typeof catalog>('/api/workflows');
        setCatalog(updated);
        setEditingId(prev => (prev && !updated.workflows.some(w => w.id === prev) ? null : prev));
        setConfirmDeleteId(prev => (prev && !updated.workflows.some(w => w.id === prev) ? null : prev));
        if (updated.activeId !== catalog.activeId) {
          onWorkflowChanged?.(updated.activeId);
          window.dispatchEvent(new CustomEvent('matrix:workflow-switched', { detail: { activeId: updated.activeId } }));
        }
      } catch {
        // Ignore secondary refresh error
      }
    }
    finally { setBusy(false); }
  };

  const createNewWorkflow = async () => {
    let idx = catalog.workflows.length + 1;
    const existingNames = new Set(catalog.workflows.map(w => w.name.toLowerCase()));
    while (existingNames.has(`new workflow ${idx}`)) idx += 1;
    const defaultName = `New workflow ${idx}`;
    setBusy(true);
    try {
      await request('/api/workflows', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: defaultName }),
      });
      const updated = await request<typeof catalog>('/api/workflows');
      setCatalog(updated);
      onError(null);
      setCardMinimized(false);
      setConfirmDeleteId(null);
      setEditingId(updated.activeId);
      setEditingName(defaultName);
      onWorkflowChanged?.(updated.activeId);
      window.dispatchEvent(new CustomEvent('matrix:workflow-switched', { detail: { activeId: updated.activeId } }));
    } catch (error) {
      onError(error instanceof Error ? error.message : String(error));
    } finally {
      setBusy(false);
    }
  };

  const saveRename = async (id: string) => {
    const trimmed = editingName.trim();
    if (!trimmed) return;
    await operation(`/api/workflows/${encodeURIComponent(id)}`, { name: trimmed }, false, 'PUT');
  };

  const deleteWorkflow = async (id: string) => {
    if (id === 'main') return;
    setConfirmDeleteId(null);
    await operation(`/api/workflows/${encodeURIComponent(id)}`, undefined, false, 'DELETE');
  };

  const locked = disabled || busy || loading;
  return (
    <div className="workflow-selector-row" aria-busy={loading || busy}>
      <div className="workflow-selector-actions">
        <span className="workflow-list-heading">Saved workflows <span className="sidebar-count">{catalog.workflows.length}</span></span>
        <button type="button" className="workflow-icon-button" title="Refresh workflows" aria-label="Refresh workflows" disabled={locked} onClick={() => setReload(value => value + 1)} data-tour-id='WorkflowToolbar:WorkflowToolbar:button:refresh-workflows'><RefreshCw size={16} /></button>
        <button type="button" className="workflow-icon-button" title="New workflow" aria-label="New workflow" disabled={locked} onClick={() => void createNewWorkflow()} data-tour-id='WorkflowToolbar:WorkflowToolbar:button:new-workflow'><FilePlus2 size={16} /></button>
        <button type="button" className="workflow-icon-button" title="Import workflow" aria-label="Import workflow" disabled={locked} onClick={() => fileInput.current?.click()} data-tour-id='WorkflowToolbar:WorkflowToolbar:button:import-workflow'><FileInput size={16} /></button>
        <button type="button" className="workflow-icon-button" title="Export workflow" aria-label="Export workflow" disabled={locked || !catalog.activeId} onClick={() => void operation('/api/workflows/export', undefined, true)} data-tour-id='WorkflowToolbar:WorkflowToolbar:button:export-workflow'><Download size={16} /></button>
      </div>
      <div id="active-workflow" className="workflow-list" role="group" aria-label="Saved workflows">
        {!catalog.workflows.length && <div className="workflow-list-empty" role="status">{loading ? 'Connecting to server...' : 'Workflows unavailable'}</div>}
        {catalog.workflows.map(workflow => {
          const isActive = workflow.id === catalog.activeId;
          const isEditing = editingId === workflow.id;
          const isExpanded = isActive && !cardMinimized;
          return (
            <div
              key={workflow.id}
              className={`workflow-card ${isActive ? 'is-active' : ''} ${isExpanded ? 'workflow-card-expanded' : 'workflow-card-minimized'}`}
            >
              {isEditing ? (
                <form className="workflow-rename-inline" onSubmit={e => { e.preventDefault(); void saveRename(workflow.id); }} data-tour-id='WorkflowToolbar:WorkflowToolbar:form:e-epreventdefault-void-s'>
                  <GitBranch size={14} />
                  <input aria-label="Edit workflow name" value={editingName} maxLength={120} autoFocus disabled={locked} onChange={e => setEditingName(e.target.value)} onKeyDown={e => { if (e.key === 'Escape') setEditingId(null); }} data-tour-id='WorkflowToolbar:WorkflowToolbar:input:edit-workflow-name' />
                  <button type="submit" className="workflow-icon-button workflow-inline-btn" title="Save workflow name" aria-label="Save workflow name" disabled={locked || !editingName.trim()} data-tour-id='WorkflowToolbar:WorkflowToolbar:button:save-workflow-name'><Check size={13} /></button>
                  <button type="button" className="workflow-icon-button workflow-inline-btn" title="Cancel rename" aria-label="Cancel rename" disabled={locked} onClick={() => setEditingId(null)} data-tour-id='WorkflowToolbar:WorkflowToolbar:button:cancel-rename'><X size={13} /></button>
                </form>
              ) : (
                <div className="workflow-card-header-row">
                  <button
                    type="button"
                    className={`workflow-list-item ${isActive ? 'is-active' : ''}`}
                    disabled={locked}
                    aria-current={isActive ? 'true' : undefined}
                    aria-expanded={isActive ? isExpanded : undefined}
                    title={isActive ? (cardMinimized ? 'Click to expand workflow card' : 'Click to minimize workflow card') : `Switch to ${workflow.name}`}
                    onClick={() => {
                      if (!isActive) {
                        setCardMinimized(false);
                        void operation(`/api/workflows/${encodeURIComponent(workflow.id)}/select`);
                      } else {
                        setCardMinimized(prev => !prev);
                      }
                    }}
                    data-tour-id='WorkflowToolbar:WorkflowToolbar:button:click-name-to-rename-wor'>
                    {isActive ? (
                      cardMinimized ? <ChevronRight size={14} /> : <ChevronDown size={14} />
                    ) : (
                      <GitBranch size={15} />
                    )}
                    <span>{workflow.name}</span>
                  </button>
                  {isActive && (
                    <div className="workflow-card-title-actions">
                      <button
                        type="button"
                        className="workflow-icon-button workflow-inline-btn"
                        title="Rename workflow"
                        aria-label={`Rename ${workflow.name}`}
                        disabled={locked}
                        onClick={e => {
                          e.stopPropagation();
                          setConfirmDeleteId(null);
                          setEditingId(workflow.id);
                          setEditingName(workflow.name);
                        }}
                        data-tour-id='WorkflowToolbar:WorkflowToolbar:button:rename'
                      >
                        <Pencil size={12} />
                      </button>
                    </div>
                  )}
                </div>
              )}
              {isActive && (
                <div className="workflow-card-body" hidden={cardMinimized}>
                  <div className="workflow-card-controls-bar">
                    {workflow.id !== 'main' && (
                      <div
                        className="workflow-delete-popover-anchor"
                        onMouseEnter={() => { if (!locked) openDeletePopover(workflow.id); }}
                        onMouseLeave={() => scheduleCloseDeletePopover(workflow.id)}
                      >
                        <button
                          ref={el => { deleteBtnRefs.current[workflow.id] = el; }}
                          type="button"
                          className={`workflow-icon-button workflow-delete-action-btn workflow-delete-btn ${confirmDeleteId === workflow.id ? 'is-confirming' : ''}`}
                          title="Delete workflow"
                          aria-label={`Delete ${workflow.name}`}
                          aria-expanded={confirmDeleteId === workflow.id}
                          aria-haspopup="dialog"
                          disabled={locked}
                          onClick={() => {
                            if (confirmDeleteId === workflow.id) setConfirmDeleteId(null);
                            else openDeletePopover(workflow.id);
                          }}
                          data-tour-id='WorkflowToolbar:WorkflowToolbar:button:delete'
                        >
                          <Trash2 size={14} />
                        </button>
                        {confirmDeleteId === workflow.id && deletePopoverPos && createPortal(
                          <div
                            className="workflow-delete-minicard workflow-delete-minicard-portal"
                            style={{ position: 'fixed', top: deletePopoverPos.top, left: deletePopoverPos.left, right: 'auto' }}
                            role="alertdialog"
                            aria-label={`Confirm deletion of ${workflow.name}`}
                            onMouseEnter={() => clearHoverCloseTimer()}
                            onMouseLeave={() => scheduleCloseDeletePopover(workflow.id)}
                            onKeyDown={e => { if (e.key === 'Escape') setConfirmDeleteId(null); }}
                            data-tour-id='WorkflowToolbar:WorkflowToolbar:div:confirm-delete-minicard'
                          >
                            <div className="workflow-delete-minicard-header">
                              <span className="workflow-delete-minicard-badge">
                                <AlertTriangle size={13} />
                              </span>
                              <div className="workflow-delete-minicard-titles">
                                <span className="workflow-delete-minicard-title">Delete workflow &amp; database?</span>
                                <span className="workflow-delete-minicard-subtitle">{workflow.name}{workflow.database_file ? ` (${workflow.database_file})` : ''}</span>
                              </div>
                            </div>
                            <div className="workflow-delete-minicard-warning">
                              <Database size={12} className="workflow-delete-minicard-db-icon" />
                              <span>
                                The workflow and its attached SQLite database will be permanently destroyed. <strong>There is no undo capability.</strong>
                              </span>
                            </div>
                            <div className="workflow-delete-minicard-actions">
                              <button
                                type="button"
                                className="workflow-minicard-btn workflow-minicard-btn-cancel"
                                disabled={locked}
                                onClick={() => setConfirmDeleteId(null)}
                                data-tour-id='WorkflowToolbar:WorkflowToolbar:button:cancel-delete-workflow'
                              >
                                Keep
                              </button>
                              <button
                                type="button"
                                className="workflow-minicard-btn workflow-minicard-btn-danger"
                                disabled={locked}
                                onClick={() => void deleteWorkflow(workflow.id)}
                                data-tour-id='WorkflowToolbar:WorkflowToolbar:button:confirm-delete-workflow'
                              >
                                <Trash2 size={11} />
                                <span>Delete Forever</span>
                              </button>
                            </div>
                          </div>,
                          document.body
                        )}
                      </div>
                    )}
                    <div id="workflow-run-controls" className="workflow-card-expanded-controls" />
                  </div>
                  <div className="workflow-card-dag-stats" data-tour-id="WorkflowToolbar:WorkflowToolbar:div:dag-stats">
                    {workflow.schema_name && (
                      <div className="workflow-card-db-moniker" title={workflow.database_file ? `Attached SQLite database: ${workflow.database_file}` : `SQLite schema: ${workflow.schema_name}`}>
                        <Database size={11} />
                        <span>{workflow.schema_name}</span>
                        {workflow.database_file && <code>{workflow.database_file}</code>}
                      </div>
                    )}
                    <div className="workflow-card-run-meta">
                      {summary?.run ? (
                        <>
                          <span className="workflow-card-run-badge">Run #{summary.run.id}</span>
                          <span className="workflow-card-run-time" title={summary.run.sourceFile}>
                            {new Date(summary.run.startedAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                          </span>
                        </>
                      ) : (
                        <span className="workflow-card-run-muted">No run recorded yet</span>
                      )}
                      {runError && <span className="workflow-card-run-error" title={runError}>!</span>}
                    </div>
                    <div className="workflow-card-stat-chips">
                      <div className="workflow-stat-chip" title="Persisted Worksheets / Tables">
                        <strong>{summary?.worksheets.length ?? 0}</strong>
                        <span>Sheets</span>
                      </div>
                      <div className="workflow-stat-chip" title="Derived Search Phrases">
                        <strong>{summary?.phraseCount ?? 0}</strong>
                        <span>Phrases</span>
                      </div>
                      <div className="workflow-stat-chip" title="Matched Work Items">
                        <strong>{summary?.matches.length ?? 0}</strong>
                        <span>Matches</span>
                      </div>
                      <div className="workflow-stat-chip" title="Cached Work Items in SQLite">
                        <strong>{summary?.contentSync.workItemCount ?? 0}</strong>
                        <span>Cached</span>
                      </div>
                    </div>
                  </div>
                  <div
                    id="advanced-table-controls"
                    className="workflow-card-table-controls"
                    hidden={!filtersOpen}
                  />
                </div>
              )}
            </div>
          );
        })}
      </div>
      {error && <div className="workflow-connection-note" role="status">{error}</div>}
      <input
        ref={fileInput}
        type="file"
        accept=".json,application/json"
        hidden
        onChange={event => {
          const file = event.target.files?.[0]; event.target.value = '';
          if (!file) return;
          if (file.size > 2 * 1024 * 1024) { onError('Workflow files must be smaller than 2 MB.'); return; }
          void file.text().then(text => operation('/api/workflows/import', JSON.parse(text))).catch(error => onError(error.message));
        }}
        data-tour-id='WorkflowToolbar:WorkflowToolbar:input:file' />
    </div>
  );
};
