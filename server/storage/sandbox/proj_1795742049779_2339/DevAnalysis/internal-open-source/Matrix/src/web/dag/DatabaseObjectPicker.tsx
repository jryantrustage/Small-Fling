import React, { useEffect, useId, useRef, useState } from 'react';
import { ChevronDown, RefreshCw } from 'lucide-react';
import type { DatabaseObject } from '../../sqlite-query';
import { request } from '../api';
import { databaseObjectKey } from '../../sqlite-identifiers';

export function useDatabaseObjects() {
  const [objects, setObjects] = useState<DatabaseObject[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const onSwitched = () => setRevision(value => value + 1);
    window.addEventListener('matrix:workflow-switched', onSwitched);
    return () => window.removeEventListener('matrix:workflow-switched', onSwitched);
  }, []);
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    void request<DatabaseObject[]>('/api/database/objects')
      .then(objects => { if (!cancelled) setObjects(objects); })
      .catch(error => { if (!cancelled) setError(error instanceof Error ? error.message : String(error)); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [revision]);
  return { objects, loading, error, reload: () => setRevision(value => value + 1) };
}

interface DatabaseObjectPickerProps {
  label: string;
  objects: DatabaseObject[];
  loading: boolean;
  error: string | null;
  reload: () => void;
  value: string;
  onChange: (name: string) => void;
}

export const DatabaseObjectPicker: React.FC<DatabaseObjectPickerProps> = ({ label, objects, loading, error, reload, value, onChange }) => {
  const id = useId();
  const trigger = useRef<HTMLButtonElement>(null);
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState('');
  const selected = objects.find(object => databaseObjectKey(object) === value) ?? objects.find(object => object.name === value && object.default);
  const filtered = objects.filter(object => `${databaseObjectKey(object)} ${object.workflowName ?? ''} ${object.type}`.toLowerCase().includes(search.trim().toLowerCase()));
  const close = () => { setOpen(false); trigger.current?.focus(); };
  return (
    <div className="database-object-picker">
      <span id={`${id}-label`}>{label}</span>
      <div className="database-object-controls">
        <button ref={trigger} type="button" className="database-object-trigger" aria-labelledby={`${id}-label ${id}-selection`} aria-expanded={open} aria-controls={`${id}-options`} onClick={() => setOpen(value => !value)} data-tour-id='DatabaseObjectPicker:DatabaseObjectPicker:button:loading-tables-and-views'>
          <span id={`${id}-selection`}>{loading ? 'Loading tables and views...' : selected ? `${databaseObjectKey(selected)}${selected.workflowName ? ` - ${selected.workflowName}` : ''} (${selected.type})` : 'Select a table or view'}</span><ChevronDown size={16} />
        </button>
        <button type="button" className="workflow-icon-button" title="Refresh database objects" aria-label="Refresh database objects" disabled={loading} onClick={reload} data-tour-id='DatabaseObjectPicker:DatabaseObjectPicker:button:refresh-database-objects'><RefreshCw size={16} /></button>
      </div>
      {error && <div role="alert" className="dag-node-error">{error}</div>}
      {open && <div id={`${id}-options`} className="database-object-options" onKeyDown={event => {
        if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); close(); }
      }}>
        <label>Search tables and views<input type="search" autoFocus value={search} onChange={event => setSearch(event.target.value)} data-tour-id='DatabaseObjectPicker:DatabaseObjectPicker:input:search-tables-and-views' /></label>
        <div className="database-object-list" role="group" aria-label="Database tables and views" aria-busy={loading}>
          {loading ? <div role="status">Loading tables and views...</div> : error ? <div role="status">Refresh to retry loading database objects.</div> : <>
            {['table', 'view'].map(type => {
              const group = filtered.filter(object => object.type === type);
              return group.length > 0 && <div key={type}>
                <h4>{type === 'table' ? 'Tables' : 'Views'} ({group.length})</h4>
                {group.map(object => <button key={databaseObjectKey(object)} type="button" className="database-object-option" aria-pressed={object === selected} onClick={() => { onChange(databaseObjectKey(object)); close(); }} data-tour-id='DatabaseObjectPicker:DatabaseObjectPicker:button:derived'>
                  <span>{databaseObjectKey(object)}</span><small>{object.workflowName ? `${object.workflowName}${object.derived ? ' · derived' : ''}` : object.derived ? 'derived' : object.type}</small>
                </button>)}
              </div>;
            })}
            {!filtered.length && <div role="status">{objects.length ? 'No tables or views match your search.' : 'No queryable tables or views are available.'}</div>}
          </>}
        </div>
      </div>}
    </div>
  );
};
