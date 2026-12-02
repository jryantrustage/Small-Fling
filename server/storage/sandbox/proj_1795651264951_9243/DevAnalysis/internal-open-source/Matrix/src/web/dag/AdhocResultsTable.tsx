import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ChevronLeft, ChevronRight, ArrowUpDown, ArrowUp, ArrowDown } from 'lucide-react';
import type { QueryViewConfig } from '../../query-view-config';
import type { QueryTable } from '../../sqlite-query';

export interface ResultsView {
  nodeId: string;
  name: string;
  config: QueryViewConfig;
  table?: QueryTable;
  availableTables?: Array<{ name: string; rowCount: number }>;
  error?: string;
}

type SortDirection = 'asc' | 'desc';

const PAGE_SIZES = [100, 500, 1000, 5000];

const text = (value: unknown) =>
  value == null ? 'NULL' : typeof value === 'object' ? JSON.stringify(value) : String(value);

export function dynamicRowKey(row: Record<string, unknown>, index: number): string {
  if ('story_id' in row && row.story_id != null) {
    return `story:${String(row.story_id)}:${String(row.scenario_reference ?? '')}`;
  }
  if ('work_item_id' in row && 'matched_phrase' in row) {
    return [
      row.worksheet_name ?? '',
      row.source_row ?? 0,
      row.matched_phrase ?? '',
      row.work_item_id ?? index,
    ].join('|');
  }
  if ('id' in row && row.id != null) {
    return `id:${String(row.id)}:${index}`;
  }
  if ('url' in row && row.url != null) {
    return `url:${String(row.url)}`;
  }
  return `row:${index}:${JSON.stringify(row).slice(0, 80)}`;
}

const compare = (left: unknown, right: unknown): number => {
  if (left === right) return 0;
  if (left == null) return -1;
  if (right == null) return 1;
  if (
    typeof left === 'number' &&
    (typeof right === 'number' ||
      (typeof right === 'string' && right.trim() && Number.isFinite(Number(right))))
  ) {
    return left - Number(right);
  }
  if (
    typeof right === 'number' &&
    typeof left === 'string' &&
    left.trim() &&
    Number.isFinite(Number(left))
  ) {
    return Number(left) - right;
  }
  return String(left).localeCompare(String(right), undefined, { numeric: true });
};

interface AdhocResultsTableProps {
  view: ResultsView;
  selectedKeys?: string[];
  onSelectedKeysChange?: (keys: string[], selectedRows: Record<string, unknown>[]) => void;
  controlsTargetId?: string;
  onConfigChange?: (nodeId: string, nextConfig: QueryViewConfig) => void;
}

export const AdhocResultsTable: React.FC<AdhocResultsTableProps> = ({
  view,
  selectedKeys,
  onSelectedKeysChange,
  controlsTargetId,
  onConfigChange,
}) => {
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState<number>(PAGE_SIZES[0]);
  const [groupFields, setGroupFields] = useState<string[]>(view.config.groupBy ?? []);
  const [sortFields, setSortFields] = useState<Array<{ column: string; direction: SortDirection }>>(
    view.config.sortBy ?? []
  );
  const [multiColumnFilters, setMultiColumnFilters] = useState<Record<string, string[]>>({});
  const [selectionFilter, setSelectionFilter] = useState<'all' | 'checked' | 'unchecked'>('all');
  const [controlsTarget, setControlsTarget] = useState<HTMLElement | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!controlsTargetId) {
      setControlsTarget(null);
      return;
    }
    const syncTarget = () => {
      const el = document.getElementById(controlsTargetId);
      setControlsTarget((prev) => (prev === el ? prev : el));
    };
    syncTarget();
    const timer = setInterval(syncTarget, 350);
    window.addEventListener('matrix:workflow-switched', syncTarget);
    return () => {
      clearInterval(timer);
      window.removeEventListener('matrix:workflow-switched', syncTarget);
    };
  }, [controlsTargetId, view.nodeId]);

  useEffect(() => {
    setGroupFields(view.config.groupBy ?? []);
    setSortFields(view.config.sortBy ?? []);
    setPage(0);
    setMultiColumnFilters({});
    setSelectionFilter('all');
  }, [view.nodeId, JSON.stringify(view.config.groupBy), JSON.stringify(view.config.sortBy)]);

  useEffect(() => {
    setPage(0);
  }, [query, groupFields, sortFields, pageSize, multiColumnFilters, selectionFilter]);

  const table = view.table;
  const headers = useMemo(
    () =>
      table
        ? view.config.headers ??
          table.columns.map((column) => ({ column: column.name, header: column.name }))
        : [],
    [table, view.config.headers]
  );

  const filterableColumns = useMemo(() => {
    if (!table || !table.rows.length) return [];
    const candidates: Array<{
      column: string;
      header: string;
      values: Array<{ value: string; count: number }>;
    }> = [];
    for (const h of headers) {
      const colMeta = table.columns.find((c) => c.name === h.column);
      const isTextLike = !colMeta?.type || /TEXT|CHAR|CLOB|VARCHAR/i.test(colMeta.type);
      if (!isTextLike) continue;
      if (
        /html|json|url|text|description|summary|uid|markdown|scenario|reference/i.test(h.column) &&
        !/type|state|worksheet|phrase|assigned|updated|product|folder|file|basis|channel|age/i.test(h.column)
      ) {
        continue;
      }
      const counts = new Map<string, number>();
      let tooMany = false;
      for (const r of table.rows) {
        const v = r[h.column];
        if (v != null && String(v).trim() !== '' && String(v).length <= 64) {
          const str = String(v).trim();
          counts.set(str, (counts.get(str) ?? 0) + 1);
          if (counts.size > 24) {
            tooMany = true;
            break;
          }
        }
      }
      if (!tooMany && counts.size >= 1 && counts.size <= 24) {
        candidates.push({
          column: h.column,
          header: h.header,
          values: [...counts.entries()]
            .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
            .slice(0, 14)
            .map(([value, count]) => ({ value, count })),
        });
      }
      if (candidates.length >= 4) break;
    }
    return candidates;
  }, [table, headers]);

  const selectedSet = useMemo(
    () => new Set(selectedKeys ?? []),
    [selectedKeys]
  );

  const baseFilteredRows = useMemo(() => {
    if (!table) return [];
    return table.rows.filter((row) => {
      const matchesSearch =
        !query ||
        headers.some((header) =>
          text(row[header.column]).toLowerCase().includes(query.toLowerCase())
        );
      if (!matchesSearch) return false;
      for (const [col, selectedVals] of Object.entries(multiColumnFilters)) {
        if (selectedVals && selectedVals.length > 0) {
          const cellVal = String(row[col] ?? '').trim();
          if (!selectedVals.includes(cellVal)) return false;
        }
      }
      return true;
    });
  }, [table, headers, query, multiColumnFilters]);

  const sortedBaseRows = useMemo(() => {
    const rows = [...baseFilteredRows];
    const effectiveSort = [
      ...groupFields.map((column) => ({ column, direction: 'asc' as const })),
      ...sortFields.filter((s) => !groupFields.includes(s.column)),
    ];
    if (!effectiveSort.length) return rows;
    rows.sort((a, b) => {
      for (const item of effectiveSort) {
        const order = compare(a[item.column], b[item.column]);
        if (order) return item.direction === 'desc' ? -order : order;
      }
      return 0;
    });
    return rows;
  }, [baseFilteredRows, groupFields, sortFields]);

  const baseRowEntries = useMemo(
    () => sortedBaseRows.map((row, idx) => ({ row, key: dynamicRowKey(row, idx) })),
    [sortedBaseRows]
  );

  const checkedCount = useMemo(
    () => baseRowEntries.filter((e) => selectedSet.has(e.key)).length,
    [baseRowEntries, selectedSet]
  );
  const uncheckedCount = Math.max(0, baseRowEntries.length - checkedCount);

  const sortedRows = useMemo(() => {
    if (selectionFilter === 'checked') {
      return baseRowEntries.filter((e) => selectedSet.has(e.key)).map((e) => e.row);
    }
    if (selectionFilter === 'unchecked') {
      return baseRowEntries.filter((e) => !selectedSet.has(e.key)).map((e) => e.row);
    }
    return sortedBaseRows;
  }, [baseRowEntries, sortedBaseRows, selectionFilter, selectedSet]);

  const visibleRowKeys = useMemo(
    () => sortedRows.map((r, i) => dynamicRowKey(r, i)),
    [sortedRows]
  );

  const allVisibleSelected =
    visibleRowKeys.length > 0 && visibleRowKeys.every((key) => selectedSet.has(key));

  const emitSelection = (nextSet: Set<string>) => {
    if (!onSelectedKeysChange || !table) return;
    const keys = [...nextSet];
    const selectedRows = sortedBaseRows.filter((row, idx) =>
      nextSet.has(dynamicRowKey(row, idx))
    );
    onSelectedKeysChange(keys, selectedRows);
  };

  const toggleAllVisible = () => {
    const next = new Set(selectedSet);
    if (allVisibleSelected) {
      visibleRowKeys.forEach((key) => next.delete(key));
    } else {
      visibleRowKeys.forEach((key) => next.add(key));
    }
    emitSelection(next);
  };

  const toggleRow = (row: Record<string, unknown>, index: number) => {
    const next = new Set(selectedSet);
    const key = dynamicRowKey(row, index);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    emitSelection(next);
  };

  const setGroupLevel = (index: number, value: string) => {
    const next = groupFields.slice(0, index);
    if (value) next.push(value);
    setGroupFields(next);
    onConfigChange?.(view.nodeId, { ...view.config, groupBy: next });
  };

  const toggleGroupChip = (column: string) => {
    let next: string[];
    if (groupFields.includes(column)) {
      next = groupFields.filter((c) => c !== column);
    } else if (groupFields.length < 3) {
      next = [...groupFields, column];
    } else {
      next = [...groupFields.slice(0, 2), column];
    }
    setGroupFields(next);
    onConfigChange?.(view.nodeId, { ...view.config, groupBy: next });
  };

  const toggleColumnSort = (column: string, multi = false) => {
    const existing = sortFields.find((s) => s.column === column);
    let next: Array<{ column: string; direction: SortDirection }>;
    if (multi) {
      if (!existing) {
        next = [...sortFields, { column, direction: 'asc' }];
      } else if (existing.direction === 'asc') {
        next = sortFields.map((s) => (s.column === column ? { ...s, direction: 'desc' } : s));
      } else {
        next = sortFields.filter((s) => s.column !== column);
      }
    } else {
      if (!existing) {
        next = [{ column, direction: 'asc' }];
      } else if (existing.direction === 'asc') {
        next = [{ column, direction: 'desc' }];
      } else {
        next = [];
      }
    }
    setSortFields(next);
    onConfigChange?.(view.nodeId, { ...view.config, sortBy: next });
  };

  const toggleFilterChip = (column: string, value: string) => {
    setMultiColumnFilters((prev) => {
      const current = prev[column] ?? [];
      const nextVals = current.includes(value)
        ? current.filter((v) => v !== value)
        : [...current, value];
      const next = { ...prev };
      if (nextVals.length === 0) delete next[column];
      else next[column] = nextVals;
      return next;
    });
  };

  const activeFilterChipCount = Object.values(multiColumnFilters).reduce(
    (sum, arr) => sum + arr.length,
    0
  );

  if (view.error) return <div className="panel-empty" role="alert">{view.error}</div>;
  if (!table) return <div className="panel-empty">No Results output is available.</div>;

  const pageCount = Math.max(1, Math.ceil(sortedRows.length / pageSize));
  const currentPage = Math.min(page, pageCount - 1);
  const pageStart = currentPage * pageSize;
  const visible = sortedRows.slice(pageStart, pageStart + pageSize);
  const groupKey = (row: Record<string, unknown>) =>
    JSON.stringify(groupFields.map((column) => row[column]));

  const goToPage = (next: number) => {
    setPage(Math.min(pageCount - 1, Math.max(0, next)));
    scrollRef.current?.scrollTo({ top: 0 });
  };

  const controls = (
    <div className="match-grid-controls workflow-card-chip-controls">
      {/* 1. Checked / Unchecked Statistics & Quick Selection Chips */}
      <div className="chip-control-section">
        <div className="chip-control-header">
          <span>Selection &amp; Row Stats</span>
          <span className="chip-control-meta">
            {sortedRows.length.toLocaleString()} / {table.rows.length.toLocaleString()} rows
          </span>
        </div>
        <div className="data-chip-group">
          <button
            type="button"
            className={`data-chip data-chip-stat ${selectionFilter === 'checked' ? 'is-selected' : ''}`}
            title="Click to filter to checked rows only"
            onClick={() => setSelectionFilter((prev) => (prev === 'checked' ? 'all' : 'checked'))}
          >
            <span>✓ Checked</span>
            <strong>{checkedCount.toLocaleString()}</strong>
          </button>
          <button
            type="button"
            className={`data-chip data-chip-stat ${selectionFilter === 'unchecked' ? 'is-selected' : ''}`}
            title="Click to filter to unchecked rows only"
            onClick={() => setSelectionFilter((prev) => (prev === 'unchecked' ? 'all' : 'unchecked'))}
          >
            <span>☐ Unchecked</span>
            <strong>{uncheckedCount.toLocaleString()}</strong>
          </button>
          {onSelectedKeysChange && (
            <button
              type="button"
              className={`data-chip ${allVisibleSelected ? 'is-selected' : ''}`}
              onClick={toggleAllVisible}
              data-tour-id='AdhocResultsTable:AdhocResultsTable:input:select-all-filtered'
            >
              {allVisibleSelected ? 'Uncheck All' : `Check All (${visibleRowKeys.length.toLocaleString()})`}
            </button>
          )}
        </div>
      </div>

      {/* 2. Search Input */}
      <div className="match-grid-toolbar">
        <input
          type="search"
          aria-label={`Filter ${view.name}`}
          placeholder={`Search ${view.name}...`}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          data-tour-id='AdhocResultsTable:AdhocResultsTable:input:filter'
        />
      </div>

      {/* 3. Multi-Select Group By Column Chips */}
      <div className="chip-control-section">
        <div className="chip-control-header">
          <span>Group By (multi-select up to 3)</span>
          {groupFields.length > 0 && (
            <button
              type="button"
              className="chip-clear-btn"
              onClick={() => {
                setGroupFields([]);
                onConfigChange?.(view.nodeId, { ...view.config, groupBy: [] });
              }}
            >
              Clear ({groupFields.length})
            </button>
          )}
        </div>
        <div className="data-chip-group">
          {headers.slice(0, 10).map((h) => {
            const idx = groupFields.indexOf(h.column);
            const active = idx >= 0;
            return (
              <button
                key={h.column}
                type="button"
                className={`data-chip ${active ? 'is-selected' : ''}`}
                onClick={() => toggleGroupChip(h.column)}
                data-tour-id='AdhocResultsTable:AdhocResultsTable:select:group-level'
              >
                {active && <span className="data-chip-order">{idx + 1}</span>}
                <span>{h.header}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* 4. Multi-Select Sort Column Chips */}
      <div className="chip-control-section">
        <div className="chip-control-header">
          <span>Sort By (multi-select ↑/↓)</span>
          {sortFields.length > 0 && (
            <button
              type="button"
              className="chip-clear-btn"
              onClick={() => {
                setSortFields([]);
                onConfigChange?.(view.nodeId, { ...view.config, sortBy: [] });
              }}
            >
              Clear ({sortFields.length})
            </button>
          )}
        </div>
        <div className="data-chip-group">
          {headers.slice(0, 10).map((h) => {
            const idx = sortFields.findIndex((s) => s.column === h.column);
            const active = idx >= 0;
            const dir = active ? sortFields[idx].direction : null;
            return (
              <button
                key={h.column}
                type="button"
                className={`data-chip ${active ? 'is-selected' : ''}`}
                onClick={() => toggleColumnSort(h.column, true)}
              >
                {active && (
                  <span className="data-chip-order">
                    {idx + 1}
                    {dir === 'asc' ? '↑' : '↓'}
                  </span>
                )}
                <span>{h.header}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* 5. Data-Generated Multi-Select Filter Value Chips */}
      {filterableColumns.length > 0 && (
        <div className="chip-control-section">
          <div className="chip-control-header">
            <span>Filter Chips (multi-select)</span>
            {activeFilterChipCount > 0 && (
              <button
                type="button"
                className="chip-clear-btn"
                onClick={() => setMultiColumnFilters({})}
              >
                Clear ({activeFilterChipCount})
              </button>
            )}
          </div>
          {filterableColumns.map((fc) => {
            const selectedForCol = multiColumnFilters[fc.column] ?? [];
            return (
              <div key={fc.column} className="chip-filter-column-block">
                <div className="chip-filter-column-title">{fc.header}</div>
                <div className="data-chip-group">
                  {fc.values.map((item) => {
                    const isSelected = selectedForCol.includes(item.value);
                    return (
                      <button
                        key={item.value}
                        type="button"
                        className={`data-chip ${isSelected ? 'is-selected' : ''}`}
                        onClick={() => toggleFilterChip(fc.column, item.value)}
                        data-tour-id='AdhocResultsTable:AdhocResultsTable:select:filter-by'
                      >
                        <span>{item.value}</span>
                        <small>{item.count}</small>
                      </button>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );

  const renderCellValue = (columnName: string, rawVal: unknown, row: Record<string, unknown>) => {
    const strVal = text(rawVal);
    if (
      (columnName === 'url' || columnName.endsWith('_url')) &&
      typeof rawVal === 'string' &&
      /^https?:\/\//i.test(rawVal)
    ) {
      return (
        <a href={rawVal} target="_blank" rel="noreferrer" data-tour-id='AdhocResultsTable:AdhocResultsTable:a:a'>
          {rawVal}
        </a>
      );
    }
    if (
      columnName === 'work_item_id' &&
      typeof row.url === 'string' &&
      /^https?:\/\//i.test(row.url)
    ) {
      return (
        <a href={row.url} target="_blank" rel="noreferrer" data-tour-id='AdhocResultsTable:AdhocResultsTable:a:a-2'>
          {strVal}
        </a>
      );
    }
    if (columnName === 'story_markdown' && strVal.length > 140) {
      return `${strVal.replace(/\r?\n+/g, ' ').slice(0, 140)}…`;
    }
    return strVal;
  };

  return (
    <div className="adhoc-results match-grid">
      {controlsTarget ? createPortal(controls, controlsTarget) : null}
      <div className="adhoc-results-toolbar">
        {view.availableTables && view.availableTables.length > 1 && (
          <label className="adhoc-results-table-picker" style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <span>Table:</span>
            <select
              aria-label="Select result source table"
              value={view.config.inputTable ?? view.availableTables[0].name}
              onChange={(event) =>
                onConfigChange?.(view.nodeId, {
                  ...view.config,
                  inputTable: event.target.value,
                  headers: undefined,
                  groupBy: [],
                  sortBy: [],
                  filters: [],
                })
              }
              data-tour-id='AdhocResultsTable:AdhocResultsTable:select:source-table'
            >
              {view.availableTables.map((tbl) => (
                <option key={tbl.name} value={tbl.name}>
                  {tbl.name} ({tbl.rowCount.toLocaleString()} rows)
                </option>
              ))}
            </select>
          </label>
        )}
        <input
          type="search"
          aria-label={`Filter ${view.name}`}
          placeholder="Filter rows"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          data-tour-id='AdhocResultsTable:AdhocResultsTable:input:filter-2'
        />
        <div className="adhoc-results-inline-groups">
          <span>Group:</span>
          {[0, 1].map((index) => (
            <select
              key={index}
              aria-label={`Inline group level ${index + 1}`}
              value={groupFields[index] ?? ''}
              onChange={(event) => setGroupLevel(index, event.target.value)}
              data-tour-id='AdhocResultsTable:AdhocResultsTable:select:inline-group-level'
            >
              <option value="">None</option>
              {headers
                .filter((h) => !groupFields.slice(0, index).includes(h.column))
                .map((h) => (
                  <option key={h.column} value={h.column}>
                    {h.header}
                  </option>
                ))}
            </select>
          ))}
        </div>
        {onSelectedKeysChange && (
          <label className="match-grid-check-all">
            <input
              type="checkbox"
              checked={allVisibleSelected}
              onChange={toggleAllVisible}
              data-tour-id='AdhocResultsTable:AdhocResultsTable:input:select-all'
            />
            Select all ({sortedRows.length.toLocaleString()})
          </label>
        )}
        <span>
          {sortedRows.length.toLocaleString()} rows{table.truncated ? ' (source truncated)' : ''}
        </span>
      </div>

      <div className="adhoc-results-scroll match-grid-scroll" ref={scrollRef}>
        <table className="match-grid-table">
          <thead>
            <tr>
              {onSelectedKeysChange && (
                <th style={{ width: 32 }}>
                  <input
                    type="checkbox"
                    aria-label="Select all visible rows"
                    checked={allVisibleSelected}
                    onChange={toggleAllVisible}
                    data-tour-id='AdhocResultsTable:AdhocResultsTable:input:select-all-visible-rows'
                  />
                </th>
              )}
              {headers.map((header) => {
                const sortState = sortFields.find((s) => s.column === header.column);
                const colMeta = table.columns.find((c) => c.name === header.column);
                return (
                  <th
                    key={header.column}
                    onClick={() => toggleColumnSort(header.column)}
                    style={{ cursor: 'pointer', userSelect: 'none' }}
                    title={`Sort by ${header.header}${colMeta?.type ? ` (${colMeta.type})` : ''}`}
                    data-tour-id='AdhocResultsTable:AdhocResultsTable:th:sort-by'
                  >
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                      <span>{header.header}</span>
                      {sortState ? (
                        sortState.direction === 'asc' ? (
                          <ArrowUp size={12} />
                        ) : (
                          <ArrowDown size={12} />
                        )
                      ) : (
                        <ArrowUpDown size={11} style={{ opacity: 0.45 }} />
                      )}
                    </span>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {visible.map((row, index) => {
              const absoluteIdx = pageStart + index;
              const rKey = dynamicRowKey(row, absoluteIdx);
              const isChecked = selectedSet.has(rKey);
              const totalCols = headers.length + (onSelectedKeysChange ? 1 : 0);
              return (
                <React.Fragment key={rKey}>
                  {Boolean(groupFields.length) &&
                    (index === 0 || groupKey(row) !== groupKey(visible[index - 1])) && (
                      <tr className="adhoc-group-row">
                        <th colSpan={Math.max(1, totalCols)}>
                          {groupFields
                            .map((column) => `${column}: ${text(row[column])}`)
                            .join(' / ')}
                        </th>
                      </tr>
                    )}
                  <tr className={isChecked ? 'is-selected-row' : ''}>
                    {onSelectedKeysChange && (
                      <td>
                        <input
                          type="checkbox"
                          aria-label={`Select row ${absoluteIdx + 1}`}
                          checked={isChecked}
                          onChange={() => toggleRow(row, absoluteIdx)}
                          data-tour-id='AdhocResultsTable:AdhocResultsTable:input:select-row'
                        />
                      </td>
                    )}
                    {headers.map((header) => (
                      <td key={header.column} title={text(row[header.column])}>
                        {renderCellValue(header.column, row[header.column], row)}
                      </td>
                    ))}
                  </tr>
                </React.Fragment>
              );
            })}
          </tbody>
        </table>
        {!sortedRows.length && <div className="panel-empty">No rows match this view.</div>}
      </div>

      <nav className="adhoc-results-pagination match-grid-pagination" aria-label="Result table pages">
        <span className="match-grid-pagination-summary">
          {sortedRows.length === 0
            ? 'No rows'
            : `Rows ${(pageStart + 1).toLocaleString()}–${Math.min(
                pageStart + pageSize,
                sortedRows.length
              ).toLocaleString()} of ${sortedRows.length.toLocaleString()}`}
        </span>
        <div className="match-grid-pagination-controls">
          <button
            type="button"
            className="workflow-icon-button"
            title="Previous page"
            aria-label="Previous query page"
            disabled={!currentPage}
            onClick={() => goToPage(currentPage - 1)}
            data-tour-id='AdhocResultsTable:AdhocResultsTable:button:previous-query-page'
          >
            <ChevronLeft size={14} />
          </button>
          <span>
            {currentPage + 1} / {pageCount}
          </span>
          <button
            type="button"
            className="workflow-icon-button"
            title="Next page"
            aria-label="Next query page"
            disabled={currentPage + 1 >= pageCount}
            onClick={() => goToPage(currentPage + 1)}
            data-tour-id='AdhocResultsTable:AdhocResultsTable:button:next-query-page'
          >
            <ChevronRight size={14} />
          </button>
        </div>
        <label className="match-grid-pagination-size">
          Rows per page
          <select
            aria-label="Rows per page"
            value={pageSize}
            onChange={(e) => setPageSize(Number(e.target.value))}
            data-tour-id='AdhocResultsTable:AdhocResultsTable:select:rows-per-page'
          >
            {PAGE_SIZES.map((size) => (
              <option key={size} value={size}>
                {size.toLocaleString()}
              </option>
            ))}
          </select>
        </label>
      </nav>
    </div>
  );
};
