import React, { useEffect, useMemo, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight, Filter, Copy, Download } from 'lucide-react';
import type { QueryViewConfig } from '../../query-view-config.js';
import type { QueryTable } from '../../sqlite-query.js';

type GroupField = string;
type SortDirection = 'asc' | 'desc';

interface TabDataTableResultGridProps {
  name: string;
  table: QueryTable | undefined;
  error: string | undefined;
  config: QueryViewConfig;
  nodeId: string;
  onConfigChange?: (config: QueryViewConfig) => void;
  selectedKeys?: string[];
  onSelectedKeysChange?: (keys: string[], selectedRows: Record<string, unknown>[]) => void;
}

function rowKey(row: Record<string, unknown>, index: number): string {
  if ('story_id' in row && row.story_id != null) {
    return `story:${String(row.story_id)}:${String(row.scenario_reference ?? '')}`;
  }
  if ('id' in row && row.id != null) return `id:${String(row.id)}`;
  return `row:${index}:${JSON.stringify(row).slice(0, 80)}`;
}

const text = (value: unknown) => value == null ? 'NULL' : typeof value === 'object' ? JSON.stringify(value) : String(value);

const distinct = (rows: unknown[], key: string): string[] => {
  const values = new Set<string>();
  for (const row of rows) {
    if (row && typeof row === 'object' && key in row) {
      const value = (row as Record<string, unknown>)[key];
      if (value != null) values.add(String(value));
    }
  }
  return Array.from(values).sort();
};

export const TabDataTableResultGrid: React.FC<TabDataTableResultGridProps> = ({
  name, table, error, config, nodeId, onConfigChange, selectedKeys, onSelectedKeysChange
}) => {
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(0);
  const [groupFields, setGroupFields] = useState<GroupField[]>(config.groupBy ?? []);
  const [sortFields, setSortFields] = useState<Array<{ column: string; direction: SortDirection }>>(config.sortBy ?? []);
  const [pageSize, setPageSize] = useState(500);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => { setPage(0); }, [query, groupFields, sortFields]);

  if (error) return <div className="panel-empty" role="alert">{error}</div>;
  if (!table) return <div className="panel-empty">No data available for this results view.</div>;

  const headers = config.headers ?? table.columns.map(col => ({ column: col.name, header: col.name }));

  const filtered = useMemo(() => {
    return table.rows.filter(row => {
      const haystack = headers.map(h => text(row[h.column])).join(' ').toLowerCase();
      return !query || haystack.includes(query.toLowerCase());
    });
  }, [table.rows, headers, query]);

  const compare = (left: unknown, right: unknown): number => {
    if (left === right) return 0;
    if (left == null) return -1;
    if (right == null) return 1;
    if (typeof left === 'number' && (typeof right === 'number' || (typeof right === 'string' && right.trim() && Number.isFinite(Number(right))))) return left - Number(right);
    if (typeof right === 'number' && typeof left === 'string' && left.trim() && Number.isFinite(Number(left))) return Number(left) - right;
    return String(left).localeCompare(String(right), undefined, { numeric: true });
  };

  const sorted = useMemo(() => {
    const rows = [...filtered];
    const sort = [...(groupFields.map(col => ({ column: col, direction: 'asc' as const })) ?? []), ...sortFields];
    rows.sort((a, b) => {
      for (const item of sort) {
        const order = compare(a[item.column], b[item.column]);
        if (order) return item.direction === 'desc' ? -order : order;
      }
      return 0;
    });
    return rows;
  }, [filtered, groupFields, sortFields]);

  const pageCount = Math.max(1, Math.ceil(sorted.length / pageSize));
  const currentPage = Math.min(page, pageCount - 1);
  const pageStart = currentPage * pageSize;
  const displayed = sorted.slice(pageStart, pageStart + pageSize);
  const selectedSet = useMemo(() => new Set(selectedKeys ?? []), [selectedKeys]);
  const allSortedKeys = useMemo(() => sorted.map((r, i) => rowKey(r, i)), [sorted]);
  const allSelected = allSortedKeys.length > 0 && allSortedKeys.every(k => selectedSet.has(k));

  const emitSelection = (nextSet: Set<string>) => {
    if (!onSelectedKeysChange) return;
    const keys = [...nextSet];
    const rows = sorted.filter((r, i) => nextSet.has(rowKey(r, i)));
    onSelectedKeysChange(keys, rows);
  };

  const toggleAll = () => {
    const next = new Set(selectedSet);
    if (allSelected) allSortedKeys.forEach(k => next.delete(k));
    else allSortedKeys.forEach(k => next.add(k));
    emitSelection(next);
  };

  const toggleRow = (row: Record<string, unknown>, absIdx: number) => {
    const next = new Set(selectedSet);
    const k = rowKey(row, absIdx);
    if (next.has(k)) next.delete(k);
    else next.add(k);
    emitSelection(next);
  };

  const groupKey = (row: Record<string, unknown>) => JSON.stringify(groupFields.map(col => row[col]));

  const updateGroupFields = (index: number, value: string) => {
    const next = groupFields.slice(0, index);
    if (value) next.push(value);
    setGroupFields(next);
    onConfigChange?.({ ...config, groupBy: next.length > 0 ? next : undefined });
  };

  const updateSort = (column: string, direction: SortDirection) => {
    if (!column) return;
    const existing = sortFields.findIndex(s => s.column === column);
    if (existing >= 0) {
      if (direction === sortFields[existing].direction) {
        setSortFields(sortFields.filter((_, i) => i !== existing));
      } else {
        setSortFields(sortFields.map((s, i) => i === existing ? { ...s, direction } : s));
      }
    } else {
      setSortFields([...sortFields, { column, direction }]);
    }
  };

  return (
    <div className="tab-data-table-result-grid">
      <div className="table-controls-inline">
        <div className="controls-row">
          <input type="search" aria-label={`Filter ${name}`} placeholder="Filter rows..." value={query} onChange={event => setQuery(event.target.value)} className="search-input" data-tour-id='TabDataTableResultGrid:TabDataTableResultGrid:input:filter' />
          <span className="row-count">{sorted.length.toLocaleString()} rows{table.truncated ? ' (source truncated)' : ''}</span>
        </div>

        <div className="controls-row">
          <label htmlFor={`group-${nodeId}`} className="control-label">Group by:</label>
          {[0, 1, 2].map((index) => (
            <select key={index} id={`group-${nodeId}-${index}`} value={groupFields[index] ?? ''} onChange={event => updateGroupFields(index, event.target.value)} className="group-select" aria-label={`Group level ${index + 1}`} data-tour-id='TabDataTableResultGrid:TabDataTableResultGrid:select:group-level'>
              <option value="">None</option>
              {headers.filter((_, i) => i < 10).map(h => (
                <option key={h.column} value={h.column}>{h.header}</option>
              ))}
            </select>
          ))}

          <select value={pageSize} onChange={event => { setPageSize(Number(event.target.value)); setPage(0); }} className="page-size-select" aria-label="Rows per page" data-tour-id='TabDataTableResultGrid:TabDataTableResultGrid:select:rows-per-page'>
            <option value={100}>100 rows</option>
            <option value={500}>500 rows</option>
            <option value={1000}>1,000 rows</option>
            <option value={5000}>5,000 rows</option>
          </select>
        </div>
      </div>

      <div className="table-scroll-container" ref={scrollRef}>
        <table className="data-table">
          <thead>
            <tr>
              {onSelectedKeysChange && (
                <th style={{ width: 32 }}>
                  <input
                    type="checkbox"
                    aria-label="Select all rows"
                    checked={allSelected}
                    onChange={toggleAll}
                  />
                </th>
              )}
              {headers.map(header => (
                <th key={header.column} className="sortable-header">
                  <div className="header-content">
                    <span>{header.header}</span>
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {displayed.map((row, index) => {
              const absIdx = pageStart + index;
              const isChecked = selectedSet.has(rowKey(row, absIdx));
              const colSpan = Math.max(1, headers.length + (onSelectedKeysChange ? 1 : 0));
              return (
                <React.Fragment key={rowKey(row, absIdx)}>
                  {Boolean(groupFields.length) && (index === 0 || groupKey(row) !== groupKey(displayed[index - 1])) && (
                    <tr className="group-row">
                      <th colSpan={colSpan}>
                        {groupFields.map(col => `${col}: ${text(row[col])}`).join(' / ')}
                      </th>
                    </tr>
                  )}
                  <tr className={isChecked ? 'is-selected-row' : ''}>
                    {onSelectedKeysChange && (
                      <td>
                        <input
                          type="checkbox"
                          aria-label={`Select row ${absIdx + 1}`}
                          checked={isChecked}
                          onChange={() => toggleRow(row, absIdx)}
                        />
                      </td>
                    )}
                    {headers.map(header => (
                      <td key={header.column}>{text(row[header.column])}</td>
                    ))}
                  </tr>
                </React.Fragment>
              );
            })}
          </tbody>
        </table>
        {!sorted.length && <div className="panel-empty">No rows match this view.</div>}
      </div>

      <div className="table-pagination">
        <button type="button" className="workflow-icon-button" title="Previous page" aria-label="Previous page" disabled={!currentPage} onClick={() => setPage(currentPage - 1)} data-tour-id='TabDataTableResultGrid:TabDataTableResultGrid:button:previous-page'>
          <ChevronLeft size={14} />
        </button>
        <span className="pagination-text">{currentPage + 1} / {pageCount}</span>
        <button type="button" className="workflow-icon-button" title="Next page" aria-label="Next page" disabled={currentPage + 1 >= pageCount} onClick={() => setPage(currentPage + 1)} data-tour-id='TabDataTableResultGrid:TabDataTableResultGrid:button:next-page'>
          <ChevronRight size={14} />
        </button>
      </div>
    </div>
  );
};
