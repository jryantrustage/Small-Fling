import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Braces,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Code2,
  Database,
  File,
  FileCode2,
  FileText,
  Folder,
  FolderOpen,
  GitBranch,
  Loader2,
  RefreshCw,
  RotateCcw,
  Save,
  Search,
  Settings,
  ShieldCheck,
  Table2,
  Upload,
  X,
} from 'lucide-react';
import { api } from '../../utils/apiClient';
import { formatBytesCompact } from '../../utils/formatters';
import { MonacoSandboxEditor } from '../analyzer/MonacoSandboxEditor';
import type { VfsFileEntry } from '../analyzer/analyzerHelpers';

export interface PlatformSandboxFileIndexItem {
  platform_project_id: string;
  normalized_path: string;
  dir_path: string;
  file_name: string;
  ext: string;
  lines: number;
  bytes: number;
  chars: number;
  is_100pct_confirmed: boolean;
  last_change_status: string;
  auto_skipped: boolean;
  confirmed_at?: string | null;
  content_sha256: string;
  part_number?: number | null;
  start_line?: number | null;
  end_line?: number | null;
  has_content: boolean;
  source_kind: string;
  sandbox_dirty: boolean;
  sandbox_path: string;
  sandbox_rel_path: string;
}

interface SandboxFileContentResponse {
  platform_project_id: string;
  display_name: string;
  normalized_path: string;
  file_name: string;
  dir_path: string;
  ext: string;
  sandbox_path: string;
  sandbox_rel_path: string;
  has_content: boolean;
  source: 'sandbox' | 'sandbox_edited' | 'master' | 'unconfirmed_master' | 'vfs_draft' | 'missing';
  is_100pct_confirmed: boolean;
  has_diff: boolean;
  content: string;
  master_content: string;
  lines: number;
  bytes: number;
  chars: number;
  content_sha256: string;
  confirmed_at?: string | null;
}

interface VfsFolderTreeNode {
  name: string;
  fullPath: string;
  folders: VfsFolderTreeNode[];
  files: PlatformSandboxFileIndexItem[];
  totalFiles: number;
  confirmedFiles: number;
}

export interface PlatformMasterVfsMonacoViewProps {
  platformId: string;
  platformDisplayName: string;
  selectedFilePath: string | null;
  onSelectFilePath: (normalizedPath: string) => void;
  onSwitchToTable?: () => void;
  onMasterPromoted?: () => void;
  refreshSignal?: number;
}

const JSON_EXTS = new Set(['.json', '.jsonc']);
const DB_EXTS = new Set(['.sql', '.ddl', '.db', '.sqlite', '.prisma']);
const CONFIG_EXTS = new Set(['.yaml', '.yml', '.xml', '.toml', '.ini', '.env', '.config', '.csproj']);
const CODE_EXTS = new Set([
  '.ts', '.tsx', '.js', '.jsx', '.mjs', '.cjs', '.py', '.java', '.kt', '.cs', '.go', '.rs', '.css', '.scss', '.html', '.sh', '.ps1',
]);

function renderFileIcon(name: string, ext?: string) {
  const low = (name || '').toLowerCase();
  const norm = (ext || (low.includes('.') ? `.${low.split('.').pop()}` : '')).toLowerCase();
  const dot = norm.startsWith('.') ? norm : norm ? `.${norm}` : '';
  if (JSON_EXTS.has(dot)) return <Braces size={12} color="#34d399" style={{ flexShrink: 0 }} />;
  if (DB_EXTS.has(dot)) return <Database size={12} color="#eab308" style={{ flexShrink: 0 }} />;
  if (CONFIG_EXTS.has(dot)) return <Settings size={12} color="#f59e0b" style={{ flexShrink: 0 }} />;
  if (CODE_EXTS.has(dot)) return <FileCode2 size={12} color="#38bdf8" style={{ flexShrink: 0 }} />;
  if (dot === '.md' || dot === '.txt') return <FileText size={12} color="#a78bfa" style={{ flexShrink: 0 }} />;
  return <File size={12} color="#94a3b8" style={{ flexShrink: 0 }} />;
}

function buildDirectoryTree(files: PlatformSandboxFileIndexItem[]): VfsFolderTreeNode {
  const root: VfsFolderTreeNode = {
    name: '',
    fullPath: '',
    folders: [],
    files: [],
    totalFiles: 0,
    confirmedFiles: 0,
  };

  const folderMap = new Map<string, VfsFolderTreeNode>();
  folderMap.set('', root);

  const ensureFolder = (dirPath: string): VfsFolderTreeNode => {
    if (!dirPath || dirPath === '.') return root;
    const existing = folderMap.get(dirPath);
    if (existing) return existing;
    const segments = dirPath.split('/').filter(Boolean);
    let curPath = '';
    let parent = root;
    for (const seg of segments) {
      curPath = curPath ? `${curPath}/${seg}` : seg;
      let node = folderMap.get(curPath);
      if (!node) {
        node = {
          name: seg,
          fullPath: curPath,
          folders: [],
          files: [],
          totalFiles: 0,
          confirmedFiles: 0,
        };
        folderMap.set(curPath, node);
        parent.folders.push(node);
      }
      parent = node;
    }
    return parent;
  };

  for (const f of files) {
    const dir = f.normalized_path.includes('/')
      ? f.normalized_path.slice(0, f.normalized_path.lastIndexOf('/'))
      : '';
    const folder = ensureFolder(dir);
    folder.files.push(f);
  }

  const finalize = (node: VfsFolderTreeNode): { total: number; confirmed: number } => {
    node.folders.sort((a, b) => a.name.localeCompare(b.name));
    node.files.sort((a, b) => a.file_name.localeCompare(b.file_name));
    let total = node.files.length;
    let confirmed = node.files.filter((x) => x.is_100pct_confirmed).length;
    for (const sub of node.folders) {
      const subCounts = finalize(sub);
      total += subCounts.total;
      confirmed += subCounts.confirmed;
    }
    node.totalFiles = total;
    node.confirmedFiles = confirmed;
    return { total, confirmed };
  };

  finalize(root);
  return root;
}

export const PlatformMasterVfsMonacoView: React.FC<PlatformMasterVfsMonacoViewProps> = ({
  platformId,
  platformDisplayName,
  selectedFilePath,
  onSelectFilePath,
  onSwitchToTable,
  onMasterPromoted,
  refreshSignal = 0,
}) => {
  const [sandboxRel, setSandboxRel] = useState(`_sandbox/${platformId}`);
  const [sandboxDir, setSandboxDir] = useState('');
  const [vfsItems, setVfsItems] = useState<PlatformSandboxFileIndexItem[]>([]);
  const [isMaterializing, setIsMaterializing] = useState(false);

  const [treeSearch, setTreeSearch] = useState('');
  const [treeScope, setTreeScope] = useState<'all' | 'confirmed' | 'awaiting'>('all');
  const [collapsedDirs, setCollapsedDirs] = useState<Set<string>>(() => new Set());

  const [filePayload, setFilePayload] = useState<SandboxFileContentResponse | null>(null);
  const [editorContent, setEditorContent] = useState('');
  const [isLoadingContent, setIsLoadingContent] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [diffMode, setDiffMode] = useState(false);
  const [cursorLine, setCursorLine] = useState(1);
  const [statusMsg, setStatusMsg] = useState<{ kind: 'success' | 'error' | 'info'; text: string } | null>(null);

  const isDirty = Boolean(filePayload && filePayload.has_content && editorContent !== filePayload.content);

  const materializeSandbox = useCallback(
    async (forceOverwrite = false) => {
      if (!platformId) return;
      setIsMaterializing(true);
      try {
        const res = await api(`/api/platform/projects/${encodeURIComponent(platformId)}/sandbox/materialize`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ force_overwrite: forceOverwrite, include_vfs_drafts: true }),
        });
        if (!res.ok) return;
        const data = await res.json();
        setSandboxRel(data.sandbox_rel || `_sandbox/${platformId}`);
        setSandboxDir(data.sandbox_dir || '');
        const items: PlatformSandboxFileIndexItem[] = Array.isArray(data.files) ? data.files : [];
        setVfsItems(items);
        if (forceOverwrite) {
          setStatusMsg({
            kind: 'success',
            text: `Re-synced ${data.materialized_count?.toLocaleString() || 0} files into ${data.sandbox_rel || `_sandbox/${platformId}`}.`,
          });
        }
        // Auto-select first file with content when current selection doesn't exist in this platform
        if (items.length > 0) {
          const hasCurrent =
            selectedFilePath &&
            items.some((x) => x.normalized_path.toLowerCase() === selectedFilePath.toLowerCase());
          if (!hasCurrent) {
            const firstBest =
              items.find((x) => x.is_100pct_confirmed && x.has_content) ||
              items.find((x) => x.has_content) ||
              items[0];
            if (firstBest) {
              onSelectFilePath(firstBest.normalized_path);
            }
          }
        }
      } finally {
        setIsMaterializing(false);
      }
    },
    [platformId, selectedFilePath, onSelectFilePath]
  );

  useEffect(() => {
    setStatusMsg(null);
    setDiffMode(false);
    void materializeSandbox(false);
  }, [platformId, refreshSignal]); // eslint-disable-line react-hooks/exhaustive-deps

  const loadFileIntoMonaco = useCallback(
    async (normPath: string, resetFromMaster = false) => {
      if (!platformId || !normPath) {
        setFilePayload(null);
        setEditorContent('');
        return;
      }
      setIsLoadingContent(true);
      try {
        const qs = new URLSearchParams({ normalized_path: normPath });
        if (resetFromMaster) qs.set('reset_from_master', 'true');
        const res = await api(
          `/api/platform/projects/${encodeURIComponent(platformId)}/files/content?${qs.toString()}`
        );
        if (!res.ok) {
          setFilePayload(null);
          setEditorContent('');
          return;
        }
        const data: SandboxFileContentResponse = await res.json();
        setFilePayload(data);
        setEditorContent(data.content || '');
        setCursorLine(1);
        if (resetFromMaster) {
          setStatusMsg({ kind: 'info', text: `Restored ${data.normalized_path} in ${sandboxRel} from Master copy.` });
        }
      } finally {
        setIsLoadingContent(false);
      }
    },
    [platformId, sandboxRel]
  );

  useEffect(() => {
    if (selectedFilePath) {
      void loadFileIntoMonaco(selectedFilePath, false);
    } else {
      setFilePayload(null);
      setEditorContent('');
    }
  }, [platformId, selectedFilePath, loadFileIntoMonaco]);

  const handleSaveToSandbox = useCallback(
    async (overrideContent?: string, promoteToMaster = false) => {
      if (!filePayload) return;
      const contentToWrite = overrideContent !== undefined ? overrideContent : editorContent;
      setIsSaving(true);
      setStatusMsg(null);
      try {
        const res = await api(`/api/platform/projects/${encodeURIComponent(platformId)}/files/content`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            normalized_path: filePayload.normalized_path,
            content: contentToWrite,
            promote_to_master: promoteToMaster,
          }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          setStatusMsg({ kind: 'error', text: data.detail || `Failed to save ${filePayload.normalized_path}.` });
          return;
        }
        setFilePayload((prev) =>
          prev
            ? {
                ...prev,
                content: contentToWrite,
                master_content: promoteToMaster ? contentToWrite : prev.master_content,
                has_content: true,
                has_diff: Boolean(data.has_diff),
                is_100pct_confirmed: Boolean(data.is_100pct_confirmed),
                source: promoteToMaster ? 'master' : data.has_diff ? 'sandbox_edited' : 'sandbox',
                lines: Number(data.lines ?? prev.lines),
                bytes: Number(data.bytes ?? prev.bytes),
                chars: Number(data.chars ?? prev.chars),
                content_sha256: String(data.content_sha256 || prev.content_sha256),
              }
            : prev
        );
        setVfsItems((prev) =>
          prev.map((item) =>
            item.normalized_path === filePayload.normalized_path
              ? {
                  ...item,
                  has_content: true,
                  sandbox_dirty: Boolean(data.has_diff),
                  is_100pct_confirmed: Boolean(data.is_100pct_confirmed),
                  lines: Number(data.lines ?? item.lines),
                  bytes: Number(data.bytes ?? item.bytes),
                  chars: Number(data.chars ?? item.chars),
                }
              : item
          )
        );
        setStatusMsg({
          kind: 'success',
          text: promoteToMaster
            ? `Saved to ${data.sandbox_rel_path} and promoted as 100% Confirmed Master.`
            : `Saved ${filePayload.normalized_path} to ${data.sandbox_rel_path}.`,
        });
        if (promoteToMaster && onMasterPromoted) {
          onMasterPromoted();
        }
      } finally {
        setIsSaving(false);
      }
    },
    [filePayload, editorContent, platformId, onMasterPromoted]
  );

  const filteredVfsItems = useMemo(() => {
    const q = treeSearch.trim().toLowerCase();
    return vfsItems.filter((item) => {
      if (treeScope === 'confirmed' && !item.is_100pct_confirmed) return false;
      if (treeScope === 'awaiting' && item.is_100pct_confirmed) return false;
      if (!q) return true;
      return (
        item.normalized_path.toLowerCase().includes(q) ||
        item.ext.toLowerCase().includes(q) ||
        item.last_change_status.toLowerCase().includes(q)
      );
    });
  }, [vfsItems, treeSearch, treeScope]);

  const vfsTreeRoot = useMemo(() => buildDirectoryTree(filteredVfsItems), [filteredVfsItems]);

  const toggleDir = useCallback((dirPath: string) => {
    setCollapsedDirs((prev) => {
      const next = new Set(prev);
      if (next.has(dirPath)) next.delete(dirPath);
      else next.add(dirPath);
      return next;
    });
  }, []);

  // Adapt selected file payload to `MonacoSandboxEditor`'s `VfsFileEntry` shape
  const monacoActiveFile: VfsFileEntry | null = useMemo(() => {
    if (!filePayload || !filePayload.has_content) return null;
    return {
      path: filePayload.sandbox_rel_path,
      normalized_path: filePayload.sandbox_rel_path,
      short_name: filePayload.file_name,
      ext: filePayload.ext,
      content: editorContent,
      expected_lines: filePayload.lines,
      actual_lines: filePayload.lines,
      expected_size: filePayload.bytes,
      actual_size: filePayload.bytes,
      expected_chars: filePayload.chars,
      actual_chars: filePayload.chars,
      all_metrics_match: filePayload.is_100pct_confirmed,
      markers_paired: filePayload.is_100pct_confirmed,
      tag_status: filePayload.is_100pct_confirmed ? 'master_reused' : filePayload.source,
      start_md_line: 0,
      end_md_line: 0,
      source_frame_ids: [],
    };
  }, [filePayload, editorContent]);

  const confirmedCount = useMemo(() => vfsItems.filter((x) => x.is_100pct_confirmed).length, [vfsItems]);
  const awaitingCount = vfsItems.length - confirmedCount;

  const renderFolder = (folder: VfsFolderTreeNode, depth: number): React.ReactNode => {
    const isCollapsed = !treeSearch.trim() && collapsedDirs.has(folder.fullPath);
    return (
      <div key={folder.fullPath || '__root__'} className="pm-vfs-folder-block">
        {folder.fullPath && (
          <button
            type="button"
            className="pm-vfs-folder-row"
            style={{ paddingLeft: `${8 + depth * 12}px` }}
            onClick={() => toggleDir(folder.fullPath)}
          >
            {isCollapsed ? <ChevronRight size={11} color="#64748b" /> : <ChevronDown size={11} color="#64748b" />}
            {isCollapsed ? <Folder size={12} color="#38bdf8" /> : <FolderOpen size={12} color="#38bdf8" />}
            <span className="pm-vfs-folder-name">{folder.name}</span>
            <span className="pm-vfs-folder-cnt">
              {folder.confirmedFiles}/{folder.totalFiles}
            </span>
          </button>
        )}

        {!isCollapsed && (
          <>
            {folder.folders.map((sub) => renderFolder(sub, folder.fullPath ? depth + 1 : depth))}
            {folder.files.map((item) => {
              const isSelected =
                Boolean(selectedFilePath) &&
                item.normalized_path.toLowerCase() === selectedFilePath!.toLowerCase();
              return (
                <button
                  key={item.normalized_path}
                  type="button"
                  className={`pm-vfs-file-row ${isSelected ? 'is-selected' : ''} ${
                    item.is_100pct_confirmed ? 'is-confirmed' : 'is-unconfirmed'
                  }`}
                  data-testid="pm-vfs-file-item"
                  data-normalized-path={item.normalized_path}
                  style={{ paddingLeft: `${12 + (folder.fullPath ? depth + 1 : depth) * 12}px` }}
                  onClick={() => onSelectFilePath(item.normalized_path)}
                  title={`${item.sandbox_rel_path}\n${item.lines.toLocaleString()} L · ${formatBytesCompact(item.bytes)} · ${
                    item.is_100pct_confirmed ? '100% Confirmed Master' : item.last_change_status
                  }`}
                >
                  {renderFileIcon(item.file_name, item.ext)}
                  <span className="pm-vfs-file-name">{item.file_name}</span>
                  <span className="pm-vfs-file-meta">
                    {item.sandbox_dirty && <span className="pm-vfs-dirty-dot" title="Edited in _sandbox" />}
                    {item.is_100pct_confirmed ? (
                      <CheckCircle2 size={10} color="#34d399" />
                    ) : (
                      <span className="pm-vfs-await-dot" title="Unconfirmed / Awaiting capture" />
                    )}
                    <span>{item.lines > 0 ? `${item.lines}L` : ''}</span>
                  </span>
                </button>
              );
            })}
          </>
        )}
      </div>
    );
  };

  return (
    <div className="pm-vfs-monaco-workbench" data-testid="platform-vfs-monaco-view">
      {/* LEFT SUB-PANE: _sandbox VFS Tree */}
      <div className="pm-vfs-tree-pane" data-testid="platform-vfs-tree">
        <div className="pm-vfs-tree-header">
          <div className="pm-vfs-tree-title" title={sandboxDir || sandboxRel}>
            <GitBranch size={12} color="#38bdf8" />
            <span>{sandboxRel}</span>
          </div>
          <button
            type="button"
            className="pm-tree-action-btn"
            disabled={isMaterializing}
            onClick={() => { void materializeSandbox(true); }}
            title={`Force re-sync all confirmed Master files into ${sandboxRel}`}
          >
            <RefreshCw size={10} className={isMaterializing ? 'spin' : ''} />
            <span>Sync</span>
          </button>
        </div>

        <div className="pm-vfs-search-wrap">
          <Search size={11} color="#64748b" />
          <input
            type="text"
            className="pm-vfs-search-input"
            data-testid="pm-vfs-search-input"
            value={treeSearch}
            onChange={(e) => setTreeSearch(e.target.value)}
            placeholder="Filter VFS files..."
          />
          {treeSearch && (
            <button type="button" className="pm-search-clear" onClick={() => setTreeSearch('')} aria-label="Clear VFS search">
              <X size={10} />
            </button>
          )}
        </div>

        <div className="pm-vfs-scope-bar">
          <button
            type="button"
            className={`pm-tree-filter-pill ${treeScope === 'all' ? 'active' : ''}`}
            onClick={() => setTreeScope('all')}
          >
            All ({vfsItems.length})
          </button>
          <button
            type="button"
            className={`pm-tree-filter-pill ${treeScope === 'confirmed' ? 'active' : ''}`}
            onClick={() => setTreeScope('confirmed')}
          >
            100% ✔ ({confirmedCount})
          </button>
          <button
            type="button"
            className={`pm-tree-filter-pill ${treeScope === 'awaiting' ? 'active' : ''}`}
            onClick={() => setTreeScope('awaiting')}
          >
            Pending ({awaitingCount})
          </button>
        </div>

        <div className="pm-vfs-tree-scroll">
          {isMaterializing && vfsItems.length === 0 ? (
            <div className="pm-vfs-empty">
              <Loader2 size={15} className="spin" color="#38bdf8" />
              <span>Materializing {sandboxRel}…</span>
            </div>
          ) : filteredVfsItems.length === 0 ? (
            <div className="pm-vfs-empty">
              <span>No files in {platformDisplayName} match filter.</span>
            </div>
          ) : (
            renderFolder(vfsTreeRoot, 0)
          )}
        </div>
      </div>

      {/* RIGHT SUB-PANE: Selected File in Monaco (_sandbox) */}
      <div className="pm-vfs-editor-pane" data-testid="platform-monaco-pane">
        <div className="pm-vfs-editor-bar">
          <div className="pm-vfs-editor-crumb">
            <Code2 size={12} color="#2dd4bf" />
            <span className="pm-vfs-sandbox-pill" title={filePayload?.sandbox_path || sandboxDir}>
              {filePayload?.sandbox_rel_path || `${sandboxRel}/${selectedFilePath || ''}`}
            </span>
            {filePayload && (
              <span
                className={`pm-vfs-source-badge src-${filePayload.source}`}
                data-testid="pm-monaco-source-badge"
              >
                {filePayload.source === 'master' && (
                  <>
                    <ShieldCheck size={10} />
                    <span>MASTER 100% ✔</span>
                  </>
                )}
                {filePayload.source === 'sandbox_edited' && <span>_SANDBOX EDITED</span>}
                {filePayload.source === 'sandbox' && <span>_SANDBOX</span>}
                {filePayload.source === 'vfs_draft' && <span>DRAFT VFS</span>}
                {filePayload.source === 'unconfirmed_master' && <span>UNCONFIRMED</span>}
                {filePayload.source === 'missing' && <span>AWAITING CAPTURE</span>}
              </span>
            )}
            {filePayload?.has_content && (
              <span className="pm-vfs-metric-chip">
                {filePayload.lines.toLocaleString()}L · {formatBytesCompact(filePayload.bytes)} · Ln {cursorLine}
              </span>
            )}
          </div>

          <div className="pm-vfs-editor-actions">
            {filePayload?.has_content && (
              <>
                <button
                  type="button"
                  className="pm-tree-action-btn discover"
                  data-testid="pm-monaco-save-btn"
                  disabled={isSaving || !isDirty}
                  onClick={() => { void handleSaveToSandbox(editorContent, false); }}
                  title="Save edits to _sandbox file (Ctrl+S)"
                >
                  {isSaving ? <Loader2 size={10} className="spin" /> : <Save size={10} />}
                  <span>Save _sandbox</span>
                </button>
                {(isDirty || filePayload.has_diff) && filePayload.is_100pct_confirmed && (
                  <button
                    type="button"
                    className="pm-tree-action-btn"
                    disabled={isSaving}
                    onClick={() => { void loadFileIntoMonaco(filePayload.normalized_path, true); }}
                    title="Reset _sandbox file back to the 100% Confirmed Master copy"
                  >
                    <RotateCcw size={10} />
                    <span>Reset</span>
                  </button>
                )}
                {(isDirty || filePayload.has_diff || !filePayload.is_100pct_confirmed) && (
                  <button
                    type="button"
                    className="pm-tree-action-btn"
                    data-testid="pm-monaco-promote-btn"
                    disabled={isSaving}
                    onClick={() => { void handleSaveToSandbox(editorContent, true); }}
                    title="Save _sandbox file and promote it into Platform Master Store (100% confirmed)"
                  >
                    <Upload size={10} />
                    <span>Promote</span>
                  </button>
                )}
              </>
            )}
            {onSwitchToTable && (
              <button
                type="button"
                className="pm-tree-action-btn"
                onClick={onSwitchToTable}
                title="Switch back to Ad-Hoc Query & Table View"
              >
                <Table2 size={10} />
                <span>Table</span>
              </button>
            )}
          </div>
        </div>

        {statusMsg && (
          <div className={`pm-feedback-banner ${statusMsg.kind === 'error' ? 'error' : 'success'}`}>
            <span>{statusMsg.text}</span>
            <button type="button" className="pm-feedback-close" onClick={() => setStatusMsg(null)}>
              <X size={11} />
            </button>
          </div>
        )}

        <div className="pm-vfs-monaco-host">
          {isLoadingContent ? (
            <div className="pm-empty-state">
              <Loader2 size={18} className="spin" color="#38bdf8" />
              <span>Loading {selectedFilePath} into Monaco…</span>
            </div>
          ) : filePayload && !filePayload.has_content ? (
            <div className="pm-empty-state" data-testid="pm-monaco-awaiting-capture">
              <FileCode2 size={24} color="#f59e0b" />
              <div>
                <strong>{filePayload.normalized_path} — Awaiting Source Capture</strong>
                <p>
                  This file is indexed from <code>_map.md</code> ({filePayload.lines.toLocaleString()} lines ·{' '}
                  {formatBytesCompact(filePayload.bytes)}), but no verified or draft source content is stored yet.
                </p>
                <button
                  type="button"
                  className="pm-tree-action-btn discover"
                  style={{ marginTop: 8 }}
                  onClick={() => {
                    void handleSaveToSandbox(`// Scratch file created in ${filePayload.sandbox_rel_path}\n`, false);
                  }}
                >
                  <Code2 size={11} />
                  <span>Create Scratch File in _sandbox</span>
                </button>
              </div>
            </div>
          ) : monacoActiveFile ? (
            <MonacoSandboxEditor
              activeFile={monacoActiveFile}
              content={editorContent}
              rawContent={filePayload?.master_content || editorContent}
              isDirty={isDirty}
              isSaving={isSaving}
              focusedFileLine={cursorLine}
              syncScrollToken={0}
              activePartNumber={1}
              resolvedGutterLine={0}
              resolvedBundleLine={0}
              resolvedFrameId=""
              activeFileLineMap={{}}
              selectedFileDiagnostics={[]}
              parsed100Pct={Boolean(filePayload?.is_100pct_confirmed)}
              varianceKinds={[]}
              diffMode={diffMode}
              onToggleDiffMode={setDiffMode}
              onChangeContent={setEditorContent}
              onCursorLineChange={setCursorLine}
              onSave={(override) => { void handleSaveToSandbox(override, false); }}
            />
          ) : (
            <div className="pm-empty-state">
              <Code2 size={22} color="#64748b" />
              <div>
                <strong>Select a file from {sandboxRel}</strong>
                <p>Pick any file in the VFS tree on the left (or click a row in the Ad-Hoc Query Table) to open it in Monaco.</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
