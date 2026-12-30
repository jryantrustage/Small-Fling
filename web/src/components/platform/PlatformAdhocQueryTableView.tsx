import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  ArrowDown,
  ArrowUp,
  Check,
  Code2,
  Copy,
  Database,
  Download,
  FileCode2,
  Filter,
  Layers,
  Loader2,
  Play,
  RotateCcw,
  Search,
  Table2,
  Terminal,
  X,
} from 'lucide-react';
import type {
  PlatformFileStatusFilter,
  PlatformProjectDashboardItem,
  PlatformProjectFileItem,
  PlatformScanDiffFileItem,
} from '../../types';
import { api } from '../../utils/apiClient';
import { formatBytesCompact } from '../../utils/formatters';

export type PlatformTableGroupBy = 'none' | 'dir_path' | 'ext' | 'status' | 'part_number';
export type PlatformTableSortKey = 'normalized_path' | 'lines' | 'bytes' | 'chars' | 'ext' | 'status';

interface SqlPreset {
  id: string;
  label: string;
  description: string;
  buildSql: (platformId: string) => string;
}

interface SqlQueryResult {
  mode: string;
  sql_executed: string | null;
  columns: string[];
  rows: Record<string, any>[];
  row_count: number;
  truncated: boolean;
  elapsed_ms: number;
}

export interface PlatformAdhocQueryTableViewProps {
  selectedPlatform: PlatformProjectDashboardItem;
  files: PlatformProjectFileItem[];
  scanDiffMap: Record<string, PlatformScanDiffFileItem>;
  isLoadingFiles: boolean;
  statusFilter: PlatformFileStatusFilter;
  onChangeStatusFilter: (next: PlatformFileStatusFilter) => void;
  searchQuery: string;
  onChangeSearchQuery: (next: string) => void;
  activeScanId?: string | null;
  scopeToLatestScan: boolean;
  onChangeScopeToLatestScan: (next: boolean) => void;
  selectedFilePath: string | null;
  overridingPaths: Record<string, boolean>;
  onForceRecapture: (file: PlatformProjectFileItem) => void;
  onOpenFileInMonaco: (platformId: string, normalizedPath: string) => void;
}

const STATUS_FILTER_OPTIONS: Array<{ id: PlatformFileStatusFilter; label: string }> = [
  { id: 'all', label: 'All' },
  { id: 'confirmed', label: '100% Confirmed' },
  { id: 'auto_skipped', label: 'Auto-Skipped' },
  { id: 'modified', label: 'Modified' },
  { id: 'new', label: 'New' },
];

const SQL_PRESETS: SqlPreset[] = [
  {
    id: 'selected_master',
    label: 'Project Confirmed',
    description: '100%-confirmed files in the selected project ordered by bytes descending',
    buildSql: (pid) =>
      `SELECT platform_project_id, normalized_path, file_type AS ext, verified_lines AS lines, verified_bytes AS bytes, verified_chars AS chars, confirmed_at\nFROM platform_master_files\nWHERE platform_project_id = '${pid.replace(/'/g, "''")}' AND is_100pct_confirmed = 1\nORDER BY verified_bytes DESC\nLIMIT 250;`,
  },
  {
    id: 'remaining_map',
    label: 'Remaining Map Files',
    description: 'Mapped files in latest scan not yet 100%-confirmed in Master',
    buildSql: (pid) =>
      `SELECT a.platform_project_id, a.normalized_path, a.part_number, a.scan_type AS ext, a.scan_lines AS lines, a.scan_bytes AS bytes, a.change_status\nFROM platform_scan_file_audits a\nWHERE a.platform_project_id = '${pid.replace(/'/g, "''")}'\n  AND a.change_status != 'unchanged_master_match'\n  AND a.scan_id = (SELECT scan_id FROM platform_scan_file_audits WHERE platform_project_id = '${pid.replace(/'/g, "''")}' ORDER BY created_at DESC LIMIT 1)\nORDER BY a.part_number ASC, a.start_line ASC\nLIMIT 300;`,
  },
  {
    id: 'largest_all',
    label: 'Largest (All Repos)',
    description: 'Top 100 largest 100%-confirmed files across all platform projects',
    buildSql: () =>
      `SELECT platform_project_id, normalized_path, file_type AS ext, verified_lines AS lines, verified_bytes AS bytes, confirmed_at\nFROM platform_master_files\nWHERE is_100pct_confirmed = 1\nORDER BY verified_bytes DESC\nLIMIT 100;`,
  },
  {
    id: 'ext_rollup',
    label: 'By Extension',
    description: 'File count, lines, and bytes grouped by file extension',
    buildSql: (pid) =>
      `SELECT file_type AS ext, COUNT(*) AS files, SUM(verified_lines) AS total_lines, SUM(verified_bytes) AS total_bytes\nFROM platform_master_files\nWHERE platform_project_id = '${pid.replace(/'/g, "''")}' AND is_100pct_confirmed = 1\nGROUP BY file_type\nORDER BY files DESC;`,
  },
  {
    id: 'dir_rollup',
    label: 'By Directory',
    description: 'File count, lines, and bytes grouped by directory path',
    buildSql: (pid) =>
      `SELECT dir_path, COUNT(*) AS files, SUM(verified_lines) AS total_lines, SUM(verified_bytes) AS total_bytes\nFROM platform_master_files\nWHERE platform_project_id = '${pid.replace(/'/g, "''")}' AND is_100pct_confirmed = 1\nGROUP BY dir_path\nORDER BY total_bytes DESC\nLIMIT 100;`,
  },
  {
    id: 'arch_links',
    label: 'Architecture Links',
    description: 'Cross-project API call and package.json dependency edges',
    buildSql: () =>
      `SELECT source_project_id, link_type, target_project_id, reference_name, source_file_path, auto_discovered\nFROM platform_project_links\nORDER BY source_project_id ASC, link_type ASC, target_project_id ASC;`,
  },
];

function resolveStatusKind(file: PlatformProjectFileItem): 'master_skip' | 'modified' | 'new' | 'confirmed' | 'unconfirmed' {
  const st = String(file.last_change_status || '').toLowerCase();
  if (file.auto_skipped || st === 'unchanged_master_match' || st === 'unchanged_skip') return 'master_skip';
  if (st === 'modified') return 'modified';
  if (st === 'new') return 'new';
  if (file.is_100pct_confirmed) return 'confirmed';
  return 'unconfirmed';
}

function formatSignedDelta(delta: number, suffix = ''): string {
  if (!delta) return '';
  return `${delta > 0 ? '+' : ''}${delta.toLocaleString()}${suffix}`;
}

/**
 * Evaluates ad-hoc structured search tokens such as:
 *   `ext:.ts lines>100 bytes<5000 dir:src/api status:confirmed part:1`
 * alongside plain substring matching on path/dir/name/ext.
 */
function matchesAdhocStructuredQuery(file: PlatformProjectFileItem, rawQuery: string): boolean {
  const q = rawQuery.trim();
  if (!q) return true;
  const tokens = q.split(/\s+/).filter(Boolean);
  const lines = file.verified_lines > 0 ? file.verified_lines : Number(file.scan_lines || 0);
  const bytes = file.verified_bytes > 0 ? file.verified_bytes : Number(file.scan_bytes || 0);
  const chars = file.verified_chars > 0 ? file.verified_chars : Number(file.scan_chars || 0);
  const statusKind = resolveStatusKind(file);
  const haystack = `${file.normalized_path} ${file.dir_path} ${file.file_name} ${file.ext} ${file.last_change_status}`.toLowerCase();

  for (const tok of tokens) {
    const low = tok.toLowerCase();
    const numMatch = low.match(/^(lines|bytes|chars|part)(>=|<=|>|<|=)(\d+)$/);
    if (numMatch) {
      const field = numMatch[1];
      const op = numMatch[2];
      const target = Number(numMatch[3]);
      const val =
        field === 'lines'
          ? lines
          : field === 'bytes'
            ? bytes
            : field === 'chars'
              ? chars
              : Number(file.part_number || 0);
      if (op === '>' && !(val > target)) return false;
      if (op === '>=' && !(val >= target)) return false;
      if (op === '<' && !(val < target)) return false;
      if (op === '<=' && !(val <= target)) return false;
      if (op === '=' && val !== target) return false;
      continue;
    }
    if (low.startsWith('ext:')) {
      const want = low.slice(4);
      const normWant = want.startsWith('.') ? want : `.${want}`;
      if ((file.ext || '').toLowerCase() !== normWant) return false;
      continue;
    }
    if (low.startsWith('dir:')) {
      const want = low.slice(4);
      if (!(file.dir_path || '').toLowerCase().includes(want)) return false;
      continue;
    }
    if (low.startsWith('status:')) {
      const want = low.slice(7);
      const stStr = `${statusKind} ${file.last_change_status || ''}`.toLowerCase();
      if (!stStr.includes(want)) return false;
      continue;
    }
    if (!haystack.includes(low)) return false;
  }
  return true;
}

export const PlatformAdhocQueryTableView: React.FC<PlatformAdhocQueryTableViewProps> = ({
  selectedPlatform,
  files,
  scanDiffMap,
  isLoadingFiles,
  statusFilter,
  onChangeStatusFilter,
  searchQuery,
  onChangeSearchQuery,
  activeScanId,
  scopeToLatestScan,
  onChangeScopeToLatestScan,
  selectedFilePath,
  overridingPaths,
  onForceRecapture,
  onOpenFileInMonaco,
}) => {
  const [queryMode, setQueryMode] = useState<'table' | 'sql'>('table');
  const [extFilter, setExtFilter] = useState<string>('all');
  const [groupBy, setGroupBy] = useState<PlatformTableGroupBy>('none');
  const [sortBy, setSortBy] = useState<PlatformTableSortKey>('normalized_path');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');

  // Ad-hoc SQL runner state
  const [sqlText, setSqlText] = useState<string>(() => SQL_PRESETS[0].buildSql(selectedPlatform.platform_project_id));
  const [activePresetId, setActivePresetId] = useState<string>('selected_master');
  const [sqlResult, setSqlResult] = useState<SqlQueryResult | null>(null);
  const [sqlError, setSqlError] = useState<string | null>(null);
  const [isRunningSql, setIsRunningSql] = useState(false);
  const [sqlCopied, setSqlCopied] = useState(false);

  // Keep preset SQL synchronized when switching selected platform project
  useEffect(() => {
    const preset = SQL_PRESETS.find((p) => p.id === activePresetId);
    if (preset) {
      setSqlText(preset.buildSql(selectedPlatform.platform_project_id));
    }
  }, [selectedPlatform.platform_project_id, activePresetId]);

  const runSqlQuery = useCallback(
    async (explicitSql?: string) => {
      const q = (explicitSql !== undefined ? explicitSql : sqlText).trim();
      if (!q) return;
      setIsRunningSql(true);
      setSqlError(null);
      try {
        const res = await api('/api/platform/query', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ sql: q, limit: 500 }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          setSqlError(data.detail || `Query failed (HTTP ${res.status})`);
          setSqlResult(null);
          return;
        }
        setSqlResult(data as SqlQueryResult);
      } catch (err: any) {
        setSqlError(err?.message || String(err));
        setSqlResult(null);
      } finally {
        setIsRunningSql(false);
      }
    },
    [sqlText]
  );

  // Auto-run active SQL preset when toggling into SQL mode
  useEffect(() => {
    if (queryMode === 'sql') {
      void runSqlQuery(sqlText);
    }
  }, [queryMode, selectedPlatform.platform_project_id]); // eslint-disable-line react-hooks/exhaustive-deps

  const availableExts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const f of files) {
      const e = (f.ext || '').toLowerCase() || '(none)';
      counts.set(e, (counts.get(e) || 0) + 1);
    }
    return Array.from(counts.entries()).sort((a, b) => b[1] - a[1]);
  }, [files]);

  const filteredAndSortedFiles = useMemo(() => {
    const filtered = files.filter((f) => {
      if (extFilter !== 'all') {
        const e = (f.ext || '').toLowerCase() || '(none)';
        if (e !== extFilter) return false;
      }
      return matchesAdhocStructuredQuery(f, searchQuery);
    });

    const mult = sortDir === 'asc' ? 1 : -1;
    return [...filtered].sort((a, b) => {
      if (sortBy === 'lines') {
        const av = a.verified_lines > 0 ? a.verified_lines : Number(a.scan_lines || 0);
        const bv = b.verified_lines > 0 ? b.verified_lines : Number(b.scan_lines || 0);
        return (av - bv) * mult;
      }
      if (sortBy === 'bytes') {
        const av = a.verified_bytes > 0 ? a.verified_bytes : Number(a.scan_bytes || 0);
        const bv = b.verified_bytes > 0 ? b.verified_bytes : Number(b.scan_bytes || 0);
        return (av - bv) * mult;
      }
      if (sortBy === 'chars') {
        const av = a.verified_chars > 0 ? a.verified_chars : Number(a.scan_chars || 0);
        const bv = b.verified_chars > 0 ? b.verified_chars : Number(b.scan_chars || 0);
        return (av - bv) * mult;
      }
      if (sortBy === 'ext') return (a.ext || '').localeCompare(b.ext || '') * mult;
      if (sortBy === 'status') return resolveStatusKind(a).localeCompare(resolveStatusKind(b)) * mult;
      return a.normalized_path.localeCompare(b.normalized_path) * mult;
    });
  }, [files, extFilter, searchQuery, sortBy, sortDir]);

  const groupedRows = useMemo(() => {
    if (groupBy === 'none') {
      return [{ groupKey: '__flat__', label: '', items: filteredAndSortedFiles, lines: 0, bytes: 0 }];
    }
    const groups = new Map<string, PlatformProjectFileItem[]>();
    for (const f of filteredAndSortedFiles) {
      let key = '';
      if (groupBy === 'dir_path') key = f.dir_path && f.dir_path !== '.' ? f.dir_path : '(root)';
      else if (groupBy === 'ext') key = f.ext || '(no ext)';
      else if (groupBy === 'status') key = resolveStatusKind(f).toUpperCase().replace('_', ' ');
      else if (groupBy === 'part_number') key = f.part_number ? `Part ${f.part_number}` : 'Unassigned Part';
      const arr = groups.get(key) || [];
      arr.push(f);
      groups.set(key, arr);
    }
    return Array.from(groups.entries())
      .map(([groupKey, items]) => ({
        groupKey,
        label: groupKey,
        items,
        lines: items.reduce((s, x) => s + (x.verified_lines > 0 ? x.verified_lines : Number(x.scan_lines || 0)), 0),
        bytes: items.reduce((s, x) => s + (x.verified_bytes > 0 ? x.verified_bytes : Number(x.scan_bytes || 0)), 0),
      }))
      .sort((a, b) => b.items.length - a.items.length || a.label.localeCompare(b.label));
  }, [filteredAndSortedFiles, groupBy]);

  const handleToggleSort = (col: PlatformTableSortKey) => {
    if (sortBy === col) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(col);
      setSortDir(col === 'normalized_path' || col === 'ext' ? 'asc' : 'desc');
    }
  };

  const handleExportSqlCsv = () => {
    if (!sqlResult || !sqlResult.columns.length) return;
    const esc = (v: any) => {
      const s = v === null || v === undefined ? '' : String(v);
      return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const header = sqlResult.columns.map(esc).join(',');
    const lines = sqlResult.rows.map((r) => sqlResult.columns.map((c) => esc(r[c])).join(','));
    const csv = [header, ...lines].join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `platform_query_${selectedPlatform.platform_project_id}_${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const handleCopySqlJson = async () => {
    if (!sqlResult) return;
    try {
      await navigator.clipboard.writeText(JSON.stringify(sqlResult.rows, null, 2));
      setSqlCopied(true);
      window.setTimeout(() => setSqlCopied(false), 1800);
    } catch {}
  };

  const renderSortIcon = (col: PlatformTableSortKey) => {
    if (sortBy !== col) return null;
    return sortDir === 'asc' ? <ArrowUp size={10} /> : <ArrowDown size={10} />;
  };

  return (
    <div className="pm-adhoc-table-container" data-testid="platform-adhoc-query-view">
      {/* Sub-mode Toggle: Structured Table vs. Ad-Hoc SQL Query */}
      <div className="pm-query-subbar">
        <div className="pm-query-mode-toggle" role="group" aria-label="Table query mode">
          <button
            type="button"
            className={`pm-query-mode-btn ${queryMode === 'table' ? 'active' : ''}`}
            data-testid="pm-query-mode-table"
            onClick={() => setQueryMode('table')}
          >
            <Table2 size={11} />
            <span>Structured Table</span>
          </button>
          <button
            type="button"
            className={`pm-query-mode-btn ${queryMode === 'sql' ? 'active' : ''}`}
            data-testid="pm-query-mode-sql"
            onClick={() => setQueryMode('sql')}
          >
            <Terminal size={11} />
            <span>Ad-Hoc SQL Query</span>
          </button>
        </div>

        {queryMode === 'table' && (
          <div className="pm-table-adhoc-controls">
            <label className="pm-inline-select-wrap" title="Filter by file extension">
              <span>Ext:</span>
              <select
                className="pm-inline-select"
                value={extFilter}
                onChange={(e) => setExtFilter(e.target.value)}
              >
                <option value="all">All ({files.length})</option>
                {availableExts.map(([e, cnt]) => (
                  <option key={e} value={e}>
                    {e} ({cnt})
                  </option>
                ))}
              </select>
            </label>

            <label className="pm-inline-select-wrap" title="Group rows with metric rollups">
              <Layers size={10} />
              <span>Group:</span>
              <select
                className="pm-inline-select"
                data-testid="pm-table-groupby-select"
                value={groupBy}
                onChange={(e) => setGroupBy(e.target.value as PlatformTableGroupBy)}
              >
                <option value="none">Flat List</option>
                <option value="dir_path">Directory</option>
                <option value="ext">File Type</option>
                <option value="status">Change Status</option>
                <option value="part_number">Part #</option>
              </select>
            </label>
          </div>
        )}

        {queryMode === 'sql' && (
          <div className="pm-sql-preset-bar">
            {SQL_PRESETS.map((preset) => (
              <button
                key={preset.id}
                type="button"
                className={`pm-filter-pill ${activePresetId === preset.id ? 'active' : ''}`}
                data-testid={`pm-sql-preset-${preset.id}`}
                title={preset.description}
                onClick={() => {
                  setActivePresetId(preset.id);
                  const nextSql = preset.buildSql(selectedPlatform.platform_project_id);
                  setSqlText(nextSql);
                  void runSqlQuery(nextSql);
                }}
              >
                {preset.label}
              </button>
            ))}
          </div>
        )}
      </div>

      {queryMode === 'sql' ? (
        <div className="pm-sql-workbench" data-testid="platform-sql-workbench">
          <div className="pm-sql-editor-box">
            <textarea
              className="pm-sql-textarea"
              data-testid="pm-sql-textarea"
              rows={4}
              value={sqlText}
              onChange={(e) => {
                setSqlText(e.target.value);
                setActivePresetId('');
              }}
              onKeyDown={(e) => {
                if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                  e.preventDefault();
                  void runSqlQuery();
                }
              }}
              placeholder="SELECT platform_project_id, normalized_path, verified_lines, verified_bytes FROM platform_master_files WHERE is_100pct_confirmed = 1 ORDER BY verified_bytes DESC LIMIT 100;"
              spellCheck={false}
            />
            <div className="pm-sql-action-bar">
              <div className="pm-sql-schema-hints">
                <Database size={11} color="#2dd4bf" />
                <span>Tables:</span>
                <code>platform_projects</code>
                <code>platform_master_files</code>
                <code>platform_scan_file_audits</code>
                <code>platform_map_scans</code>
                <code>platform_project_links</code>
              </div>

              <div className="pm-sql-buttons">
                {sqlResult && (
                  <span className="pm-result-count" data-testid="pm-sql-result-meta">
                    {sqlResult.row_count.toLocaleString()} row{sqlResult.row_count === 1 ? '' : 's'}
                    {sqlResult.truncated ? ' (capped)' : ''} · {sqlResult.elapsed_ms} ms
                  </span>
                )}
                {sqlResult && sqlResult.rows.length > 0 && (
                  <>
                    <button type="button" className="pm-tree-action-btn" onClick={handleExportSqlCsv} title="Download SQL results as CSV">
                      <Download size={10} />
                      <span>CSV</span>
                    </button>
                    <button type="button" className="pm-tree-action-btn" onClick={() => { void handleCopySqlJson(); }} title="Copy SQL results as JSON">
                      {sqlCopied ? <Check size={10} /> : <Copy size={10} />}
                      <span>{sqlCopied ? 'Copied' : 'JSON'}</span>
                    </button>
                  </>
                )}
                <button
                  type="button"
                  className="pm-tree-action-btn discover"
                  data-testid="pm-sql-run-btn"
                  disabled={isRunningSql}
                  onClick={() => { void runSqlQuery(); }}
                  title="Run read-only SQL query (Ctrl+Enter)"
                >
                  {isRunningSql ? <Loader2 size={10} className="spin" /> : <Play size={10} />}
                  <span>Run Query</span>
                </button>
              </div>
            </div>
          </div>

          {sqlError && (
            <div className="pm-feedback-banner error" data-testid="pm-sql-error">
              <AlertCircle size={12} />
              <span>{sqlError}</span>
            </div>
          )}

          <div className="pm-table-wrap" data-testid="pm-sql-results-wrap">
            {isRunningSql && !sqlResult ? (
              <div className="pm-empty-state">
                <Loader2 size={16} className="spin" color="#2dd4bf" />
                <span>Executing read-only SQL query…</span>
              </div>
            ) : !sqlResult || sqlResult.rows.length === 0 ? (
              <div className="pm-empty-state">
                <Terminal size={18} color="#64748b" />
                <span>{sqlResult ? 'Query returned 0 rows.' : 'Run a read-only SELECT query to inspect Platform Master Registry data.'}</span>
              </div>
            ) : (
              <table className="pm-files-table pm-sql-results-table" data-testid="pm-sql-results-table">
                <thead>
                  <tr>
                    {sqlResult.columns.map((col) => (
                      <th key={col}>{col}</th>
                    ))}
                    {sqlResult.columns.includes('normalized_path') && <th className="col-action">Monaco</th>}
                  </tr>
                </thead>
                <tbody>
                  {sqlResult.rows.map((row, idx) => {
                    const rowPath = typeof row.normalized_path === 'string' ? row.normalized_path : '';
                    const rowPid =
                      typeof row.platform_project_id === 'string' && row.platform_project_id
                        ? row.platform_project_id
                        : selectedPlatform.platform_project_id;
                    const isSelectedRow =
                      Boolean(rowPath && selectedFilePath) &&
                      rowPath.toLowerCase() === selectedFilePath!.toLowerCase() &&
                      rowPid === selectedPlatform.platform_project_id;
                    return (
                      <tr
                        key={idx}
                        className={`pm-file-row ${rowPath ? 'is-clickable' : ''} ${isSelectedRow ? 'is-selected-file' : ''}`}
                        onClick={() => {
                          if (rowPath) onOpenFileInMonaco(rowPid, rowPath);
                        }}
                      >
                        {sqlResult.columns.map((col) => {
                          const val = row[col];
                          const isNum = typeof val === 'number';
                          return (
                            <td key={col} className={isNum ? 'col-num' : ''}>
                              {val === null || val === undefined
                                ? '—'
                                : col === 'bytes' || col === 'total_bytes' || col === 'verified_bytes' || col === 'scan_bytes'
                                  ? formatBytesCompact(Number(val))
                                  : isNum
                                    ? val.toLocaleString()
                                    : String(val)}
                            </td>
                          );
                        })}
                        {sqlResult.columns.includes('normalized_path') && (
                          <td className="col-action" onClick={(e) => e.stopPropagation()}>
                            {rowPath && (
                              <button
                                type="button"
                                className="pm-open-monaco-btn"
                                onClick={() => onOpenFileInMonaco(rowPid, rowPath)}
                                title={`Open ${rowPath} in _sandbox Monaco editor`}
                              >
                                <Code2 size={10} />
                                <span>Monaco</span>
                              </button>
                            )}
                          </td>
                        )}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
        </div>
      ) : (
        <>
          {/* Filter & Ad-Hoc Search Toolbar */}
          <div className="pm-table-toolbar">
            <div className="pm-search-wrap">
              <Search size={12} className="pm-search-icon" />
              <input
                type="text"
                className="pm-search-input"
                data-testid="platform-files-search-input"
                value={searchQuery}
                onChange={(e) => onChangeSearchQuery(e.target.value)}
                placeholder={`Filter ${selectedPlatform.display_name} (supports ext:.ts lines>100 dir:src status:confirmed)...`}
                aria-label="Search platform master files"
              />
              {searchQuery && (
                <button
                  type="button"
                  className="pm-search-clear"
                  onClick={() => onChangeSearchQuery('')}
                  aria-label="Clear search"
                >
                  <X size={11} />
                </button>
              )}
            </div>

            <div className="pm-status-pills" role="group" aria-label="Filter files by status">
              <Filter size={11} color="#64748b" style={{ marginRight: 2, flexShrink: 0 }} />
              {STATUS_FILTER_OPTIONS.map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  className={`pm-filter-pill ${statusFilter === opt.id ? 'active' : ''}`}
                  data-testid={`platform-status-filter-${opt.id}`}
                  onClick={() => onChangeStatusFilter(opt.id)}
                >
                  {opt.label}
                </button>
              ))}
            </div>

            {activeScanId && (
              <label
                className="pm-scan-scope-toggle"
                title={`Show only files present in latest scan (${activeScanId})`}
              >
                <input
                  type="checkbox"
                  checked={scopeToLatestScan}
                  onChange={(e) => onChangeScopeToLatestScan(e.target.checked)}
                />
                <span>Latest scan only</span>
              </label>
            )}

            <span className="pm-result-count" data-testid="platform-files-count">
              {filteredAndSortedFiles.length.toLocaleString()} file{filteredAndSortedFiles.length === 1 ? '' : 's'}
            </span>
          </div>

          {/* Searchable / Sortable / Groupable File Table */}
          <div className="pm-table-wrap" data-testid="platform-files-table-wrap">
            {isLoadingFiles && files.length === 0 ? (
              <div className="pm-empty-state">
                <Loader2 size={18} className="spin" color="#34d399" />
                <span>Loading {selectedPlatform.display_name} master registry…</span>
              </div>
            ) : filteredAndSortedFiles.length === 0 ? (
              <div className="pm-empty-state" data-testid="platform-files-empty">
                <FileCode2 size={22} color="#64748b" />
                <div>
                  <strong>
                    {searchQuery || statusFilter !== 'all' || extFilter !== 'all'
                      ? 'No files match this filter'
                      : `${selectedPlatform.display_name} — Awaiting Source Capture`}
                  </strong>
                  <p>
                    {searchQuery || statusFilter !== 'all' || extFilter !== 'all'
                      ? 'Try clearing your ad-hoc filter tokens or selecting "All".'
                      : `Capture & verify a _map.md bundle matching aliases [${(selectedPlatform.path_aliases || []).slice(0, 4).join(', ') || selectedPlatform.slug}] to populate its permanent 100%-confirmed master files.`}
                  </p>
                </div>
              </div>
            ) : (
              <table className="pm-files-table" data-testid="platform-files-table">
                <thead>
                  <tr>
                    <th className="col-path sortable" onClick={() => handleToggleSort('normalized_path')}>
                      <span>Path</span> {renderSortIcon('normalized_path')}
                    </th>
                    <th className="col-num sortable" onClick={() => handleToggleSort('lines')}>
                      <span>Lines</span> {renderSortIcon('lines')}
                    </th>
                    <th className="col-num sortable" onClick={() => handleToggleSort('bytes')}>
                      <span>Bytes</span> {renderSortIcon('bytes')}
                    </th>
                    <th className="col-num sortable" onClick={() => handleToggleSort('chars')}>
                      <span>Chars</span> {renderSortIcon('chars')}
                    </th>
                    <th className="col-status sortable" onClick={() => handleToggleSort('status')}>
                      <span>Change Status</span> {renderSortIcon('status')}
                    </th>
                    <th className="col-action">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {groupedRows.map((grp) => (
                    <React.Fragment key={grp.groupKey}>
                      {groupBy !== 'none' && (
                        <tr className="pm-group-header-row">
                          <td colSpan={6}>
                            <div className="pm-group-header-inner">
                              <strong>{grp.label}</strong>
                              <span>
                                {grp.items.length} file{grp.items.length === 1 ? '' : 's'} · {grp.lines.toLocaleString()} L ·{' '}
                                {formatBytesCompact(grp.bytes)}
                              </span>
                            </div>
                          </td>
                        </tr>
                      )}
                      {grp.items.map((file) => {
                        const statusKind = resolveStatusKind(file);
                        const diffItem = scanDiffMap[file.normalized_path.toLowerCase()];
                        const isModified = statusKind === 'modified';
                        const displayLines =
                          file.verified_lines > 0 ? file.verified_lines : Number(file.scan_lines || 0);
                        const displayBytes =
                          file.verified_bytes > 0 ? file.verified_bytes : Number(file.scan_bytes || 0);
                        const displayChars =
                          file.verified_chars > 0 ? file.verified_chars : Number(file.scan_chars || 0);
                        const isBusy = Boolean(overridingPaths[file.normalized_path]);
                        const leafName =
                          file.file_name || file.normalized_path.split('/').pop() || file.normalized_path;
                        const dirDisplay =
                          file.dir_path && file.dir_path !== '.' ? `${file.dir_path}/` : '';
                        const isSelectedFile =
                          Boolean(selectedFilePath) &&
                          file.normalized_path.toLowerCase() === selectedFilePath!.toLowerCase();

                        return (
                          <tr
                            key={`${file.platform_project_id}:${file.normalized_path}`}
                            className={`pm-file-row status-${statusKind} is-clickable ${
                              isSelectedFile ? 'is-selected-file' : ''
                            }`}
                            data-testid="platform-file-row"
                            data-normalized-path={file.normalized_path}
                            data-change-status={statusKind}
                            onClick={() => onOpenFileInMonaco(file.platform_project_id, file.normalized_path)}
                          >
                            <td className="col-path" title={`${file.normalized_path} — Click to open in _sandbox Monaco`}>
                              <div className="pm-path-cell">
                                <FileCode2 size={12} className="pm-file-icon" />
                                <div className="pm-path-text">
                                  <span className="pm-path-dir">{dirDisplay}</span>
                                  <span className="pm-path-name">{leafName}</span>
                                </div>
                                {file.ext && <span className="pm-ext-tag">{file.ext}</span>}
                              </div>
                            </td>

                            <td className="col-num">
                              <span>{displayLines.toLocaleString()}</span>
                              {isModified && diffItem && diffItem.lines_delta !== 0 && (
                                <span
                                  className={`pm-delta-tag ${diffItem.lines_delta > 0 ? 'pos' : 'neg'}`}
                                  title={`Master: ${diffItem.master_lines ?? 0} → Scan: ${diffItem.scan_lines}`}
                                >
                                  {formatSignedDelta(diffItem.lines_delta, 'L')}
                                </span>
                              )}
                            </td>

                            <td className="col-num" title={`${displayBytes.toLocaleString()} bytes`}>
                              <span>{formatBytesCompact(displayBytes)}</span>
                              {isModified && diffItem && diffItem.bytes_delta !== 0 && (
                                <span
                                  className={`pm-delta-tag ${diffItem.bytes_delta > 0 ? 'pos' : 'neg'}`}
                                  title={`Master: ${diffItem.master_bytes ?? 0} B → Scan: ${diffItem.scan_bytes} B`}
                                >
                                  {formatSignedDelta(diffItem.bytes_delta, 'B')}
                                </span>
                              )}
                            </td>

                            <td className="col-num">
                              <span>{displayChars.toLocaleString()}</span>
                              {isModified && diffItem && diffItem.chars_delta !== 0 && (
                                <span
                                  className={`pm-delta-tag ${diffItem.chars_delta > 0 ? 'pos' : 'neg'}`}
                                  title={`Master: ${diffItem.master_chars ?? 0} → Scan: ${diffItem.scan_chars}`}
                                >
                                  {formatSignedDelta(diffItem.chars_delta)}
                                </span>
                              )}
                            </td>

                            <td className="col-status">
                              {statusKind === 'master_skip' && (
                                <span className="pm-status-badge master-skip" data-testid="platform-status-badge">
                                  MASTER ✔ SKIP
                                </span>
                              )}
                              {statusKind === 'modified' && (
                                <span className="pm-status-badge modified" data-testid="platform-status-badge">
                                  MODIFIED
                                </span>
                              )}
                              {statusKind === 'new' && (
                                <span className="pm-status-badge new-file" data-testid="platform-status-badge">
                                  NEW
                                </span>
                              )}
                              {statusKind === 'confirmed' && (
                                <span className="pm-status-badge confirmed" data-testid="platform-status-badge">
                                  CONFIRMED ✔
                                </span>
                              )}
                              {statusKind === 'unconfirmed' && (
                                <span className="pm-status-badge unconfirmed" data-testid="platform-status-badge">
                                  UNCONFIRMED
                                </span>
                              )}
                            </td>

                            <td className="col-action" onClick={(e) => e.stopPropagation()}>
                              <div className="pm-row-action-group">
                                <button
                                  type="button"
                                  className="pm-open-monaco-btn"
                                  data-testid="platform-open-monaco-btn"
                                  onClick={() => onOpenFileInMonaco(file.platform_project_id, file.normalized_path)}
                                  title={`Open ${file.normalized_path} in _sandbox Monaco editor`}
                                >
                                  <Code2 size={10} />
                                  <span>Monaco</span>
                                </button>
                                {(statusKind === 'master_skip' || statusKind === 'confirmed') && (
                                  <button
                                    type="button"
                                    className="pm-force-recapture-btn"
                                    data-testid="platform-force-recapture-btn"
                                    disabled={isBusy}
                                    onClick={() => onForceRecapture(file)}
                                    title="Unskip this master file and force G3 to recapture it on next run"
                                  >
                                    {isBusy ? <Loader2 size={10} className="spin" /> : <RotateCcw size={10} />}
                                    <span>Recapture</span>
                                  </button>
                                )}
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </React.Fragment>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </>
      )}
    </div>
  );
};
