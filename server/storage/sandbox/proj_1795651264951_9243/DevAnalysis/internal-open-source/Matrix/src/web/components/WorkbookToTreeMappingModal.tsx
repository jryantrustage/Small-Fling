import React, {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import {
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  Download,
  FileSpreadsheet,
  FileText,
  Folder,
  FolderOpen,
  GitBranch,
  Link2,
  Search,
  Sparkles,
  Table2,
  Trash2,
  Unlink,
  X,
} from 'lucide-react';
import {
  createDefaultSampleDirectoryTreePayload,
  createDefaultSampleWorkbookPayload,
  indexDirectoryTree,
  normalizeDirectoryTreePayload,
  normalizeWorkbookPayload,
  type DirectoryTreeCsvFileNode,
  type DirectoryTreeFolderNode,
  type DirectoryTreeIndex,
  type DirectoryTreeJsonNode,
  type IndexedCsvRowEntry,
  type NormalizedWorkbookPayload,
  type NormalizedWorkbookRow,
  type RowMappingLink,
  type SvgBezierConnectionRenderModel,
  type WorkbookJsonPayload,
  type WorkbookToDirectoryMapperConfig,
  type WorkbookToDirectoryMapperOutputPayload,
} from '../types/workbookTreeMapping.types.js';
import {
  buildMapperOutputPayload,
  resolveTargetVisualAnchor,
  useWorkbookTreeMappingReducer,
} from '../hooks/useWorkbookTreeMappingReducer.js';

export interface WorkbookToTreeMappingModalProps {
  nodeId: string;
  label?: string;
  workbookPayload?: WorkbookJsonPayload | Record<string, any> | null;
  directoryTreePayload?: DirectoryTreeJsonNode | Record<string, any> | null;
  initialConfig?: WorkbookToDirectoryMapperConfig & Record<string, unknown>;
  onClose: () => void;
  onSave?: (
    nodeId: string,
    config: Record<string, unknown>,
    outputPayload: WorkbookToDirectoryMapperOutputPayload
  ) => void | Promise<void>;
}

type ModalSurfaceTab = 'mapper' | 'correlated' | 'devops-markdown';

function computeCubicBezierPath(x1: number, y1: number, x2: number, y2: number): string {
  const dx = Math.max(60, Math.abs(x2 - x1) * 0.48);
  const cx1 = x1 + dx;
  const cx2 = x2 - dx;
  return `M ${x1} ${y1} C ${cx1} ${y1}, ${cx2} ${y2}, ${x2} ${y2}`;
}

export const WorkbookToTreeMappingModal: React.FC<WorkbookToTreeMappingModalProps> = ({
  nodeId,
  label = 'Workbook to Directory Tree 1:N Mapper',
  workbookPayload: propWorkbookPayload,
  directoryTreePayload: propDirectoryTreePayload,
  initialConfig = {},
  onClose,
  onSave,
}) => {
  const [surfaceTab, setSurfaceTab] = useState<ModalSurfaceTab>('mapper');
  const [fetchedWorkbookRaw, setFetchedWorkbookRaw] = useState<unknown>(null);
  const [fetchedDirectoryRaw, setFetchedDirectoryRaw] = useState<unknown>(null);
  const [upstreamStatus, setUpstreamStatus] = useState<{
    workbookSourceName: string | null;
    directorySourceName: string | null;
    usingSampleWorkbook: boolean;
    usingSampleDirectory: boolean;
    loading: boolean;
  }>({
    workbookSourceName: null,
    directorySourceName: null,
    usingSampleWorkbook: false,
    usingSampleDirectory: false,
    loading: false,
  });

  const [saving, setSaving] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [copiedMarkdown, setCopiedMarkdown] = useState(false);

  // Fetch upstream connected node outputs if not explicitly passed via props
  useEffect(() => {
    if (propWorkbookPayload && propDirectoryTreePayload) return;
    let cancelled = false;
    setUpstreamStatus((prev) => ({ ...prev, loading: true }));

    const loadContext = async () => {
      try {
        const res = await fetch(`/api/nodes/${encodeURIComponent(nodeId)}/context`);
        if (!res.ok) throw new Error('Context unavailable');
        const body = await res.json();
        if (cancelled) return;

        let foundWb: unknown = null;
        let wbSource: string | null = null;
        let foundDir: unknown = null;
        let dirSource: string | null = null;

        for (const input of body.inputs ?? []) {
          const data = input?.artifact?.data;
          const port = input?.edge?.targetPort;
          const srcNode = input?.edge?.source ?? 'upstream';
          if (!data || typeof data !== 'object') continue;

          if (
            port === 'workbook' ||
            'worksheets' in (data as Record<string, unknown>) ||
            'sheets' in (data as Record<string, unknown>)
          ) {
            foundWb = data;
            wbSource = srcNode;
          } else if (
            port === 'directoryTree' ||
            'structure' in (data as Record<string, unknown>) ||
            (data as Record<string, unknown>).type === 'folder' ||
            (data as Record<string, unknown>).type === 'csv_file'
          ) {
            foundDir = data;
            dirSource = srcNode;
          }
        }

        // Also check /api/qualiframe/mapping-options as fallback if SQLite tables are populated
        if (!foundWb || !foundDir) {
          try {
            const qfRes = await fetch('/api/qualiframe/mapping-options');
            if (qfRes.ok) {
              const qfBody = await qfRes.json();
              if (!foundWb && Array.isArray(qfBody?.scenarios) && qfBody.scenarios.length > 0) {
                foundWb = {
                  sourceFile: 'Workbook Scenarios (SQLite)',
                  sheets: [
                    {
                      sheetName: 'Test Scenarios',
                      primaryKeyColumn: 'scenario_text',
                      headers: ['product', 'channel', 'state', 'age_range', 'scenario_text'],
                      rows: qfBody.scenarios.map((s: Record<string, any>) => ({
                        rowId: `${s.worksheet_name || 'Test Scenarios'}::R${s.source_row}`,
                        sourceRow: s.source_row,
                        product: s.product,
                        channel: s.channel,
                        state: s.state,
                        age_range: s.age_range,
                        scenario_text: s.scenario_text,
                      })),
                    },
                  ],
                };
                wbSource = 'SQLite Workbook Cache';
              }
            }
          } catch {
            // ignore
          }
        }

        if (!cancelled) {
          setFetchedWorkbookRaw(foundWb);
          setFetchedDirectoryRaw(foundDir);
          setUpstreamStatus({
            workbookSourceName: wbSource,
            directorySourceName: dirSource,
            usingSampleWorkbook: !propWorkbookPayload && !foundWb,
            usingSampleDirectory: !propDirectoryTreePayload && !foundDir,
            loading: false,
          });
        }
      } catch {
        if (!cancelled) {
          setUpstreamStatus({
            workbookSourceName: null,
            directorySourceName: null,
            usingSampleWorkbook: !propWorkbookPayload,
            usingSampleDirectory: !propDirectoryTreePayload,
            loading: false,
          });
        }
      }
    };

    void loadContext();
    return () => {
      cancelled = true;
    };
  }, [nodeId, propWorkbookPayload, propDirectoryTreePayload]);

  const effectiveWorkbookRaw = useMemo(
    () => propWorkbookPayload ?? fetchedWorkbookRaw ?? createDefaultSampleWorkbookPayload(),
    [propWorkbookPayload, fetchedWorkbookRaw]
  );

  const effectiveDirectoryRaw = useMemo(
    () => propDirectoryTreePayload ?? fetchedDirectoryRaw ?? createDefaultSampleDirectoryTreePayload(),
    [propDirectoryTreePayload, fetchedDirectoryRaw]
  );

  const workbook: NormalizedWorkbookPayload = useMemo(
    () => normalizeWorkbookPayload(effectiveWorkbookRaw),
    [effectiveWorkbookRaw]
  );

  const treeIndex: DirectoryTreeIndex = useMemo(() => {
    const normalizedRoot = normalizeDirectoryTreePayload(effectiveDirectoryRaw);
    return indexDirectoryTree(normalizedRoot);
  }, [effectiveDirectoryRaw]);

  const initialLinks = useMemo<RowMappingLink[]>(() => {
    if (Array.isArray(initialConfig.links)) return initialConfig.links;
    return [];
  }, [initialConfig.links]);

  const {
    state,
    actions,
    metrics,
    correlatedDataset,
    flatJoinedRows,
    enrichedLinks,
    azureDevOpsWikiMarkdown,
  } = useWorkbookTreeMappingReducer({
    workbook,
    treeIndex,
    initialLinks,
    initialSheet: typeof initialConfig.activeSheet === 'string' ? initialConfig.activeSheet : undefined,
    initialExpandedNodeIds: Array.isArray(initialConfig.expandedNodeIds)
      ? initialConfig.expandedNodeIds
      : undefined,
  });

  // Active sheet object
  const activeSheetObj = useMemo(
    () =>
      workbook.sheets.find((s) => s.sheetName === state.activeSheet) ??
      workbook.sheets[0] ?? { sheetName: 'Sheet1', headers: [], rows: [] },
    [workbook.sheets, state.activeSheet]
  );

  // Links indexed by sourceRowId and targetRowId for fast O(1) badge counts & highlights
  const linksBySourceRowId = useMemo(() => {
    const map = new Map<string, RowMappingLink[]>();
    for (const link of state.links) {
      const list = map.get(link.sourceRowId) ?? [];
      list.push(link);
      map.set(link.sourceRowId, list);
    }
    return map;
  }, [state.links]);

  const linksByTargetRowId = useMemo(() => {
    const map = new Map<string, RowMappingLink[]>();
    for (const link of state.links) {
      const list = map.get(link.targetRowId) ?? [];
      list.push(link);
      map.set(link.targetRowId, list);
    }
    return map;
  }, [state.links]);

  const linksCountByNodeId = useMemo(() => {
    const counts = new Map<string, number>();
    for (const link of state.links) {
      const rowEntry = treeIndex.rowsById.get(link.targetRowId);
      if (!rowEntry) continue;
      for (const ancestorId of rowEntry.ancestorNodeIds) {
        counts.set(ancestorId, (counts.get(ancestorId) ?? 0) + 1);
      }
    }
    return counts;
  }, [state.links, treeIndex]);

  // Filtered Left Pane Workbook Rows
  const filteredWorkbookRows = useMemo(() => {
    const query = state.workbookSearch.trim().toLowerCase();
    const colFilter = state.workbookColumnFilter;
    const mapFilter = state.workbookMappingFilter;

    return activeSheetObj.rows.filter((row) => {
      const rowLinks = linksBySourceRowId.get(row.rowId) ?? [];
      if (mapFilter === 'mapped' && rowLinks.length === 0) return false;
      if (mapFilter === 'unmapped' && rowLinks.length > 0) return false;
      if (!query) return true;
      if (colFilter && colFilter !== 'all') {
        const val = String(row.cells[colFilter] ?? '').toLowerCase();
        return val.includes(query);
      }
      const haystack = `${row.rowId} ${row.summaryText} ${Object.values(row.cells)
        .map((v) => String(v ?? ''))
        .join(' ')}`.toLowerCase();
      return haystack.includes(query);
    });
  }, [
    activeSheetObj.rows,
    state.workbookSearch,
    state.workbookColumnFilter,
    state.workbookMappingFilter,
    linksBySourceRowId,
  ]);

  // Set of expanded tree node IDs
  const expandedSet = useMemo(() => new Set(state.expandedNodeIds), [state.expandedNodeIds]);

  // Filter visibility for Right Pane Directory Tree nodes
  const matchingTreeNodeIds = useMemo(() => {
    const query = state.treeSearch.trim().toLowerCase();
    const mapFilter = state.treeMappingFilter;
    if (!query && mapFilter === 'all') return null; // null means all nodes match

    const visibleIds = new Set<string>([treeIndex.root.id]);

    for (const file of treeIndex.allFiles) {
      const fileMatchesText =
        !query ||
        file.name.toLowerCase().includes(query) ||
        file.path.toLowerCase().includes(query);

      let anyRowVisible = false;
      for (const row of file.rows) {
        const rowLinks = linksByTargetRowId.get(row.rowId) ?? [];
        const mapMatches =
          mapFilter === 'all' ||
          (mapFilter === 'mapped' && rowLinks.length > 0) ||
          (mapFilter === 'unmapped' && rowLinks.length === 0);
        if (!mapMatches) continue;

        const rowMatchesText =
          fileMatchesText ||
          row.summaryText.toLowerCase().includes(query) ||
          Object.values(row.row).some((v) =>
            String(v ?? '')
              .toLowerCase()
              .includes(query)
          );

        if (rowMatchesText) {
          anyRowVisible = true;
          visibleIds.add(row.rowId);
        }
      }

      if (anyRowVisible) {
        visibleIds.add(file.id);
        for (const ancId of file.ancestorFolderIds) {
          visibleIds.add(ancId);
        }
      }
    }

    return visibleIds;
  }, [state.treeSearch, state.treeMappingFilter, treeIndex, linksByTargetRowId]);

  // Highlighted source/target sets when a link is hovered or selected
  const inspectedLink = useMemo(() => {
    const id = state.hoveredLinkId ?? state.selectedLinkId;
    if (!id) return null;
    return state.links.find((l) => l.id === id) ?? null;
  }, [state.hoveredLinkId, state.selectedLinkId, state.links]);

  //
  // DOM Port Registration & Scroll/Resize-Synced SVG Bezier Calculation
  //

  const workspaceContainerRef = useRef<HTMLDivElement | null>(null);
  const leftScrollRef = useRef<HTMLDivElement | null>(null);
  const rightScrollRef = useRef<HTMLDivElement | null>(null);

  const sourcePortRefs = useRef<Map<string, HTMLElement>>(new Map());
  const targetPortRefs = useRef<Map<string, HTMLElement>>(new Map());
  const rafRef = useRef<number | null>(null);

  const [svgConnections, setSvgConnections] = useState<SvgBezierConnectionRenderModel[]>([]);

  const registerSourcePort = useCallback((rowId: string, el: HTMLElement | null) => {
    if (el) sourcePortRefs.current.set(rowId, el);
    else sourcePortRefs.current.delete(rowId);
  }, []);

  const registerTargetPort = useCallback((nodeOrRowId: string, el: HTMLElement | null) => {
    if (el) targetPortRefs.current.set(nodeOrRowId, el);
    else targetPortRefs.current.delete(nodeOrRowId);
  }, []);

  const recomputeBezierCoordinates = useCallback(() => {
    const container = workspaceContainerRef.current;
    if (!container) return;
    const containerRect = container.getBoundingClientRect();
    if (containerRect.width === 0 || containerRect.height === 0) return;

    const leftPaneRect = leftScrollRef.current?.getBoundingClientRect();
    const rightPaneRect = rightScrollRef.current?.getBoundingClientRect();

    const activeSheetLinks = state.links.filter(
      (link) => link.sourceSheet === activeSheetObj.sheetName
    );

    const models: SvgBezierConnectionRenderModel[] = [];

    for (const link of activeSheetLinks) {
      const sourceEl = sourcePortRefs.current.get(link.sourceRowId);
      if (!sourceEl) continue;

      const resolvedAnchor = resolveTargetVisualAnchor(
        link.targetRowId,
        treeIndex,
        expandedSet
      );
      if (!resolvedAnchor) continue;

      const targetEl = targetPortRefs.current.get(resolvedAnchor.anchorNodeId);
      if (!targetEl) continue;

      const srcRect = sourceEl.getBoundingClientRect();
      const tgtRect = targetEl.getBoundingClientRect();
      if (srcRect.width === 0 && srcRect.height === 0) continue;
      if (tgtRect.width === 0 && tgtRect.height === 0) continue;

      let x1 = srcRect.left + srcRect.width / 2 - containerRect.left;
      let y1 = srcRect.top + srcRect.height / 2 - containerRect.top;
      let x2 = tgtRect.left + tgtRect.width / 2 - containerRect.left;
      let y2 = tgtRect.top + tgtRect.height / 2 - containerRect.top;

      let isClampedLeft = false;
      let isClampedRight = false;

      if (leftPaneRect) {
        const minY = leftPaneRect.top - containerRect.top + 6;
        const maxY = leftPaneRect.bottom - containerRect.top - 6;
        if (y1 < minY) {
          y1 = minY;
          isClampedLeft = true;
        } else if (y1 > maxY) {
          y1 = maxY;
          isClampedLeft = true;
        }
      }

      if (rightPaneRect) {
        const minY = rightPaneRect.top - containerRect.top + 6;
        const maxY = rightPaneRect.bottom - containerRect.top - 6;
        if (y2 < minY) {
          y2 = minY;
          isClampedRight = true;
        } else if (y2 > maxY) {
          y2 = maxY;
          isClampedRight = true;
        }
      }

      const midX = (x1 + x2) / 2;
      const midY = (y1 + y2) / 2;
      const pathD = computeCubicBezierPath(x1, y1, x2, y2);

      models.push({
        link,
        x1,
        y1,
        x2,
        y2,
        midX,
        midY,
        pathD,
        isCollapsedFallback: resolvedAnchor.isCollapsedFallback,
        collapsedAnchorNodeId: resolvedAnchor.isCollapsedFallback
          ? resolvedAnchor.anchorNodeId
          : undefined,
        collapsedAnchorLabel: resolvedAnchor.label,
        isClampedLeft,
        isClampedRight,
      });
    }

    setSvgConnections(models);
  }, [state.links, activeSheetObj.sheetName, treeIndex, expandedSet]);

  const scheduleMeasure = useCallback(() => {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
    }
    rafRef.current = requestAnimationFrame(() => {
      rafRef.current = null;
      recomputeBezierCoordinates();
    });
  }, [recomputeBezierCoordinates]);

  // Synchronize on layout changes (tree expand/collapse, filter, sheet switch, links change)
  useLayoutEffect(() => {
    if (surfaceTab === 'mapper') {
      scheduleMeasure();
    }
  }, [
    surfaceTab,
    state.links,
    state.expandedNodeIds,
    state.activeSheet,
    state.workbookSearch,
    state.workbookColumnFilter,
    state.workbookMappingFilter,
    state.treeSearch,
    state.treeMappingFilter,
    scheduleMeasure,
  ]);

  // Attach scroll listeners on both panes + ResizeObserver on container and panes
  useEffect(() => {
    const leftEl = leftScrollRef.current;
    const rightEl = rightScrollRef.current;
    const containerEl = workspaceContainerRef.current;

    const onScrollOrResize = () => scheduleMeasure();

    leftEl?.addEventListener('scroll', onScrollOrResize, { passive: true });
    rightEl?.addEventListener('scroll', onScrollOrResize, { passive: true });
    window.addEventListener('resize', onScrollOrResize);

    let observer: ResizeObserver | null = null;
    if (typeof ResizeObserver !== 'undefined') {
      observer = new ResizeObserver(onScrollOrResize);
      if (containerEl) observer.observe(containerEl);
      if (leftEl) observer.observe(leftEl);
      if (rightEl) observer.observe(rightEl);
    }

    return () => {
      leftEl?.removeEventListener('scroll', onScrollOrResize);
      rightEl?.removeEventListener('scroll', onScrollOrResize);
      window.removeEventListener('resize', onScrollOrResize);
      observer?.disconnect();
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
    };
  }, [scheduleMeasure, surfaceTab]);

  // Track mouse movement over the workspace while `activeDragLink` is active
  const handleWorkspaceMouseMove = useCallback(
    (e: React.MouseEvent<HTMLDivElement>) => {
      if (!state.activeDragLink || !workspaceContainerRef.current) return;
      const rect = workspaceContainerRef.current.getBoundingClientRect();
      actions.updateDragPosition({
        currentX: e.clientX - rect.left,
        currentY: e.clientY - rect.top,
      });
    },
    [state.activeDragLink, actions]
  );

  // Escape key cancels active drag link
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && state.activeDragLink) {
        e.stopPropagation();
        actions.cancelLink();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [state.activeDragLink, actions]);

  // Initiate connection from a Left Pane Workbook Row Port
  const handleStartSourceLink = (
    e: React.MouseEvent<HTMLElement>,
    row: NormalizedWorkbookRow
  ) => {
    e.stopPropagation();
    const container = workspaceContainerRef.current;
    if (!container) return;
    const containerRect = container.getBoundingClientRect();
    const portEl = sourcePortRefs.current.get(row.rowId) ?? e.currentTarget;
    const portRect = portEl.getBoundingClientRect();
    const startX = portRect.left + portRect.width / 2 - containerRect.left;
    const startY = portRect.top + portRect.height / 2 - containerRect.top;

    // If clicking the exact same source port that's already active, toggle it off
    if (state.activeDragLink?.sourceRowId === row.rowId) {
      actions.cancelLink();
      return;
    }

    actions.startLink({
      sourceSheet: row.sheetName,
      sourceRowIndex: row.rowIndex,
      sourceRowId: row.rowId,
      sourceKeyColumn: row.keyColumn,
      sourceRowSummary: row.summaryText,
      startX,
      startY,
      currentX: e.clientX - containerRect.left,
      currentY: e.clientY - containerRect.top,
    });
  };

  // Complete connection on a Right Pane Target CSV Row Port
  const handleCompleteTargetLink = (
    e: React.MouseEvent<HTMLElement>,
    rowEntry: IndexedCsvRowEntry
  ) => {
    e.stopPropagation();
    if (!state.activeDragLink) return;
    actions.completeLink({
      targetFileId: rowEntry.fileId,
      targetFilePath: rowEntry.filePath,
      targetFileName: rowEntry.fileName,
      targetCsvRowIndex: rowEntry.csvRowIndex,
      targetRowId: rowEntry.rowId,
      targetKeyColumn: rowEntry.keyColumn,
      targetRowSummary: rowEntry.summaryText,
      // Keep source active if user holds Shift for rapid 1:N multi-linking
      keepSourceActive: e.shiftKey,
    });
  };

  // Save & Close handler: commits mapping config + output payload to backend & parent
  const handleSaveAndClose = async () => {
    setSaving(true);
    setSaveMessage('Saving 1:N mapping configuration...');
    try {
      const outputPayload = buildMapperOutputPayload(
        effectiveWorkbookRaw,
        effectiveDirectoryRaw,
        enrichedLinks
      );

      const nextConfig: Record<string, unknown> = {
        ...initialConfig,
        links: enrichedLinks,
        activeSheet: state.activeSheet,
        expandedNodeIds: state.expandedNodeIds,
        metrics: outputPayload.metrics,
        correlatedDataset: outputPayload.correlatedDataset,
        azureDevOpsWikiMarkdown: outputPayload.azureDevOpsWikiMarkdown,
        updatedAt: new Date().toISOString(),
      };

      try {
        await fetch(`/api/node-configs/${encodeURIComponent(nodeId)}`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(nextConfig),
        });
      } catch {
        // Allow standalone/offline modal usage even if backend endpoint isn't running
      }

      if (onSave) {
        await onSave(nodeId, nextConfig, outputPayload);
      }

      setSaveMessage('Saved!');
      onClose();
    } catch (err) {
      setSaveMessage(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  };

  const handleCopyMarkdown = async () => {
    try {
      await navigator.clipboard.writeText(azureDevOpsWikiMarkdown);
      setCopiedMarkdown(true);
      setTimeout(() => setCopiedMarkdown(false), 2000);
    } catch {
      // ignore clipboard errors
    }
  };

  const handleDownloadMarkdown = () => {
    const blob = new Blob([azureDevOpsWikiMarkdown], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${nodeId}-1-to-n-lineage.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  // Recursive Directory Tree Renderer
  const renderDirectoryNode = (node: DirectoryTreeJsonNode, depth: number): React.ReactNode => {
    if (matchingTreeNodeIds && !matchingTreeNodeIds.has(node.id)) {
      return null;
    }

    const isExpanded = expandedSet.has(node.id);
    const nestedLinkCount = linksCountByNodeId.get(node.id) ?? 0;

    if (node.type === 'folder') {
      const folder = node as DirectoryTreeFolderNode;
      const isInspectedCollapsedTarget =
        !isExpanded &&
        inspectedLink &&
        treeIndex.rowsById.get(inspectedLink.targetRowId)?.ancestorNodeIds.includes(folder.id);

      return (
        <div
          key={folder.id}
          className={`wb-tree-folder-block ${isInspectedCollapsedTarget ? 'is-inspected-target' : ''}`}
          style={{ marginLeft: depth === 0 ? 0 : 14 }}
        >
          <div
            className={`wb-tree-node-header wb-tree-folder-header ${
              !isExpanded && nestedLinkCount > 0 ? 'has-collapsed-links' : ''
            }`}
            onClick={() => actions.toggleTreeNode(folder.id)}
            data-tree-node-id={folder.id}
          >
            {/* Left-aligned Fallback Port for Collapsed Parent Folder */}
            <span
              ref={(el) => registerTargetPort(folder.id, el)}
              className={`wb-port wb-target-fallback-port ${
                !isExpanded && nestedLinkCount > 0 ? 'is-active-fallback' : ''
              }`}
              title={
                !isExpanded && nestedLinkCount > 0
                  ? `Collapsed folder anchor (${nestedLinkCount} linked row(s) inside)`
                  : `Folder anchor: ${folder.path}`
              }
              data-fallback-port-id={folder.id}
            />
            <span className="wb-tree-chevron">
              {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
            </span>
            <span className="wb-tree-icon wb-tree-folder-icon">
              {isExpanded ? <FolderOpen size={15} /> : <Folder size={15} />}
            </span>
            <span className="wb-tree-node-title" title={folder.path}>
              {folder.name}
            </span>
            <span className="wb-tree-node-meta">
              {folder.children.length} item{folder.children.length === 1 ? '' : 's'}
            </span>
            {!isExpanded && nestedLinkCount > 0 && (
              <span
                className="wb-tree-collapsed-pill"
                title="Active 1:N SVG links are anchored to this collapsed folder"
              >
                {nestedLinkCount} linked row{nestedLinkCount === 1 ? '' : 's'} inside
              </span>
            )}
          </div>
          {isExpanded && (
            <div className="wb-tree-folder-children">
              {folder.children.map((child) => renderDirectoryNode(child, depth + 1))}
            </div>
          )}
        </div>
      );
    }

    // CSV File Leaf Node
    const csvNode = node as DirectoryTreeCsvFileNode;
    const fileIndexEntry = treeIndex.filesById.get(csvNode.id);
    const fileRows = fileIndexEntry?.rows ?? [];
    const visibleRows = matchingTreeNodeIds
      ? fileRows.filter((r) => matchingTreeNodeIds.has(r.rowId))
      : fileRows;

    const isInspectedCollapsedFile =
      !isExpanded &&
      inspectedLink &&
      inspectedLink.targetFilePath === csvNode.path;

    return (
      <div
        key={csvNode.id}
        className={`wb-tree-file-block ${isInspectedCollapsedFile ? 'is-inspected-target' : ''}`}
        style={{ marginLeft: depth === 0 ? 0 : 14 }}
      >
        <div
          className={`wb-tree-node-header wb-tree-file-header ${
            !isExpanded && nestedLinkCount > 0 ? 'has-collapsed-links' : ''
          }`}
          onClick={() => actions.toggleTreeNode(csvNode.id)}
          data-tree-node-id={csvNode.id}
        >
          {/* Left-aligned Fallback Port for Collapsed CSV File */}
          <span
            ref={(el) => registerTargetPort(csvNode.id, el)}
            className={`wb-port wb-target-fallback-port ${
              !isExpanded && nestedLinkCount > 0 ? 'is-active-fallback' : ''
            }`}
            title={
              !isExpanded && nestedLinkCount > 0
                ? `Collapsed CSV anchor (${nestedLinkCount} linked row(s) inside)`
                : `CSV File anchor: ${csvNode.path}`
            }
            data-fallback-port-id={csvNode.id}
          />
          <span className="wb-tree-chevron">
            {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          </span>
          <span className="wb-tree-icon wb-tree-csv-icon">
            <FileText size={14} />
          </span>
          <span className="wb-tree-node-title" title={csvNode.path}>
            {csvNode.name}
          </span>
          <span className="wb-tree-node-meta">
            {csvNode.headers.length} cols · {csvNode.rows.length} rows
          </span>
          {!isExpanded && nestedLinkCount > 0 && (
            <span
              className="wb-tree-collapsed-pill"
              title="Active 1:N SVG links are anchored to this collapsed CSV file"
            >
              {nestedLinkCount} linked row{nestedLinkCount === 1 ? '' : 's'} inside
            </span>
          )}
          {isExpanded && nestedLinkCount > 0 && (
            <span className="wb-tree-active-count-badge">{nestedLinkCount} linked</span>
          )}
        </div>

        {isExpanded && (
          <div className="wb-tree-csv-body">
            {csvNode.headers.length > 0 && (
              <div className="wb-tree-csv-headers-bar" title="CSV Column Headers">
                <span className="wb-tree-csv-headers-label">Headers:</span>
                {csvNode.headers.slice(0, 8).map((h) => (
                  <span key={h} className="wb-tree-csv-header-chip">
                    {h}
                  </span>
                ))}
                {csvNode.headers.length > 8 && (
                  <span className="wb-tree-csv-header-chip">+{csvNode.headers.length - 8} more</span>
                )}
              </div>
            )}

            <div className="wb-tree-csv-rows-list">
              {visibleRows.map((rowEntry) => {
                const inboundLinks = linksByTargetRowId.get(rowEntry.rowId) ?? [];
                const isLinked = inboundLinks.length > 0;
                const isHighlighted =
                  inspectedLink?.targetRowId === rowEntry.rowId ||
                  state.activeDragLink?.hoveredTargetRowId === rowEntry.rowId;
                const isConnectCandidate = Boolean(state.activeDragLink);

                return (
                  <div
                    key={rowEntry.rowId}
                    className={`wb-tree-csv-row ${isLinked ? 'is-linked' : ''} ${
                      isHighlighted ? 'is-highlighted' : ''
                    } ${isConnectCandidate ? 'is-connect-candidate' : ''}`}
                    data-target-row-id={rowEntry.rowId}
                    onMouseEnter={() => {
                      if (state.activeDragLink) {
                        actions.updateDragPosition({
                          currentX: state.activeDragLink.currentX,
                          currentY: state.activeDragLink.currentY,
                          hoveredTargetRowId: rowEntry.rowId,
                          hoveredTargetFilePath: rowEntry.filePath,
                        });
                      }
                    }}
                    onMouseLeave={() => {
                      if (state.activeDragLink?.hoveredTargetRowId === rowEntry.rowId) {
                        actions.updateDragPosition({
                          currentX: state.activeDragLink.currentX,
                          currentY: state.activeDragLink.currentY,
                          hoveredTargetRowId: null,
                          hoveredTargetFilePath: null,
                        });
                      }
                    }}
                    onMouseUp={(e) => {
                      if (state.activeDragLink) {
                        handleCompleteTargetLink(e, rowEntry);
                      }
                    }}
                    onClick={(e) => {
                      if (state.activeDragLink) {
                        handleCompleteTargetLink(e, rowEntry);
                      }
                    }}
                  >
                    {/* Left-Aligned Target Connection Port (Anchor) */}
                    <button
                      type="button"
                      ref={(el) => registerTargetPort(rowEntry.rowId, el)}
                      className={`wb-port wb-target-row-port ${isLinked ? 'is-linked' : ''} ${
                        isConnectCandidate ? 'is-ready' : ''
                      }`}
                      title={
                        state.activeDragLink
                          ? `Click or drop to link "${state.activeDragLink.sourceRowId}" → ${rowEntry.fileName} Row #${rowEntry.csvRowIndex + 1}`
                          : `Target CSV Row Anchor (${rowEntry.filePath} #${rowEntry.csvRowIndex + 1})`
                      }
                      aria-label={`Target port for ${rowEntry.fileName} row ${rowEntry.csvRowIndex + 1}`}
                      onClick={(e) => handleCompleteTargetLink(e, rowEntry)}
                      onMouseUp={(e) => handleCompleteTargetLink(e, rowEntry)}
                      data-target-port-id={rowEntry.rowId}
                    />

                    <span className="wb-csv-row-index">R{rowEntry.csvRowIndex + 1}</span>

                    <div className="wb-csv-row-cells">
                      {rowEntry.headers.slice(0, 5).map((col) => {
                        const val = rowEntry.row[col];
                        if (val === undefined || val === null || String(val).trim() === '') {
                          return null;
                        }
                        return (
                          <span key={col} className="wb-csv-cell-pair" title={`${col}: ${String(val)}`}>
                            <small>{col}:</small> <strong>{String(val)}</strong>
                          </span>
                        );
                      })}
                    </div>

                    {isLinked && (
                      <span
                        className="wb-csv-row-linked-badge"
                        title={`Linked from ${inboundLinks.length} workbook row(s)`}
                      >
                        {inboundLinks.length} link{inboundLinks.length === 1 ? '' : 's'}
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    );
  };

  return (
    <div
      className="modal-backdrop wb-tree-modal-backdrop"
      onClick={() => {
        if (state.activeDragLink) {
          actions.cancelLink();
          return;
        }
        onClose();
      }}
      data-testid="workbook-to-tree-mapping-modal"
    >
      <div
        className="modal modal-wide wb-tree-mapping-modal"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Modal Header */}
        <div className="modal-header wb-tree-modal-header">
          <div className="wb-tree-modal-title-group">
            <h3>
              <GitBranch size={17} />
              <span>{label}</span>
            </h3>
            <div className="wb-tree-header-badges">
              <span className="wb-header-badge wb-header-badge-source" title="Upstream Workbook Source">
                <FileSpreadsheet size={12} />
                {workbook.sourceFile.split(/[\\/]/).pop()} ({metrics.totalSheetsLinked}/{metrics.totalSheets} sheets)
              </span>
              <span className="wb-header-badge wb-header-badge-target" title="Upstream Directory CSV Tree">
                <Folder size={12} />
                {treeIndex.root.name} ({metrics.totalCsvFilesTargeted}/{metrics.totalCsvFiles} CSVs)
              </span>
              <span className="wb-header-badge wb-header-badge-links">
                <Link2 size={12} />
                {metrics.totalLinks} 1:N Row Link{metrics.totalLinks === 1 ? '' : 's'}
              </span>
            </div>
          </div>

          <div className="wb-tree-modal-tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={surfaceTab === 'mapper'}
              className={`wb-surface-tab ${surfaceTab === 'mapper' ? 'is-active' : ''}`}
              onClick={() => setSurfaceTab('mapper')}
            >
              <GitBranch size={13} />
              Visual 1:N Mapper
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={surfaceTab === 'correlated'}
              className={`wb-surface-tab ${surfaceTab === 'correlated' ? 'is-active' : ''}`}
              onClick={() => setSurfaceTab('correlated')}
            >
              <Table2 size={13} />
              Correlated Dataset ({correlatedDataset.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={surfaceTab === 'devops-markdown'}
              className={`wb-surface-tab ${surfaceTab === 'devops-markdown' ? 'is-active' : ''}`}
              onClick={() => setSurfaceTab('devops-markdown')}
            >
              <FileText size={13} />
              Azure DevOps Wiki &amp; Mermaid
            </button>
          </div>

          <div className="wb-tree-header-actions">
            <button
              type="button"
              className="btn-secondary wb-action-btn"
              title="Automatically suggest 1:N mappings based on shared Product, State, and Scenario keywords"
              onClick={() => actions.autoSuggestLinks(false)}
            >
              <Sparkles size={13} />
              Auto-Correlate 1:N
            </button>
            <button
              type="button"
              className="btn-secondary wb-action-btn wb-danger-btn"
              disabled={state.links.length === 0}
              title="Clear all 1:N links"
              onClick={() => actions.clearAllLinks()}
            >
              <Trash2 size={13} />
              Clear All
            </button>
            <button
              type="button"
              className="modal-close-btn"
              aria-label="Close modal"
              onClick={onClose}
            >
              <X size={18} />
            </button>
          </div>
        </div>

        {/* Active Drag Instruction Banner */}
        {state.activeDragLink && (
          <div className="wb-active-connect-banner" role="status">
            <span>
              <strong>Connecting 1:N from [{state.activeDragLink.sourceSheet}] Row #{state.activeDragLink.sourceRowIndex + 1}:</strong>{' '}
              Click or drop onto any Target CSV Row port on the right (hold <kbd>Shift</kbd> to link multiple targets in a row, or press <kbd>Esc</kbd> to cancel).
            </span>
            <button type="button" className="btn-secondary" onClick={actions.cancelLink}>
              Cancel Connection
            </button>
          </div>
        )}

        {/* TAB 1: Interactive Split-Pane Mapping Surface + SVG Bezier Overlay */}
        {surfaceTab === 'mapper' && (
          <div
            ref={workspaceContainerRef}
            className={`wb-mapping-workspace ${state.activeDragLink ? 'is-connecting' : ''}`}
            onMouseMove={handleWorkspaceMouseMove}
            onClick={() => {
              if (state.selectedLinkId) actions.setSelectedLink(null);
            }}
          >
            {/* LEFT PANE: Workbook Sheet & Row Explorer (Source - "1" side) */}
            <section className="wb-pane wb-left-pane" aria-label="Workbook Sheet and Row Explorer">
              <div className="wb-pane-header">
                <div className="wb-pane-title-row">
                  <h4>
                    <FileSpreadsheet size={15} />
                    <span>Source Workbook Sheets (&ldquo;1&rdquo; Side)</span>
                  </h4>
                  <span className="wb-pane-subtitle">
                    {activeSheetObj.rows.length} rows · {activeSheetObj.headers.length} columns
                  </span>
                </div>

                {/* Sheet Selector Tabs + Dropdown */}
                <div className="wb-sheet-tabs-bar">
                  <div className="wb-sheet-tabs" role="tablist" aria-label="Workbook Sheets">
                    {workbook.sheets.map((sheet) => {
                      const sheetLinkCount = state.links.filter(
                        (l) => l.sourceSheet === sheet.sheetName
                      ).length;
                      const isActive = sheet.sheetName === activeSheetObj.sheetName;
                      return (
                        <button
                          key={sheet.sheetName}
                          type="button"
                          role="tab"
                          aria-selected={isActive}
                          className={`wb-sheet-tab ${isActive ? 'is-active' : ''}`}
                          onClick={() => actions.setActiveSheet(sheet.sheetName)}
                        >
                          <span>{sheet.sheetName}</span>
                          <span className="wb-sheet-tab-count">{sheet.rows.length}</span>
                          {sheetLinkCount > 0 && (
                            <span className="wb-sheet-tab-linked" title={`${sheetLinkCount} active 1:N links`}>
                              {sheetLinkCount} linked
                            </span>
                          )}
                        </button>
                      );
                    })}
                  </div>
                  {workbook.sheets.length > 1 && (
                    <select
                      aria-label="Select Workbook Sheet"
                      className="wb-sheet-select"
                      value={activeSheetObj.sheetName}
                      onChange={(e) => actions.setActiveSheet(e.target.value)}
                    >
                      {workbook.sheets.map((s) => (
                        <option key={s.sheetName} value={s.sheetName}>
                          {s.sheetName} ({s.rows.length} rows)
                        </option>
                      ))}
                    </select>
                  )}
                </div>

                {/* Search & Column Filter Bar */}
                <div className="wb-pane-filter-bar">
                  <div className="wb-search-input-wrap">
                    <Search size={13} />
                    <input
                      type="text"
                      placeholder="Filter workbook rows by keyword or cell value..."
                      value={state.workbookSearch}
                      onChange={(e) => actions.setWorkbookSearch(e.target.value)}
                      aria-label="Filter workbook rows"
                    />
                    {state.workbookSearch && (
                      <button
                        type="button"
                        className="wb-search-clear"
                        onClick={() => actions.setWorkbookSearch('')}
                        aria-label="Clear workbook search"
                      >
                        ×
                      </button>
                    )}
                  </div>
                  <select
                    aria-label="Filter by Workbook Column"
                    className="wb-column-filter-select"
                    value={state.workbookColumnFilter}
                    onChange={(e) => actions.setWorkbookColumnFilter(e.target.value)}
                  >
                    <option value="all">All Columns</option>
                    {activeSheetObj.headers.map((h) => (
                      <option key={h} value={h}>
                        {h}
                      </option>
                    ))}
                  </select>
                  <div className="wb-filter-pills">
                    {(['all', 'mapped', 'unmapped'] as const).map((mode) => (
                      <button
                        key={mode}
                        type="button"
                        className={`wb-filter-pill ${
                          state.workbookMappingFilter === mode ? 'is-active' : ''
                        }`}
                        onClick={() => actions.setWorkbookMappingFilter(mode)}
                      >
                        {mode === 'all' ? 'All' : mode === 'mapped' ? 'Mapped' : 'Unmapped'}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* Scrollable Workbook Row List */}
              <div ref={leftScrollRef} className="wb-pane-scroll wb-left-scroll">
                {filteredWorkbookRows.length === 0 ? (
                  <div className="wb-pane-empty">
                    No workbook rows match the current filter criteria.
                  </div>
                ) : (
                  filteredWorkbookRows.map((row) => {
                    const outboundLinks = linksBySourceRowId.get(row.rowId) ?? [];
                    const targetCount = outboundLinks.length;
                    const isDraggingFromThis = state.activeDragLink?.sourceRowId === row.rowId;
                    const isHighlighted =
                      isDraggingFromThis || inspectedLink?.sourceRowId === row.rowId;

                    return (
                      <div
                        key={row.rowId}
                        className={`wb-source-row-card ${targetCount > 0 ? 'is-linked' : ''} ${
                          isHighlighted ? 'is-highlighted' : ''
                        } ${isDraggingFromThis ? 'is-active-source' : ''}`}
                        data-source-row-id={row.rowId}
                      >
                        <div className="wb-source-row-main">
                          <div className="wb-source-row-top">
                            <span className="wb-source-row-num" title={`Sheet Row ${row.sourceRowNumber}`}>
                              #{row.rowIndex + 1} <small>(R{row.sourceRowNumber})</small>
                            </span>
                            <span
                              className={`wb-source-link-count-badge ${
                                targetCount > 0 ? 'has-links' : ''
                              }`}
                              title={`This workbook row is linked to ${targetCount} target CSV row(s)`}
                            >
                              1 : {targetCount} target{targetCount === 1 ? '' : 's'}
                            </span>
                          </div>

                          <div className="wb-source-row-cells">
                            {activeSheetObj.headers.map((header) => {
                              const value = row.cells[header];
                              if (value === undefined || value === null || String(value).trim() === '') {
                                return null;
                              }
                              return (
                                <div key={header} className="wb-source-cell-item">
                                  <span className="wb-source-cell-key">{header}:</span>
                                  <span className="wb-source-cell-val">{String(value)}</span>
                                </div>
                              );
                            })}
                          </div>

                          {outboundLinks.length > 0 && (
                            <div className="wb-source-linked-targets-strip">
                              {outboundLinks.map((lnk) => (
                                <span
                                  key={lnk.id}
                                  className={`wb-source-target-chip ${
                                    inspectedLink?.id === lnk.id ? 'is-active' : ''
                                  }`}
                                  onMouseEnter={() => actions.setHoveredLink(lnk.id)}
                                  onMouseLeave={() => actions.setHoveredLink(null)}
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    actions.setSelectedLink(lnk.id);
                                  }}
                                  title={`${lnk.targetFilePath} (Row #${lnk.targetCsvRowIndex + 1})`}
                                >
                                  <span>
                                    {lnk.targetFileName}#R{lnk.targetCsvRowIndex + 1}
                                  </span>
                                  <button
                                    type="button"
                                    aria-label={`Remove link to ${lnk.targetFileName} row ${lnk.targetCsvRowIndex + 1}`}
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      actions.removeLink(lnk.id);
                                    }}
                                  >
                                    ×
                                  </button>
                                </span>
                              ))}
                            </div>
                          )}
                        </div>

                        {/* Right-Aligned Source Connection Port (Anchor) */}
                        <div className="wb-source-port-column">
                          <button
                            type="button"
                            ref={(el) => registerSourcePort(row.rowId, el)}
                            className={`wb-port wb-source-row-port ${
                              targetCount > 0 ? 'is-linked' : ''
                            } ${isDraggingFromThis ? 'is-dragging' : ''}`}
                            title="Drag or click from this Source Port to connect to one or more Target CSV Rows on the right (1:N)"
                            aria-label={`Source connection port for workbook row ${row.rowIndex + 1}`}
                            onMouseDown={(e) => handleStartSourceLink(e, row)}
                            onClick={(e) => {
                              e.stopPropagation();
                              if (!state.activeDragLink) {
                                handleStartSourceLink(e, row);
                              }
                            }}
                            data-source-port-id={row.rowId}
                          >
                            <span className="wb-port-dot" />
                          </button>
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            </section>

            {/* CENTER GUTTER SPACER FOR BEZIER CURVES */}
            <div className="wb-center-bezier-lane" aria-hidden="true">
              <div className="wb-center-lane-pill">1 : N</div>
            </div>

            {/* RIGHT PANE: Self-Describing Directory & CSV Row Tree (Target - "Many" side) */}
            <section className="wb-pane wb-right-pane" aria-label="Directory CSV Hierarchy Tree">
              <div className="wb-pane-header">
                <div className="wb-pane-title-row">
                  <h4>
                    <FolderOpen size={15} />
                    <span>Target Directory &amp; CSV Row Tree (&ldquo;Many&rdquo; Side)</span>
                  </h4>
                  <div className="wb-tree-expand-controls">
                    <button
                      type="button"
                      className="wb-mini-btn"
                      onClick={actions.expandAllNodes}
                      title="Expand all folders and CSV files"
                    >
                      Expand All
                    </button>
                    <button
                      type="button"
                      className="wb-mini-btn"
                      onClick={actions.collapseAllNodes}
                      title="Collapse folders to see parent fallback anchors"
                    >
                      Collapse All
                    </button>
                  </div>
                </div>

                {/* Search & Path Filter */}
                <div className="wb-pane-filter-bar">
                  <div className="wb-search-input-wrap">
                    <Search size={13} />
                    <input
                      type="text"
                      placeholder="Filter directories, CSV files, paths, or row cell content..."
                      value={state.treeSearch}
                      onChange={(e) => actions.setTreeSearch(e.target.value)}
                      aria-label="Filter directory tree and CSV rows"
                    />
                    {state.treeSearch && (
                      <button
                        type="button"
                        className="wb-search-clear"
                        onClick={() => actions.setTreeSearch('')}
                        aria-label="Clear directory tree search"
                      >
                        ×
                      </button>
                    )}
                  </div>
                  <div className="wb-filter-pills">
                    {(['all', 'mapped', 'unmapped'] as const).map((mode) => (
                      <button
                        key={mode}
                        type="button"
                        className={`wb-filter-pill ${
                          state.treeMappingFilter === mode ? 'is-active' : ''
                        }`}
                        onClick={() => actions.setTreeMappingFilter(mode)}
                      >
                        {mode === 'all' ? 'All' : mode === 'mapped' ? 'Linked' : 'Unmapped'}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* Scrollable Collapsible Hierarchy Tree */}
              <div ref={rightScrollRef} className="wb-pane-scroll wb-right-scroll">
                {renderDirectoryNode(treeIndex.root, 0)}
              </div>
            </section>

            {/* SCROLL-SYNCED SVG BEZIER OVERLAY LAYER */}
            <svg
              className="wb-mapping-svg-overlay"
              aria-label="1:N Row Mapping Connections Overlay"
            >
              <defs>
                <linearGradient id="wb-bezier-grad-normal" x1="0%" y1="0%" x2="100%" y2="0%">
                  <stop offset="0%" stopColor="#38bdf8" />
                  <stop offset="100%" stopColor="#10b981" />
                </linearGradient>
                <linearGradient id="wb-bezier-grad-fallback" x1="0%" y1="0%" x2="100%" y2="0%">
                  <stop offset="0%" stopColor="#38bdf8" />
                  <stop offset="100%" stopColor="#f59e0b" />
                </linearGradient>
                <linearGradient id="wb-bezier-grad-active" x1="0%" y1="0%" x2="100%" y2="0%">
                  <stop offset="0%" stopColor="#fbbf24" />
                  <stop offset="100%" stopColor="#f43f5e" />
                </linearGradient>
              </defs>

              {svgConnections.map((conn) => {
                const isHoveredOrSelected =
                  state.hoveredLinkId === conn.link.id || state.selectedLinkId === conn.link.id;
                const strokeUrl = isHoveredOrSelected
                  ? 'url(#wb-bezier-grad-active)'
                  : conn.isCollapsedFallback
                  ? 'url(#wb-bezier-grad-fallback)'
                  : 'url(#wb-bezier-grad-normal)';

                return (
                  <g
                    key={conn.link.id}
                    className={`wb-bezier-group ${
                      isHoveredOrSelected ? 'is-inspected' : ''
                    } ${conn.isCollapsedFallback ? 'is-collapsed-fallback' : ''}`}
                    onMouseEnter={() => actions.setHoveredLink(conn.link.id)}
                    onMouseLeave={() => actions.setHoveredLink(null)}
                    onClick={(e) => {
                      e.stopPropagation();
                      actions.setSelectedLink(
                        state.selectedLinkId === conn.link.id ? null : conn.link.id
                      );
                    }}
                  >
                    {/* Wide invisible hit-target path for effortless hover & click */}
                    <path
                      d={conn.pathD}
                      className="wb-bezier-hit-path"
                      fill="none"
                      stroke="transparent"
                      strokeWidth={16}
                    />
                    {/* Visible Bezier curve */}
                    <path
                      d={conn.pathD}
                      className="wb-bezier-visible-path"
                      fill="none"
                      stroke={strokeUrl}
                      strokeWidth={isHoveredOrSelected ? 3.5 : 2.25}
                      strokeDasharray={conn.isCollapsedFallback ? '6 4' : undefined}
                    />
                    {/* Endpoint dots */}
                    <circle
                      cx={conn.x1}
                      cy={conn.y1}
                      r={isHoveredOrSelected ? 5 : 3.5}
                      fill={isHoveredOrSelected ? '#fbbf24' : '#38bdf8'}
                    />
                    <circle
                      cx={conn.x2}
                      cy={conn.y2}
                      r={isHoveredOrSelected ? 5 : 3.5}
                      fill={
                        isHoveredOrSelected
                          ? '#f43f5e'
                          : conn.isCollapsedFallback
                          ? '#f59e0b'
                          : '#10b981'
                      }
                    />

                    {/* Inline Delete (×) Button & Inspection Badge at Curve Midpoint */}
                    <g
                      className="wb-bezier-midpoint-control"
                      transform={`translate(${conn.midX}, ${conn.midY})`}
                      onClick={(e) => {
                        e.stopPropagation();
                        actions.removeLink(conn.link.id);
                      }}
                    >
                      <title>
                        {`Remove 1:N link: [${conn.link.sourceSheet}] Row #${conn.link.sourceRowIndex + 1} → ${conn.link.targetFileName}#R${conn.link.targetCsvRowIndex + 1}`}
                      </title>
                      <circle
                        r={isHoveredOrSelected ? 11 : 8}
                        className="wb-bezier-delete-circle"
                      />
                      <text
                        textAnchor="middle"
                        dominantBaseline="central"
                        className="wb-bezier-delete-icon"
                      >
                        ×
                      </text>
                    </g>
                  </g>
                );
              })}

              {/* Live Drag Tracking Bezier Preview */}
              {state.activeDragLink && (
                <g className="wb-bezier-drag-preview-group">
                  <path
                    d={computeCubicBezierPath(
                      state.activeDragLink.startX,
                      state.activeDragLink.startY,
                      state.activeDragLink.currentX,
                      state.activeDragLink.currentY
                    )}
                    fill="none"
                    stroke="#38bdf8"
                    strokeWidth={2.5}
                    strokeDasharray="6 4"
                    className="wb-bezier-drag-preview-path"
                  />
                  <circle
                    cx={state.activeDragLink.startX}
                    cy={state.activeDragLink.startY}
                    r={5}
                    fill="#38bdf8"
                  />
                  <circle
                    cx={state.activeDragLink.currentX}
                    cy={state.activeDragLink.currentY}
                    r={5}
                    fill="#10b981"
                  />
                </g>
              )}
            </svg>
          </div>
        )}

        {/* TAB 2: Correlated 1:N Joined Dataset Preview */}
        {surfaceTab === 'correlated' && (
          <div className="modal-body wb-correlated-preview-body">
            <div className="wb-correlated-summary-bar">
              <span>
                <strong>{correlatedDataset.length}</strong> Mapped Workbook Row(s) joined across{' '}
                <strong>{flatJoinedRows.length}</strong> Target CSV Row(s)
              </span>
            </div>
            {flatJoinedRows.length === 0 ? (
              <div className="wb-pane-empty">
                No 1:N mappings created yet. Switch to the <strong>Visual 1:N Mapper</strong> tab and drag from a Workbook row port to one or more CSV rows.
              </div>
            ) : (
              <div className="data-table-scroll wb-correlated-table-scroll">
                <table className="wb-correlated-table">
                  <thead>
                    <tr>
                      <th>Source Sheet</th>
                      <th>Workbook Row</th>
                      <th>Workbook Row Data (1)</th>
                      <th>Target CSV File Path</th>
                      <th>CSV Row #</th>
                      <th>Target CSV Row Data (N)</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {flatJoinedRows.map((joined) => (
                      <tr key={joined.linkId}>
                        <td>
                          <span className="wb-table-badge">{joined.sourceSheet}</span>
                        </td>
                        <td>#{joined.sourceRowIndex + 1}</td>
                        <td>{joined.sourceSummary}</td>
                        <td>
                          <code>{joined.targetFilePath}</code>
                        </td>
                        <td>R{joined.targetCsvRowIndex + 1}</td>
                        <td>{joined.targetSummary}</td>
                        <td>
                          <button
                            type="button"
                            className="wb-mini-btn wb-danger-btn"
                            onClick={() => actions.removeLink(joined.linkId)}
                            title="Remove this 1:N link"
                          >
                            <Unlink size={12} /> Remove
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {/* TAB 3: Azure DevOps Wiki Markdown & Mermaid Lineage Diagram */}
        {surfaceTab === 'devops-markdown' && (
          <div className="modal-body wb-devops-markdown-body">
            <div className="wb-devops-toolbar">
              <div>
                <strong>Azure DevOps Wiki Markdown (Mermaid `graph LR` Subgraph Lineage + Metrics Table)</strong>
              </div>
              <div className="wb-devops-actions">
                <button type="button" className="btn-secondary" onClick={handleCopyMarkdown}>
                  {copiedMarkdown ? <Check size={14} /> : <Copy size={14} />}
                  <span>{copiedMarkdown ? 'Copied to Clipboard' : 'Copy Markdown'}</span>
                </button>
                <button type="button" className="btn-primary" onClick={handleDownloadMarkdown}>
                  <Download size={14} />
                  <span>Download .md</span>
                </button>
              </div>
            </div>
            <textarea
              className="wb-devops-markdown-textarea"
              value={azureDevOpsWikiMarkdown}
              readOnly
              spellCheck={false}
              aria-label="Azure DevOps Wiki Markdown Output"
            />
          </div>
        )}

        {/* Modal Footer */}
        <div className="modal-footer wb-tree-modal-footer">
          <div className="wb-footer-metrics">
            <span>
              Sheets Linked: <strong>{metrics.totalSheetsLinked}/{metrics.totalSheets}</strong>
            </span>
            <span>·</span>
            <span>
              CSV Files Targeted: <strong>{metrics.totalCsvFilesTargeted}/{metrics.totalCsvFiles}</strong>
            </span>
            <span>·</span>
            <span>
              1:N Row Links: <strong>{metrics.totalLinks}</strong>
            </span>
            <span>·</span>
            <span>
              Unmapped Workbook Rows: <strong>{metrics.unmappedWorkbookRows}</strong>
            </span>
            {upstreamStatus.usingSampleWorkbook && (
              <span className="wb-sample-indicator">
                (Previewing with sample/default dataset - connect &amp; run upstream nodes for live pipeline data)
              </span>
            )}
            {saveMessage && <span className="wb-save-status">{saveMessage}</span>}
          </div>

          <div className="wb-footer-buttons">
            <button type="button" className="btn-secondary" onClick={onClose} disabled={saving}>
              Cancel
            </button>
            <button
              type="button"
              className="btn-primary"
              onClick={() => void handleSaveAndClose()}
              disabled={saving}
              data-testid="wb-mapper-save-close-btn"
            >
              {saving ? 'Saving…' : 'Save & Close'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
