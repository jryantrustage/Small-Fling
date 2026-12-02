import React, { useEffect, useState } from 'react';
import { ChevronLeft, Clock, X } from 'lucide-react';
import { request } from '../api';

interface HistoryEntry {
  id: number;
  label: string;
  createdAt: string;
  isCurrent: boolean;
}

interface HistoryBrowserProps {
  onClose: () => void;
  onRestore: (entryId: number) => void;
  disabled: boolean;
}

export const HistoryBrowser: React.FC<HistoryBrowserProps> = ({ onClose, onRestore, disabled }) => {
  const [entries, setEntries] = useState<HistoryEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const result = await request<{ currentId: number; entries: HistoryEntry[] }>('/api/workflow/history/full');
        if (!cancelled) {
          setEntries(result.entries);
          setSelectedId(result.currentId);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : String(err));
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void load();
    return () => { cancelled = true; };
  }, []);

  const handleRestore = async (entryId: number) => {
    try {
      await request(`/api/workflow/history/restore/${entryId}`, { method: 'POST' });
      onRestore(entryId);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  const formatTime = (iso: string) => {
    const date = new Date(iso);
    return date.toLocaleTimeString();
  };

  const formatDate = (iso: string) => {
    const date = new Date(iso);
    return date.toLocaleDateString();
  };

  return (
    <div className="history-browser-overlay" onClick={onClose} data-tour-id='HistoryBrowser:HistoryBrowser:div:edit-history'>
      <div className="history-browser-panel" onClick={e => e.stopPropagation()} data-tour-id='HistoryBrowser:HistoryBrowser:div:edit-history-2'>
        <div className="history-browser-header">
          <div className="history-browser-title">
            <Clock size={18} />
            <h3>Edit History</h3>
          </div>
          <button className="history-browser-close" onClick={onClose} aria-label="Close history browser" data-tour-id='HistoryBrowser:HistoryBrowser:button:close-history-browser'>
            <X size={18} />
          </button>
        </div>

        <div className="history-browser-content">
          {loading && <div className="history-browser-status">Loading history...</div>}
          {error && <div className="history-browser-error">{error}</div>}
          {!loading && !error && entries.length === 0 && (
            <div className="history-browser-status">No changes yet</div>
          )}
          {!loading && !error && entries.length > 0 && (
            <div className="history-browser-list">
              {entries.map((entry, index) => (
                <div key={entry.id} className={`history-browser-entry ${entry.isCurrent ? 'is-current' : ''} ${selectedId === entry.id ? 'is-selected' : ''}`} onClick={() => setSelectedId(entry.id)} data-tour-id='HistoryBrowser:HistoryBrowser:div:current'>
                  <div className="history-entry-marker">
                    {entry.isCurrent && <div className="history-entry-indicator" title="Current state" />}
                  </div>
                  <div className="history-entry-content">
                    <div className="history-entry-label">{entry.label}</div>
                    <div className="history-entry-meta">
                      <time>{formatTime(entry.createdAt)}</time>
                      <span className="history-entry-date">{formatDate(entry.createdAt)}</span>
                    </div>
                  </div>
                  <button
                    className="history-entry-restore"
                    disabled={disabled || entry.isCurrent}
                    onClick={e => {
                      e.stopPropagation();
                      if (!disabled && !entry.isCurrent) {
                        void handleRestore(entry.id);
                      }
                    }}
                    title={entry.isCurrent ? 'This is the current state' : 'Restore to this change'}
                    aria-label={`Restore to ${entry.label}`}
                    data-tour-id='HistoryBrowser:HistoryBrowser:button:restore-to'>
                    {entry.isCurrent ? 'Current' : 'Restore'}
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
