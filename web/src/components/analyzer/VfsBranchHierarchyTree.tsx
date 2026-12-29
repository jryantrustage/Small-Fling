import React, { useMemo, useState } from 'react';
import {
  Braces,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Database,
  File,
  FileCode2,
  FileText,
  Folder,
  FolderOpen,
  GitBranch,
  Play,
  RotateCw,
  Search,
  Settings,
  Sparkles,
  X,
  XCircle,
} from 'lucide-react';
import { formatBytesCompact, normalizeRelPath } from '../../utils/formatters';
import type { CompilerDiagnostic, VfsFileEntry } from './analyzerHelpers';
import {
  buildVfsBranchTree,
  computeVfsFileMetrics,
  matchesAttributeTokens,
  synthesizeDatasetRowsFromVfs,
  tokenizeSearchQuery,
  type BundleDatasetFileRow,
  type VfsBranchFileLeaf,
  type VfsBranchFolderNode,
} from './bundleDatasetUtils';

export type VfsScopeFilter = 'all' | 'parsed_100' | 'ast_errors';

export interface VfsBranchHierarchyTreeProps {
  vfsFiles: VfsFileEntry[];
  datasetRows: BundleDatasetFileRow[];
  diagnosticsByFile: Map<string, CompilerDiagnostic[]>;
  fileDiagCounts: Record<string, number>;
  diffCountsByPath: Map<string, number>;
  selectedFilePath: string;
  searchQuery: string;
  onChangeSearchQuery: (q: string) => void;
  scopeFilter: VfsScopeFilter;
  onChangeScopeFilter: (scope: VfsScopeFilter) => void;
  isLoading: boolean;
  isRunningPreFix: boolean;
  onSelectFile: (file: VfsFileEntry, opts?: { openDiff?: boolean; searchTerm?: string }) => void;
  onRunPreFix: () => void;
  onCollapseTree?: () => void;
  projectId: string;
}

const JSON_EXTS = new Set(['.json', '.jsonc']);
const DB_EXTS = new Set(['.sql', '.ddl', '.db', '.sqlite', '.prisma']);
const CONFIG_EXTS = new Set(['.yaml', '.yml', '.xml', '.toml', '.ini', '.env', '.config', '.csproj']);
const CODE_EXTS = new Set(['.ts', '.tsx', '.js', '.jsx', '.mjs', '.cjs', '.py', '.java', '.kt', '.cs', '.go', '.rs', '.css', '.scss', '.html', '.sh', '.ps1']);

function renderLeafIcon(shortName: string, ext?: string) {
  const low = (shortName || '').toLowerCase();
  const normExt = (ext || (low.includes('.') ? `.${low.split('.').pop()}` : '')).toLowerCase();
  const dotExt = normExt.startsWith('.') ? normExt : normExt ? `.${normExt}` : '';
  if (JSON_EXTS.has(dotExt)) return <Braces size={12} color="#34d399" style={{ flexShrink: 0 }} />;
  if (DB_EXTS.has(dotExt)) return <Database size={12} color="#eab308" style={{ flexShrink: 0 }} />;
  if (CONFIG_EXTS.has(dotExt)) return <Settings size={12} color="#f59e0b" style={{ flexShrink: 0 }} />;
  if (CODE_EXTS.has(dotExt)) return <FileCode2 size={12} color="#38bdf8" style={{ flexShrink: 0 }} />;
  if (dotExt === '.md' || dotExt === '.txt') return <FileText size={12} color="#a78bfa" style={{ flexShrink: 0 }} />;
  return <File size={12} color="#94a3b8" style={{ flexShrink: 0 }} />;
}

function countContentMatches(content: string, freeTokens: string[]): number {
  if (!content || freeTokens.length === 0) return 0;
  const low = content.toLowerCase();
  let total = 0;
  for (const t of freeTokens) {
    if (t.length < 2) continue;
    let pos = 0;
    while (pos < low.length) {
      const idx = low.indexOf(t, pos);
      if (idx === -1) break;
      total += 1;
      pos = idx + t.length;
      if (total >= 999) return total;
    }
  }
  return total;
}

export const VfsBranchHierarchyTree: React.FC<VfsBranchHierarchyTreeProps> = ({
  vfsFiles,
  datasetRows,
  diagnosticsByFile,
  fileDiagCounts,
  diffCountsByPath,
  selectedFilePath,
  searchQuery,
  onChangeSearchQuery,
  scopeFilter,
  onChangeScopeFilter,
  isLoading,
  isRunningPreFix,
  onSelectFile,
  onRunPreFix,
  onCollapseTree,
  projectId,
}) => {
  const [collapsedFolders, setCollapsedFolders] = useState<Set<string>>(new Set());

  const tokens = useMemo(() => tokenizeSearchQuery(searchQuery), [searchQuery]);
  const freeTextTokens = useMemo(
    () =>
      tokens
        .filter((t) => !t.includes(':') && !/[><=]/.test(t))
        .map((t) => t.toLowerCase()),
    [tokens]
  );

  const rowByNormPath = useMemo(() => {
    const map = new Map<string, BundleDatasetFileRow>();
    const sourceRows =
      datasetRows.length > 0
        ? datasetRows
        : synthesizeDatasetRowsFromVfs(vfsFiles, diagnosticsByFile, fileDiagCounts, projectId);
    for (const r of sourceRows) {
      map.set(normalizeRelPath(r.normalized_path || r.path).toLowerCase(), r);
    }
    return map;
  }, [datasetRows, vfsFiles, diagnosticsByFile, fileDiagCounts, projectId]);

  const allLeaves = useMemo<VfsBranchFileLeaf[]>(() => {
    return vfsFiles
      .filter((f) => f.tag_status !== 'generated')
      .map((f) => {
        const normPath = normalizeRelPath(f.normalized_path || f.path);
        const lowKey = normPath.toLowerCase();
        const shortName = normPath.split('/').pop() || normPath;
        const dirPath = normPath.includes('/') ? normPath.slice(0, normPath.lastIndexOf('/')) : '(root)';
        let ext = (f.ext || (shortName.includes('.') ? `.${shortName.split('.').pop()}` : '(none)')).toLowerCase();
        if (ext && !ext.startsWith('.') && ext !== '(none)') ext = `.${ext}`;

        const dsRow = rowByNormPath.get(lowKey);
        const astErrorCount =
          fileDiagCounts[normPath] ??
          dsRow?.ast_error_count ??
          (diagnosticsByFile.get(normPath)?.length || 0);
        const computed = computeVfsFileMetrics(f, astErrorCount);
        const parsed100Pct = dsRow ? dsRow.parsed_100pct : computed.parsed100Pct;
        const diffCount =
          diffCountsByPath.get(normPath) ??
          diffCountsByPath.get(lowKey) ??
          Number(f.pre_compile_fixes_count || 0);
        const searchMatchCount = freeTextTokens.length > 0 ? countContentMatches(f.content || '', freeTextTokens) : 0;

        return {
          file: f,
          normPath,
          shortName,
          dirPath,
          ext,
          parsed100Pct,
          astErrorCount,
          hasDiff: diffCount > 0,
          diffCount,
          searchMatchCount,
          accuracyPct: dsRow ? dsRow.accuracy_pct : computed.accuracyPct,
          varianceKinds: dsRow ? dsRow.variance_kinds : computed.varianceKinds,
          status: dsRow ? dsRow.status : computed.status,
        };
      });
  }, [vfsFiles, rowByNormPath, fileDiagCounts, diagnosticsByFile, diffCountsByPath, freeTextTokens]);

  const parsed100Count = useMemo(() => allLeaves.filter((l) => l.parsed100Pct).length, [allLeaves]);
  const astErrorFilesCount = useMemo(() => allLeaves.filter((l) => l.astErrorCount > 0).length, [allLeaves]);
  const parsed100AstErrCount = useMemo(
    () => allLeaves.filter((l) => l.parsed100Pct && l.astErrorCount > 0).length,
    [allLeaves]
  );

  const filteredLeaves = useMemo(() => {
    return allLeaves.filter((leaf) => {
      if (scopeFilter === 'parsed_100' && !leaf.parsed100Pct) return false;
      if (scopeFilter === 'ast_errors' && leaf.astErrorCount <= 0) return false;
      if (tokens.length === 0) return true;
      const dsRow = rowByNormPath.get(leaf.normPath.toLowerCase());
      if (dsRow) {
        return matchesAttributeTokens(dsRow, tokens, leaf.file.content || '');
      }
      const hay = `${leaf.normPath} ${leaf.ext} ${leaf.status}`.toLowerCase();
      return tokens.every((t) => hay.includes(t.toLowerCase()) || (leaf.file.content || '').toLowerCase().includes(t.toLowerCase()));
    });
  }, [allLeaves, scopeFilter, tokens, rowByNormPath]);

  const tree = useMemo(() => buildVfsBranchTree(filteredLeaves), [filteredLeaves]);

  const removeToken = (idxToRemove: number) => {
    const next = tokens.filter((_, i) => i !== idxToRemove).join(' ');
    onChangeSearchQuery(next);
  };

  const toggleFolder = (fullPath: string) => {
    setCollapsedFolders((prev) => {
      const next = new Set(prev);
      if (next.has(fullPath)) next.delete(fullPath);
      else next.add(fullPath);
      return next;
    });
  };

  const normSelected = normalizeRelPath(selectedFilePath);

  const renderLeafRow = (leaf: VfsBranchFileLeaf) => {
    const isSelected = leaf.normPath === normSelected;
    const sizeBytes = leaf.file.actual_size ?? leaf.file.expected_size ?? leaf.file.size ?? (leaf.file.content?.length || 0);
    const linesCount = leaf.file.actual_lines || (leaf.file.content ? leaf.file.content.split('\n').length : 0);

    return (
      <div
        key={leaf.normPath}
        role="button"
        tabIndex={0}
        className={`vfs-branch-file-row ${isSelected ? 'active' : ''} ${leaf.parsed100Pct ? 'is-parsed-100' : 'is-partial-parse'}`}
        data-testid="vfs-branch-file"
        data-vfs-tree-path={leaf.normPath}
        data-parsed-100={leaf.parsed100Pct ? 'true' : 'false'}
        data-ast-errors={leaf.astErrorCount}
        onClick={() => onSelectFile(leaf.file, { searchTerm: freeTextTokens[0] || '' })}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            onSelectFile(leaf.file, { searchTerm: freeTextTokens[0] || '' });
          }
        }}
        title={[
          leaf.normPath,
          `Parse Status: ${leaf.parsed100Pct ? '100% Parsed ✔' : `Partial (${leaf.accuracyPct}% · Δ: ${leaf.varianceKinds.join(', ') || 'mismatch'})`}`,
          `Selected-File AST Errors: ${leaf.astErrorCount}`,
          `Lines: ${linesCount} · Size: ${formatBytesCompact(sizeBytes)}`,
        ].join('\n')}
      >
        <div className="vfs-branch-file-left">
          {renderLeafIcon(leaf.shortName, leaf.ext)}
          <span className="vfs-branch-file-name">{leaf.shortName}</span>
        </div>

        <div className="vfs-branch-file-right">
          {leaf.searchMatchCount > 0 && (
            <span className="vfs-match-pill" data-testid="vfs-match-pill" title={`${leaf.searchMatchCount} search match(es) in file`}>
              {leaf.searchMatchCount}×
            </span>
          )}
          {leaf.hasDiff && (
            <button
              type="button"
              className="vfs-diff-chip"
              data-testid="vfs-diff-chip"
              onClick={(e) => {
                e.stopPropagation();
                onSelectFile(leaf.file, { openDiff: true, searchTerm: freeTextTokens[0] || '' });
              }}
              title={`${leaf.diffCount} OCR auto-fix diff(s) — click to open Monaco Diff View`}
            >
              Diff
            </button>
          )}
          {leaf.astErrorCount > 0 ? (
            <span className="vfs-ast-pill err" data-testid="vfs-file-ast-pill" title={`${leaf.astErrorCount} AST parsing error(s) strictly in ${leaf.shortName}`}>
              <XCircle size={9} />
              <span>{leaf.astErrorCount}</span>
            </span>
          ) : leaf.parsed100Pct ? (
            <span className="vfs-ast-pill ok" title="100% parsed from bundle markdown & 0 AST errors">
              <CheckCircle2 size={10} />
            </span>
          ) : null}
          <span className="vfs-leaf-metrics">
            {linesCount}L {formatBytesCompact(sizeBytes, { ultra: true })}
          </span>
        </div>
      </div>
    );
  };

  const renderFolder = (node: VfsBranchFolderNode): React.ReactNode => {
    const isExpanded = tokens.length > 0 || !collapsedFolders.has(node.fullPath);
    return (
      <div
        key={node.fullPath}
        className={`vfs-branch-folder-group depth-${Math.min(node.depth, 6)}`}
        data-testid="vfs-branch-folder"
        data-folder-path={node.fullPath}
        data-expanded={isExpanded ? 'true' : 'false'}
      >
        <button
          type="button"
          className="vfs-branch-folder-row"
          onClick={() => toggleFolder(node.fullPath)}
          title={`${node.fullPath}/ (${node.totalFiles} files · ${node.parsed100Count} parsed 100%${node.totalAstErrors > 0 ? ` · ${node.totalAstErrors} AST errors` : ''})`}
        >
          <span className="vfs-folder-chev">
            {isExpanded ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
          </span>
          {isExpanded ? (
            <FolderOpen size={13} color="#38bdf8" style={{ flexShrink: 0 }} />
          ) : (
            <Folder size={13} color="#0284c7" style={{ flexShrink: 0 }} />
          )}
          <span className="vfs-branch-folder-name">{node.name}</span>
          {node.totalAstErrors > 0 && (
            <span className="vfs-folder-ast-count" title={`${node.totalAstErrors} AST error(s) inside ${node.name}/`}>
              {node.totalAstErrors}!
            </span>
          )}
          <span className="vfs-branch-folder-count">{node.totalFiles}</span>
        </button>

        {isExpanded && (
          <div className="vfs-branch-folder-children">
            {node.folders.map((sub) => renderFolder(sub))}
            {node.files.map((leaf) => renderLeafRow(leaf))}
          </div>
        )}
      </div>
    );
  };

  return (
    <aside className="vfs-branch-sidebar" data-testid="vfs-branch-hierarchy-tree">
      {/* Header matching Image 2 ("VFS Branch Hierarchy") */}
      <div className="vfs-branch-header">
        <div className="vfs-branch-title-group">
          <GitBranch size={13} color="#38bdf8" style={{ flexShrink: 0 }} />
          <span className="vfs-branch-title">VFS Branch Hierarchy</span>
        </div>
        <div className="vfs-branch-header-actions">
          <button
            type="button"
            className="vfs-mini-icon-btn"
            data-testid="run-precompile-check-btn"
            onClick={onRunPreFix}
            disabled={isRunningPreFix}
            title="Re-parse bundle markdown into VFS, run OCR pre-compile fixes & AST check"
          >
            {isRunningPreFix ? <RotateCw size={11} className="spin" /> : <Play size={11} />}
          </button>
          {onCollapseTree && (
            <button
              type="button"
              className="vfs-mini-icon-btn"
              onClick={onCollapseTree}
              title="Hide VFS Branch Hierarchy sidebar"
              aria-label="Hide VFS tree"
            >
              <X size={11} />
            </button>
          )}
        </div>
      </div>

      {/* Scope Filter Bar: 100% Parsed (isolate true AST errors!) | All VFS | AST Errors */}
      <div className="vfs-scope-pills" data-testid="vfs-scope-filter-bar" role="group" aria-label="VFS file scope filter">
        <button
          type="button"
          className={`vfs-scope-pill ${scopeFilter === 'parsed_100' ? 'active emerald' : ''}`}
          data-testid="vfs-filter-100pct-btn"
          onClick={() => onChangeScopeFilter('parsed_100')}
          title={`Show ONLY files successfully parsed 100% from bundle markdown (${parsed100Count}/${allLeaves.length}) to isolate true AST parsing errors (${parsed100AstErrCount} with AST errs)`}
        >
          <CheckCircle2 size={10} />
          <span>100% Parsed ({parsed100Count})</span>
        </button>
        <button
          type="button"
          className={`vfs-scope-pill ${scopeFilter === 'all' ? 'active' : ''}`}
          data-testid="vfs-filter-all-btn"
          onClick={() => onChangeScopeFilter('all')}
          title={`Show all ${allLeaves.length} hydrated VFS files`}
        >
          <span>All ({allLeaves.length})</span>
        </button>
        <button
          type="button"
          className={`vfs-scope-pill ${scopeFilter === 'ast_errors' ? 'active danger' : ''}`}
          data-testid="vfs-filter-ast-err-btn"
          onClick={() => onChangeScopeFilter('ast_errors')}
          title={`Show only files with AST parsing diagnostics (${astErrorFilesCount})`}
        >
          <span>AST ({astErrorFilesCount})</span>
        </button>
      </div>

      {/* Removable Search / Attribute Filter Chips matching Image 2 (`find ×`) */}
      {tokens.length > 0 && (
        <div className="vfs-search-chips-row" data-testid="vfs-search-chips-row">
          {tokens.map((tok, idx) => (
            <span key={`${tok}_${idx}`} className="vfs-search-chip">
              <span>{tok}</span>
              <button type="button" onClick={() => removeToken(idx)} aria-label={`Remove filter ${tok}`}>
                <X size={9} />
              </button>
            </span>
          ))}
        </div>
      )}

      {/* Search Bar supporting free text + hydration attributes (ext:, dir:, status:, ast>0, var:size) */}
      <div className="vfs-branch-search-wrap">
        <Search size={12} className="vfs-branch-search-icon" />
        <input
          type="text"
          className="vfs-branch-search-input"
          data-testid="vfs-branch-search-input"
          value={searchQuery}
          onChange={(e) => onChangeSearchQuery(e.target.value)}
          placeholder="Search text or attr (ext:.tsx, ast>0)..."
          aria-label="Search VFS Branch Hierarchy"
        />
        {searchQuery && (
          <button
            type="button"
            className="vfs-branch-search-clear"
            onClick={() => onChangeSearchQuery('')}
            title="Clear search"
          >
            <X size={11} />
          </button>
        )}
      </div>

      {/* Recursive VFS Branch Tree Body */}
      <div className="vfs-branch-scroll pane-scrollable-with-buffer" data-testid="vfs-branch-scroll">
        {isLoading && allLeaves.length === 0 ? (
          <div className="vfs-branch-empty">Hydrating VFS from bundle markdown...</div>
        ) : filteredLeaves.length === 0 ? (
          <div className="vfs-branch-empty">
            {allLeaves.length === 0 ? (
              <>
                <p>No VFS files hydrated yet.</p>
                <button
                  type="button"
                  className="btn btn-sm btn-primary"
                  onClick={onRunPreFix}
                  disabled={isRunningPreFix}
                >
                  <Sparkles size={11} />
                  <span>Extract VFS from Markdown</span>
                </button>
              </>
            ) : (
              <>
                <p>
                  No files match{' '}
                  {scopeFilter === 'parsed_100' ? '100% Parsed' : scopeFilter === 'ast_errors' ? 'AST Errors' : 'filter'}
                  {searchQuery ? ` "${searchQuery}"` : ''}.
                </p>
                {scopeFilter !== 'all' && (
                  <button
                    type="button"
                    className="vfs-scope-pill active"
                    onClick={() => onChangeScopeFilter('all')}
                  >
                    Show All ({allLeaves.length})
                  </button>
                )}
              </>
            )}
          </div>
        ) : (
          <>
            {tree.rootFolders.map((folder) => renderFolder(folder))}
            {tree.rootFiles.map((leaf) => renderLeafRow(leaf))}
          </>
        )}
      </div>
    </aside>
  );
};
