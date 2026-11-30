import React, { useEffect, useState } from 'react';
import { AlertCircle, CheckCircle, Clock, Loader, X } from 'lucide-react';
import { request } from '../api';

interface RenameProgress {
  completed: number;
  total: number;
  currentItem?: {
    type: 'table' | 'database' | 'link' | 'node' | 'config';
    oldName: string;
    newName: string;
    count: number;
  };
}

interface TableRenameDialogProps {
  nodeId: string;
  oldTableName: string;
  onClose: () => void;
  onSuccess: () => void;
}

export const TableRenameDialog: React.FC<TableRenameDialogProps> = ({ nodeId, oldTableName, onClose, onSuccess }) => {
  const [newTableName, setNewTableName] = useState(oldTableName);
  const [isRenaming, setIsRenaming] = useState(false);
  const [progress, setProgress] = useState<RenameProgress | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleRename = async () => {
    if (!newTableName.trim() || newTableName === oldTableName) {
      setError('Please enter a new table name');
      return;
    }

    setIsRenaming(true);
    setError(null);
    setProgress(null);

    try {
      const response = await fetch('/api/workflow/rename-table-node', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          nodeId,
          oldTableName,
          newTableName: newTableName.trim(),
        }),
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.error || 'Rename failed');
      }

      const reader = response.body?.getReader();
      if (!reader) throw new Error('No response body');

      const decoder = new TextDecoder();
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const text = decoder.decode(value);
        const lines = text.split('\n').filter(line => line.trim());
        for (const line of lines) {
          const progressData = JSON.parse(line) as RenameProgress;
          setProgress(progressData);
        }
      }

      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setIsRenaming(false);
    }
  };

  const typeLabel = (type: string) => {
    switch (type) {
      case 'table': return 'Table rename';
      case 'node': return 'Node config update';
      case 'link': return 'Updating linked nodes';
      case 'database': return 'Database entry';
      case 'config': return 'Configuration';
      default: return type;
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose} data-tour-id='TableRenameDialog:TableRenameDialog:div:rename-table'>
      <div className="modal modal-rename-table" role="dialog" aria-modal="true" onClick={e => e.stopPropagation()} data-tour-id='TableRenameDialog:TableRenameDialog:div:rename-table-2'>
        <div className="modal-header">
          <h3>Rename Table</h3>
          <button className="workflow-icon-button" onClick={onClose} disabled={isRenaming} aria-label="Close" data-tour-id='TableRenameDialog:TableRenameDialog:button:close'>
            <X size={18} />
          </button>
        </div>

        <div className="modal-body rename-dialog-content">
          {!isRenaming && !progress && (
            <>
              <p>Rename table and update all references</p>
              <div className="rename-form">
                <label>
                  Current name
                  <input type="text" value={oldTableName} disabled data-tour-id='TableRenameDialog:TableRenameDialog:input:current-name' />
                </label>
                <label>
                  New name
                  <input type="text" value={newTableName} onChange={e => setNewTableName(e.target.value)} placeholder="Enter new table name" disabled={isRenaming} autoFocus data-tour-id='TableRenameDialog:TableRenameDialog:input:enter-new-table-name' />
                </label>
              </div>
              {error && (
                <div className="rename-error" role="alert">
                  <AlertCircle size={16} />
                  {error}
                </div>
              )}
              <div className="modal-actions">
                <button className="btn-secondary" onClick={onClose} disabled={isRenaming} data-tour-id='TableRenameDialog:TableRenameDialog:button:cancel'>
                  Cancel
                </button>
                <button className="btn-primary" onClick={() => void handleRename()} disabled={isRenaming || newTableName === oldTableName} data-tour-id='TableRenameDialog:TableRenameDialog:button:renaming'>
                  {isRenaming ? 'Renaming...' : 'Rename'}
                </button>
              </div>
            </>
          )}

          {(isRenaming || progress) && (
            <div className="rename-progress">
              {progress && (
                <>
                  <div className="progress-bar">
                    <div
                      className="progress-fill"
                      style={{ width: `${(progress.completed / progress.total) * 100}%` }}
                    />
                  </div>
                  <div className="progress-text">
                    {progress.completed} of {progress.total}
                  </div>

                  {progress.currentItem && (
                    <div className="progress-item">
                      <div className="progress-item-header">
                        <Loader size={16} className="animate-spin" />
                        <span className="progress-item-title">
                          {typeLabel(progress.currentItem.type)}
                        </span>
                      </div>
                      <div className="progress-item-details">
                        Updating: {progress.currentItem.oldName} → {progress.currentItem.newName}
                        {progress.currentItem.count > 0 && (
                          <span className="progress-item-count"> ({progress.currentItem.count} item{progress.currentItem.count !== 1 ? 's' : ''})</span>
                        )}
                      </div>
                    </div>
                  )}

                  {progress.completed === progress.total && (
                    <div className="progress-complete" role="status">
                      <CheckCircle size={20} />
                      <span>Rename completed successfully</span>
                    </div>
                  )}
                </>
              )}

              {isRenaming && !progress && (
                <div className="progress-loading">
                  <Loader size={24} className="animate-spin" />
                  <p>Starting rename operation...</p>
                </div>
              )}

              {!isRenaming && progress?.completed === progress?.total && (
                <div className="modal-actions">
                  <button className="btn-primary" onClick={onClose} data-tour-id='TableRenameDialog:TableRenameDialog:button:done'>
                    Done
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
