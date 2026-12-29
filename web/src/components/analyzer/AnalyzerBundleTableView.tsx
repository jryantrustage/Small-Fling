import React, { useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  Camera,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Code2,
  FileCode2,
  Filter,
  FolderOpen,
  Layers,
  ScanLine,
  Search,
  Sparkles,
  X,
  XCircle,
} from 'lucide-react';
import { formatBytesCompact } from '../../utils/formatters';
import {
  computeRollupSummary,
  groupDatasetRows,
  matchesAttributeTokens,
  sortDatasetRows,
  tokenizeSearchQuery,
  type BundleDatasetFileRow,
  type BundleDatasetPartMeta,
  type CanonicalFileStatus,
  type TableGroupByMode,
  type TableSortColumn,
} from './bundleDatasetUtils';

export type VarianceFilterMode =
  | 'all'
  | 'exact_100'
  | 'has_variance'
  | 'parsed_100'
  | 'size_delta'
  | 'lines_delta'
  | 'chars_delta'
  | 'ast_errors';

export interface AnalyzerBundleTableViewProps {
  bundleName: string;
  parts: BundleDatasetPartMeta[];
  rows: BundleDatasetFileRow[];
  selectedFilePath: string;
  isLoading: boolean;
  onOpenFileInSandbox: (row: BundleDatasetFileRow) => void;
  onInspectSourceGutter?: (frameId: string, lineNumber: number, sourceLabel?: string) => void;
}

function formatDeltaBadge(delta: number, suffix = ''): string {
  if (!delta) return '0';
  return `${delta > 0 ? '+' : ''}${delta.toLocaleString()}${suffix}`;
}

function statusPillMeta(status: CanonicalFileStatus): { label: string; cls: string } {
  switch (status) {
    case 'success':
      return { label: 'Success', cls: 'st-success' };
    case 'failure':
      return { label: 'Failure', cls: 'st-failure' };
    case 'ocr_parsed':
      return { label: 'OCR Parsed', cls: 'st-ocr' };
    case 'images':
      return { label: 'Images', cls: 'st-images' };
    default:
      return { label: 'Pending', cls: 'st-pending' };
  }
}

export const AnalyzerBundleTableView: React.FC<AnalyzerBundleTableViewProps> = ({
  bundleName,
  parts,
  rows,
  selectedFilePath,
  isLoading,
  onOpenFileInSandbox,
  onInspectSourceGutter,
}) => {
  const [searchQuery, setSearchQuery] = useState('');
  const [varianceFilter, setVarianceFilter] = useState<VarianceFilterMode>('all');
  const [statusFilter, setStatusFilter] = useState<'all' | CanonicalFileStatus>('all');
  const [partFilter, setPartFilter] = useState<string>('all');
  const [extFilter, setExtFilter] = useState<string>('all');
  const [groupBy, setGroupBy] = useState<TableGroupByMode>('part');
  const [sortBy, setSortBy] = useState<TableSortColumn>('variance_pct');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [collapsedGroups, setCollapsedGroups] = useState<Set<string>>(new Set());

  const tokens = useMemo(() => tokenizeSearchQuery(searchQuery), [searchQuery]);

  // Distinct options for filter dropdowns derived from the bundle markdown dataset
  const availableParts = useMemo(() => {
    const nums = new Set<number>();
    for (const p of parts) nums.add(p.part_number);
    for (const r of rows) nums.add(r.part_number);
    return Array.from(nums).sort((a, b) => a - b);
  }, [parts, rows]);

  const availableExts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const r of rows) {
      const ex = r.ext || '(none)';
      counts.set(ex, (counts.get(ex) || 0) + 1);
    }
    return Array.from(counts.entries())
      .map(([ext, count]) => ({ ext, count }))
      .sort((a, b) => b.count - a.count || a.ext.localeCompare(b.ext));
  }, [rows]);

  // Full project rollup (unfiltered) + active filtered rollup
  const filteredRows = useMemo(() => {
    return rows.filter((r) => {
      if (partFilter !== 'all' && String(r.part_number) !== partFilter) return false;
      if (extFilter !== 'all' && r.ext !== extFilter) return false;
      if (statusFilter !== 'all') {
        if (statusFilter === 'images') {
          if (!r.has_images) return false;
        } else if (statusFilter === 'ocr_parsed') {
          if (!r.ocr_parsed) return false;
        } else if (r.status !== statusFilter) {
          return false;
        }
      }
      if (varianceFilter === 'exact_100' && !(r.parsed_100pct && r.ast_error_count === 0)) return false;
      if (varianceFilter === 'has_variance' && r.variance_kinds.length === 0 && r.variance_pct === 0) return false;
      if (varianceFilter === 'parsed_100' && !r.parsed_100pct) return false;
      if (varianceFilter === 'size_delta' && r.size_delta === 0) return false;
      if (varianceFilter === 'lines_delta' && r.lines_delta === 0) return false;
      if (varianceFilter === 'chars_delta' && r.chars_delta === 0) return false;
      if (varianceFilter === 'ast_errors' && r.ast_error_count <= 0) return false;

      return matchesAttributeTokens(r, tokens);
    });
  }, [rows, partFilter, extFilter, statusFilter, varianceFilter, tokens]);

  const sortedRows = useMemo(() => sortDatasetRows(filteredRows, sortBy, sortDir), [filteredRows, sortBy, sortDir]);
  const groupedBuckets = useMemo(() => groupDatasetRows(sortedRows, groupBy), [sortedRows, groupBy]);
  const projectRollup = useMemo(() => computeRollupSummary(filteredRows), [filteredRows]);

  const handleSortClick = (col: TableSortColumn) => {
    if (sortBy === col) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(col);
      setSortDir(col === 'path' || col === 'dir_path' || col === 'ext' || col === 'part_number' ? 'asc' : 'desc');
    }
  };

  const renderSortIcon = (col: TableSortColumn) => {
    if (sortBy !== col) return <ArrowUpDown size={10} className="sort-icon-idle" />;
    return sortDir === 'asc' ? <ArrowUp size={10} color="#38bdf8" /> : <ArrowDown size={10} color="#38bdf8" />;
  };

  const toggleGroup = (key: string) => {
    setCollapsedGroups((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  const removeToken = (idx: number) => {
    setSearchQuery(tokens.filter((_, i) => i !== idx).join(' '));
  };

  const clearAllFilters = () => {
    setSearchQuery('');
    setVarianceFilter('all');
    setStatusFilter('all');
    setPartFilter('all');
    setExtFilter('all');
  };

  const hasActiveFilters =
    Boolean(searchQuery.trim()) ||
    varianceFilter !== 'all' ||
    statusFilter !== 'all' ||
    partFilter !== 'all' ||
    extFilter !== 'all';

  return (
    <div className="analyzer-bundle-table-view" data-testid="analyzer-bundle-table-view">
      {/* PROJECT-LEVEL ROLLUP STRIP (Directories, File Types, Size, Chars, Accuracy/Variance & Status Counts) */}
      <div className="bundle-table-project-rollup" data-testid="table-project-rollup-bar">
        <div className="btr-rollup-primary-row">
          <div className="btr-project-identity">
            <Layers size={13} color="#a78bfa" />
            <span className="btr-project-name">{bundleName || 'Bundle Project'}</span>
            <span className="btr-metric-pill purple">
              {projectRollup.partsCount}P · {projectRollup.filesCount}/{rows.length} Files · {projectRollup.uniqueDirsCount} Dirs
            </span>
          </div>

          <div className="btr-rollup-stats">
            <span className="btr-metric-pill cyan" data-testid="rollup-size-stat" title={`Expected: ${projectRollup.expectedSize.toLocaleString()}B · Actual: ${projectRollup.actualSize.toLocaleString()}B · Δ ${formatDeltaBadge(projectRollup.sizeDelta, 'B')}`}>
              Size <strong>{formatBytesCompact(projectRollup.actualSize || projectRollup.expectedSize)}</strong>
              {projectRollup.sizeDelta !== 0 && (
                <em className="btr-delta-warn">({formatDeltaBadge(projectRollup.sizeDelta, 'B')})</em>
              )}
            </span>
            <span className="btr-metric-pill" data-testid="rollup-chars-stat" title={`Expected Chars: ${projectRollup.expectedChars.toLocaleString()} · Actual: ${projectRollup.actualChars.toLocaleString()}`}>
              Chars <strong>{(projectRollup.actualChars || projectRollup.expectedChars).toLocaleString()}</strong>
            </span>
            <span className="btr-metric-pill" data-testid="rollup-lines-stat" title={`Expected Lines: ${projectRollup.expectedLines.toLocaleString()} · Actual: ${projectRollup.actualLines.toLocaleString()}`}>
              Lines <strong>{(projectRollup.actualLines || projectRollup.expectedLines).toLocaleString()}</strong>
            </span>
            <span
              className={`btr-metric-pill ${projectRollup.avgVariancePct === 0 ? 'emerald' : 'amber'}`}
              data-testid="rollup-accuracy-stat"
              title={`Average reproduction accuracy across OCR-parsed files: ${projectRollup.avgAccuracyPct}% (Variance: ${projectRollup.avgVariancePct}%)`}
            >
              Acc <strong>{projectRollup.avgAccuracyPct}%</strong>
              <span> · Δ {projectRollup.avgVariancePct}%</span>
            </span>
          </div>
        </div>

        {/* Status Rollup + File Types Rollup Row */}
        <div className="btr-rollup-secondary-row">
          <div className="btr-status-rollup-group" data-testid="rollup-status-counts">
            <button
              type="button"
              className={`btr-status-chip images ${statusFilter === 'images' ? 'active' : ''}`}
              onClick={() => setStatusFilter((s) => (s === 'images' ? 'all' : 'images'))}
              title="Filter files with captured source PNG images"
            >
              <Camera size={10} />
              <span>Images: <strong>{projectRollup.totalImages}</strong> ({projectRollup.filesWithImages}f)</span>
            </button>
            <button
              type="button"
              className={`btr-status-chip ocr ${statusFilter === 'ocr_parsed' ? 'active' : ''}`}
              onClick={() => setStatusFilter((s) => (s === 'ocr_parsed' ? 'all' : 'ocr_parsed'))}
              title="Filter OCR-parsed files"
            >
              <Sparkles size={10} />
              <span>OCR Parsed: <strong>{projectRollup.ocrParsedCount}</strong></span>
            </button>
            <button
              type="button"
              className={`btr-status-chip success ${statusFilter === 'success' ? 'active' : ''}`}
              onClick={() => setStatusFilter((s) => (s === 'success' ? 'all' : 'success'))}
              title="Filter 100% exact, 0-AST-error success files"
            >
              <CheckCircle2 size={10} />
              <span>Success: <strong>{projectRollup.successCount}</strong></span>
            </button>
            <button
              type="button"
              className={`btr-status-chip failure ${statusFilter === 'failure' ? 'active' : ''}`}
              onClick={() => setStatusFilter((s) => (s === 'failure' ? 'all' : 'failure'))}
              title="Filter files with variance or AST errors"
            >
              <XCircle size={10} />
              <span>Failure: <strong>{projectRollup.failureCount}</strong></span>
            </button>
            {projectRollup.totalAstErrors > 0 && (
              <button
                type="button"
                className={`btr-status-chip ast ${varianceFilter === 'ast_errors' ? 'active' : ''}`}
                onClick={() => setVarianceFilter((v) => (v === 'ast_errors' ? 'all' : 'ast_errors'))}
                title="Filter files with AST parsing errors"
              >
                <AlertTriangle size={10} />
                <span>AST Errs: <strong>{projectRollup.totalAstErrors}</strong> ({projectRollup.filesWithAstErrors}f)</span>
              </button>
            )}
          </div>

          <div className="btr-filetypes-rollup" data-testid="rollup-file-types">
            {projectRollup.fileTypes.slice(0, 7).map((ft) => (
              <button
                key={ft.ext}
                type="button"
                className={`btr-ext-chip ${extFilter === ft.ext ? 'active' : ''}`}
                onClick={() => setExtFilter((cur) => (cur === ft.ext ? 'all' : ft.ext))}
                title={`Filter by file type ${ft.ext} (${ft.count} files)`}
              >
                <span>{ft.ext}</span>
                <strong>{ft.count}</strong>
              </button>
            ))}
            {projectRollup.fileTypes.length > 7 && (
              <span className="btr-ext-more">+{projectRollup.fileTypes.length - 7} types</span>
            )}
          </div>
        </div>
      </div>

      {/* ATTRIBUTE SEARCH, FILTER & GROUP-BY TOOLBAR */}
      <div className="bundle-table-toolbar" data-testid="bundle-table-toolbar">
        <div className="btr-search-box">
          <Search size={12} color="#64748b" />
          <input
            type="text"
            className="btr-search-input"
            data-testid="table-attr-search-input"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search hydration attrs: ext:.tsx dir:atoms status:failure variance:size size>1000 chars>500 ast>0 part:1..."
            aria-label="Search bundle markdown attributes"
          />
          {searchQuery && (
            <button type="button" className="btr-clear-btn" onClick={() => setSearchQuery('')} title="Clear search">
              <X size={11} />
            </button>
          )}
        </div>

        <div className="btr-controls-row">
          <label className="btr-select-wrap">
            <Filter size={10} />
            <span>Variance:</span>
            <select
              data-testid="table-variance-filter-select"
              value={varianceFilter}
              onChange={(e) => setVarianceFilter(e.target.value as VarianceFilterMode)}
            >
              <option value="all">All Files</option>
              <option value="exact_100">100% Exact (0 Δ)</option>
              <option value="parsed_100">100% Parsed (Isolate AST)</option>
              <option value="has_variance">Has Any Variance</option>
              <option value="size_delta">Size Variance (ΔB)</option>
              <option value="lines_delta">Line Count Variance (ΔL)</option>
              <option value="chars_delta">Char Count Variance (ΔCh)</option>
              <option value="ast_errors">AST Errors &gt; 0</option>
            </select>
          </label>

          <label className="btr-select-wrap">
            <span>Status:</span>
            <select
              data-testid="table-status-filter-select"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as 'all' | CanonicalFileStatus)}
            >
              <option value="all">All Statuses</option>
              <option value="success">Success (100%)</option>
              <option value="failure">Failure / Variance</option>
              <option value="ocr_parsed">OCR Parsed</option>
              <option value="images">Images Captured</option>
              <option value="pending">Pending</option>
            </select>
          </label>

          <label className="btr-select-wrap">
            <span>Part:</span>
            <select
              data-testid="table-part-filter-select"
              value={partFilter}
              onChange={(e) => setPartFilter(e.target.value)}
            >
              <option value="all">All Parts ({availableParts.length})</option>
              {availableParts.map((pno) => (
                <option key={pno} value={String(pno)}>
                  Part {pno}
                </option>
              ))}
            </select>
          </label>

          <label className="btr-select-wrap">
            <span>Type:</span>
            <select
              data-testid="table-ext-filter-select"
              value={extFilter}
              onChange={(e) => setExtFilter(e.target.value)}
            >
              <option value="all">All Types ({availableExts.length})</option>
              {availableExts.map((e) => (
                <option key={e.ext} value={e.ext}>
                  {e.ext} ({e.count})
                </option>
              ))}
            </select>
          </label>

          <label className="btr-select-wrap group-select">
            <Layers size={10} color="#a78bfa" />
            <span>Group By:</span>
            <select
              data-testid="table-group-by-select"
              value={groupBy}
              onChange={(e) => {
                setGroupBy(e.target.value as TableGroupByMode);
                setCollapsedGroups(new Set());
              }}
            >
              <option value="part">Project → Part → File</option>
              <option value="dir_path">Directory Path</option>
              <option value="ext">File Type (.ext)</option>
              <option value="status">Status (Images / OCR / Success / Failure)</option>
              <option value="variance">Accuracy Variance</option>
              <option value="none">None (Flat Table)</option>
            </select>
          </label>

          {hasActiveFilters && (
            <button
              type="button"
              className="btr-reset-filters-btn"
              data-testid="table-reset-filters-btn"
              onClick={clearAllFilters}
            >
              <X size={10} />
              <span>Reset</span>
            </button>
          )}
        </div>

        {tokens.length > 0 && (
          <div className="btr-token-chips-row">
            {tokens.map((tok, idx) => (
              <span key={`${tok}_${idx}`} className="vfs-search-chip">
                <span>{tok}</span>
                <button type="button" onClick={() => removeToken(idx)}>
                  <X size={9} />
                </button>
              </span>
            ))}
          </div>
        )}
      </div>

      {/* SCROLLABLE DATA TABLE WITH GROUP ROLLUP HEADERS */}
      <div className="bundle-table-scroll pane-scrollable-with-buffer" data-testid="bundle-table-scroll">
        {isLoading && rows.length === 0 ? (
          <div className="btr-empty-state">Hydrating bundle markdown table data...</div>
        ) : sortedRows.length === 0 ? (
          <div className="btr-empty-state">
            <p>No files match the active search/filter criteria.</p>
            {hasActiveFilters && (
              <button type="button" className="btr-reset-filters-btn" onClick={clearAllFilters}>
                Clear all filters
              </button>
            )}
          </div>
        ) : (
          <table className="bundle-data-table" data-testid="bundle-data-table">
            <thead>
              <tr>
                <th className="col-file">
                  <button type="button" onClick={() => handleSortClick('path')}>
                    <span>File</span>
                    {renderSortIcon('path')}
                  </button>
                </th>
                <th className="col-dir">
                  <button type="button" onClick={() => handleSortClick('dir_path')}>
                    <span>Directory Path</span>
                    {renderSortIcon('dir_path')}
                  </button>
                </th>
                <th className="col-part">
                  <button type="button" onClick={() => handleSortClick('part_number')}>
                    <span>Pt</span>
                    {renderSortIcon('part_number')}
                  </button>
                </th>
                <th className="col-ext">
                  <button type="button" onClick={() => handleSortClick('ext')}>
                    <span>Type</span>
                    {renderSortIcon('ext')}
                  </button>
                </th>
                <th className="col-acc">
                  <button type="button" onClick={() => handleSortClick('variance_pct')}>
                    <span>Accuracy / Δ</span>
                    {renderSortIcon('variance_pct')}
                  </button>
                </th>
                <th className="col-num">
                  <button type="button" onClick={() => handleSortClick('actual_lines')}>
                    <span>Lines</span>
                    {renderSortIcon('actual_lines')}
                  </button>
                </th>
                <th className="col-num">
                  <button type="button" onClick={() => handleSortClick('actual_size')}>
                    <span>Size</span>
                    {renderSortIcon('actual_size')}
                  </button>
                </th>
                <th className="col-num">
                  <button type="button" onClick={() => handleSortClick('actual_chars')}>
                    <span>Chars</span>
                    {renderSortIcon('actual_chars')}
                  </button>
                </th>
                <th className="col-num">
                  <button type="button" onClick={() => handleSortClick('images_count')}>
                    <span>Imgs</span>
                    {renderSortIcon('images_count')}
                  </button>
                </th>
                <th className="col-num">
                  <button type="button" onClick={() => handleSortClick('ast_error_count')}>
                    <span>AST</span>
                    {renderSortIcon('ast_error_count')}
                  </button>
                </th>
                <th className="col-status">
                  <button type="button" onClick={() => handleSortClick('status')}>
                    <span>Status</span>
                    {renderSortIcon('status')}
                  </button>
                </th>
                <th className="col-actions">Actions</th>
              </tr>
            </thead>

            <tbody>
              {groupedBuckets.map((bucket) => {
                const isCollapsed = groupBy !== 'none' && collapsedGroups.has(bucket.groupKey);
                const r = bucket.rollup;
                return (
                  <React.Fragment key={bucket.groupKey}>
                    {groupBy !== 'none' && (
                      <tr
                        className="btr-group-rollup-row"
                        data-testid="table-group-rollup-row"
                        data-group-key={bucket.groupKey}
                        onClick={() => toggleGroup(bucket.groupKey)}
                      >
                        <td colSpan={4}>
                          <div className="btr-group-title-cell">
                            {isCollapsed ? <ChevronRight size={12} /> : <ChevronDown size={12} />}
                            <FolderOpen size={12} color="#38bdf8" />
                            <strong className="btr-group-label">{bucket.label}</strong>
                            <span className="btr-group-badge">{r.filesCount} files</span>
                            <span className="btr-group-sub-meta">
                              {r.uniqueDirsCount} dirs · {r.fileTypes.slice(0, 3).map((t) => `${t.ext}(${t.count})`).join(', ')}
                            </span>
                          </div>
                        </td>
                        <td>
                          {r.ocrParsedCount > 0 ? (
                            <span className={`btr-acc-pill ${r.avgVariancePct === 0 ? 'exact' : r.avgVariancePct < 5 ? 'warn' : 'err'}`}>
                              {r.avgAccuracyPct}% (Δ {r.avgVariancePct}%)
                            </span>
                          ) : (
                            <span className="btr-muted">Not OCR&apos;d</span>
                          )}
                        </td>
                        <td className="num-cell rollup-num">
                          {(r.actualLines || r.expectedLines).toLocaleString()}
                          {r.linesDelta !== 0 && <span className="btr-tiny-delta">{formatDeltaBadge(r.linesDelta)}</span>}
                        </td>
                        <td className="num-cell rollup-num">
                          {formatBytesCompact(r.actualSize || r.expectedSize)}
                          {r.sizeDelta !== 0 && <span className="btr-tiny-delta">{formatDeltaBadge(r.sizeDelta, 'B')}</span>}
                        </td>
                        <td className="num-cell rollup-num">
                          {(r.actualChars || r.expectedChars).toLocaleString()}
                        </td>
                        <td className="num-cell rollup-num">{r.totalImages}</td>
                        <td className={`num-cell rollup-num ${r.totalAstErrors > 0 ? 'ast-err-text' : ''}`}>
                          {r.totalAstErrors}
                        </td>
                        <td colSpan={2}>
                          <div className="btr-group-status-rollup">
                            <span className="mini-st ok">{r.successCount}✓</span>
                            <span className="mini-st fail">{r.failureCount}✕</span>
                            <span className="mini-st ocr">{r.ocrParsedCount} OCR</span>
                          </div>
                        </td>
                      </tr>
                    )}

                    {!isCollapsed &&
                      bucket.rows.map((row) => {
                        const isSel = row.normalized_path === selectedFilePath;
                        const stMeta = statusPillMeta(row.status);
                        return (
                          <tr
                            key={row.id}
                            className={`btr-file-row ${isSel ? 'selected' : ''} status-${row.status}`}
                            data-testid="table-file-row"
                            data-normalized-path={row.normalized_path}
                            data-part-number={row.part_number}
                            data-status={row.status}
                            onClick={() => row.has_vfs_content && onOpenFileInSandbox(row)}
                          >
                            <td className="col-file">
                              <div className="btr-file-name-cell" title={row.normalized_path}>
                                <FileCode2 size={11} color={row.ast_error_count > 0 ? '#f87171' : row.parsed_100pct ? '#34d399' : '#38bdf8'} style={{ flexShrink: 0 }} />
                                <span className="btr-file-short">{row.short_name}</span>
                                {row.parsed_100pct && (
                                  <span className="btr-parsed100-tag" title="100% successfully parsed from bundle markdown">100%</span>
                                )}
                              </div>
                            </td>
                            <td className="col-dir" title={row.dir_path}>
                              <span className="btr-dir-text">{row.dir_path}</span>
                            </td>
                            <td className="col-part">P{row.part_number}</td>
                            <td className="col-ext">
                              <span className="btr-type-pill">{row.ext}</span>
                            </td>
                            <td className="col-acc">
                              <div className="btr-acc-cell">
                                <span className={`btr-acc-pill ${row.variance_pct === 0 && row.ocr_parsed ? 'exact' : row.variance_pct < 5 ? 'warn' : 'err'}`}>
                                  {row.ocr_parsed ? `${row.accuracy_pct}%` : '—'}
                                </span>
                                {row.variance_kinds.length > 0 && (
                                  <span className="btr-var-tags" title={`Variances: ${row.variance_kinds.join(', ')}`}>
                                    {row.variance_kinds.join('·')}
                                  </span>
                                )}
                              </div>
                            </td>
                            <td className="num-cell" title={`Expected: ${row.expected_lines} · Actual: ${row.actual_lines}`}>
                              <span>{row.ocr_parsed ? row.actual_lines.toLocaleString() : row.expected_lines.toLocaleString()}</span>
                              {row.lines_delta !== 0 && (
                                <span className="btr-tiny-delta">{formatDeltaBadge(row.lines_delta)}</span>
                              )}
                            </td>
                            <td className="num-cell" title={`Expected: ${row.expected_size}B · Actual: ${row.actual_size}B`}>
                              <span>{formatBytesCompact(row.ocr_parsed ? row.actual_size : row.expected_size, { ultra: true })}</span>
                              {row.size_delta !== 0 && (
                                <span className="btr-tiny-delta">{formatDeltaBadge(row.size_delta, 'B')}</span>
                              )}
                            </td>
                            <td className="num-cell" title={`Expected: ${row.expected_chars} · Actual: ${row.actual_chars}`}>
                              <span>{(row.ocr_parsed ? row.actual_chars : row.expected_chars).toLocaleString()}</span>
                              {row.chars_delta !== 0 && (
                                <span className="btr-tiny-delta">{formatDeltaBadge(row.chars_delta)}</span>
                              )}
                            </td>
                            <td className="num-cell">
                              <span className={row.has_images ? 'btr-img-cnt' : 'btr-muted'}>{row.images_count}</span>
                            </td>
                            <td className="num-cell">
                              <span className={row.ast_error_count > 0 ? 'btr-ast-err-badge' : 'btr-muted'}>
                                {row.ast_error_count}
                              </span>
                            </td>
                            <td className="col-status">
                              <span className={`btr-status-badge ${stMeta.cls}`}>{stMeta.label}</span>
                            </td>
                            <td className="col-actions" onClick={(e) => e.stopPropagation()}>
                              <div className="btr-row-actions">
                                <button
                                  type="button"
                                  className="btr-row-btn"
                                  data-testid="table-open-monaco-btn"
                                  disabled={!row.has_vfs_content}
                                  onClick={() => onOpenFileInSandbox(row)}
                                  title={row.has_vfs_content ? 'Open in VFS Tree & Monaco Editor' : 'File not yet hydrated in VFS'}
                                >
                                  <Code2 size={10} />
                                  <span>IDE</span>
                                </button>
                                {onInspectSourceGutter && row.start_md_line > 0 && (
                                  <button
                                    type="button"
                                    className="btr-row-btn ocr"
                                    onClick={() =>
                                      onInspectSourceGutter(
                                        row.source_frame_ids[0] || '',
                                        row.start_md_line,
                                        row.normalized_path
                                      )
                                    }
                                    title={`Jump to source OCR frame at L${row.start_md_line}`}
                                  >
                                    <ScanLine size={10} />
                                  </button>
                                )}
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                  </React.Fragment>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
};
