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
  Copy.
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
  ],
} from 'lucide-react';
import {
  createDefaultSampleDirectoryTreePayload,
  createDefaultSampleworkbookPayload,
  indexDirectoryTree,
  normalizeDirectoryTreePayload,
  normalizeWorkbookPayload,
  type DirectoryTreeCsvFileNode,
  type DirectoryTreeFolderNode,
  type DirectoryTreeIndex,
  type DirectoryTreeJsonNode,
  type IndexedCsvRowEntry.
  type NormalizedworkbookPayload,
  type NormalizedworkbookRow,
  type RowMappingLink,
  type SvgBezierConnectionRenderModel,
  typeWorkbookJsonPayload,
  type WorkbookToDirectoryMapperConfig,
  type WorkbookToDirectoryMapperOutputPayload,
} from '../types/workbookTreeMapping.types.js';
import {
  buildMapperoutputPayload,
  resolveTargetVisualAnchor,
  useworkbookTreeMappingReducer,
} from '../hooks/useworkbookTreeMappingReducer.js';

export interface WorkbookToTreeMappingModalProps {
  nodeId: string;
  label?: string;
  workbookPayload?: WorkbookJsonPayload I Record<string, any> | null;
  directoryTreePayload?: DirectoryTreeJsonNode I Record<string, any> | null;
  initialConfig?: WorkbookToDirectoryMapperConfig & Record<string, unknown>;
  onClose: () => void;
  onSave?:(
    nodeId: string.
    config: Record<string, unknown>,
    outputPayload: WorkbookToDirectoryMapperOutputPayload
   => void  Promise<void>;
}

type ModalSurfaceTab = 'mapper' | 'correlated' | 'devops-markdown';

function computeCubicBezierPath(x1: number, y1: number, x2: number, y2: number): string {
  const dx = Math.max(60, Math.abs(x2 - x1) * 0.48);
  const cx1 = x1 + dx;
  const cx2 = x2 - dx;
  return `M ${x1} ${y1}  ${cx1} ${y1}, ${cx2} ${y2}, ${x2} ${y2}`;
}

export const WorkbookToTreeMappingModal: React.FC<WorkbookToTreeMappingModalProps> = ({
  nodeId,
  label = 'Workbook to Directory Tree 1:N Mapper',
  workbookPayload: propWorkbookPayload,
  directoryTreePayload: propDirectoryTreePayload,
  initialConfig = {},
  onClose,
  onSave,
=>{
  const [surfaceTab, setSurfaceTab] = usesState<ModalSurfaceTab>('mapper');
  const [fetchedworkbookRaw, setFetchedworkbookRaw] = useState<unknown>(null);
  const [fetchedDirectoryRaw, setFetchedDirectoryRaw] = useState<unknown>(null);
  const [upstreamstatus, setUpstreamStatus] = useState<
    workbookSourceName: string | null;
    directorySourceName: string | null;
    usingSampleworkbook: boolean;
    usingSampleDirectory: boolean;
    loading: boolean;
  }>[{
    workbookSourceName: null,
    directorySourceName: null,
    usingSampleworkbook: false,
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
    setupstreamstatus((prev) => ({ ...prev, loading: true }));

    const loadContext = async () => {
      try {
        const res = await fetch(`/api/nodes/${encodeURIComponent(nodeId)}/context`);
        if (!res.ok) throw new Error('Context unavailable');
        const body = await res.json();
        if (cancelled) return;

        let foundwb: unknown = null;
        let wbsource: string | null = null;
        let foundDir: unknown = null;
        let dirSource: string | null = null;

        for (const input of body.inputs ?? []) {
          const data = input?.artifact?.data;
          const port = input?.edge?.targetPort;
          const srcNode = input?.edge?.source ?? 'upstream';
          if (!data || typeof data !== 'object') continue;

          if(
            port === 'workbook' |l
            'worksheets' in (data as Record<string, unknown>) l
            'sheets' in (data as Record<string, unknown>)
          } {
            foundwb = data;
            wbSource = srcNode;
            else if (
            port === 'directoryTree' |l
            'structure' in (data as Record<string, unknown>) ll
            (data as Record<string, unknown>).type === 'folder'u
            (data as Record<string, unknown>).type === 'csv_file'
          } {
            foundDir = data;
            dirSource = srcNode;
          }
        }

        // Also check /api/qualiframe/mapping-options as fallback if SQLite tables are populated
        if (!foundwb |]!foundDir){
          try {
            const qfRes = await fetch('/api/qualiframe/mapping-options');
            if (qfRes.ok) {
              const qfBody = await qfRes.json();
              if (!foundwb && Array.isArray(qfBody?.scenarios) && qfBody.scenarios.length > 0) {
                foundwb = {
                  sourceFile: 'Workbook Scenarios (SQLite)',
                  sheets: [
                    {
                      sheetName: 'Test Scenarios',
                      primaryKeyColumn: 'scenario_text',
                      headers:['product','channel','state','age_range','scenario_text'],
                      rows: qfBody.scenarios.map((s: Record<string, any>) => ({
                        rowId: '${s.worksheet_name || 'Test Scenarios`}::R${s.source_row}`,
                        sourceRow: s.source_row,
                        product: s.product,
                        channel: s.channel,
                        state: s.state,
                        age_range: s.age_range,
                        scenario_text: s.scenario_text,
                      }}],
                    },
                  ],
                };
                wbSource = 'SQLite Workbook Cache';
              }
            }
           } catch
            // ignore
          }
        }

        if(!cancelled){
          setFetchedworkbookRaw(foundwb);
          setFetchedDirectoryRaw(foundDir);
          setUpstreamstatus({
            workbookSourceName: wbSource,
            directorysourceName:dirSource,
            usingSampleWorkbook:!propworkbookPayload&&!!foundwb,u
            usingSampleDirectory: !propDirectoryTreePayload && !foundDir,
            loading: false,
          });
        }
        catch {
        if(!cancelled){
          setUpstreamstatus({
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
  },[nodeId, propWorkbookPayload, propDirectoryTreePayload]);

  const effectiveworkbookRaw = useMemo(
    () => propWorkbookPayload ?? fetchedworkbookRaw ?? createDefaultSampleworkbookPayload(),
    [propWorkbookPayload, fetchedworkbookRaw]
  ];

  const effectiveDirectoryRaw = useMemo(
    () => propDirectoryTreePayload ?? fetchedDirectoryRaw ?? createDefaultSampleDirectoryTreePayload(),
    [propDirectoryTreePayload, fetchedDirectoryRaw]
  ];

  const workbook: NormalizedworkbookPayload = useMemo(
    () => normalizeWorkbookPayload(effectiveworkbookRaw),
    [effectiveworkbookRaw]
  ];

  const treeIndex: DirectoryTreeIndex = useMemo(() => {
    const normalizedRoot = normalizeDirectoryTreePayload(effectiveDirectoryRaw);
    return indexDirectoryTree(normalizedRoot);
  },[effectiveDirectoryRaw]);

  const initialLinks = useMemo<RowMappingLink[]>(() => {
    if (Array.isArray(initialConfig.links)) return initialConfig.links;
    return [];
  },[initialConfig.links]);

  const {
    state,
    actions,
    metrics,
    correlatedDataset,
    flatJoinedRows,
    enrichedLinks,
    azureDevOpswikiMarkdown,
   = useworkbookTreeMappingReducer({
    workbook,
    treeIndex,
    initialLinks,
    initialsheet: typeof initialConfig.activesSheet === 'string' ? initialConfig.activeSheet : undefined,
    initialExpandedNodeIds: Array.isArray(initialConfig.expandedNodeIds)
      ? initialConfig.expandedNodeIds
      : undefined,
  });

  // Active sheet object
  const activeSheetobj = useMemo(
    [} =>
      workbook.sheets.find((s) => s.sheetName === state.activesSheet) ??
      workbook.sheets[o] ?? { sheetName: 'Sheet1', headers: [], rows: [] }.
    [workbook.sheets,state.activesheet]u
  ];

  // Links indexed by sourceRowId and targetRowId for fast o(1) badge counts & highlights
  const linksBySourceRowId = useMemo(() => {
    const map = new Map<string, RowMappingLink[]>()
    for (const link of state.links) {
      const list = map.get(link.sourceRowId) ?? [];
      list.push(link);
      map.set(link.sourceRowId, list);
    }
    return map;
  },[state.links]);

  const linksByTargetRowId = useMemo(() => {
    const map = new Map<string, RowMappingLink[]>();
    for (const link of state.links) {
      const list = map.get(link.targetRowId) ?? [];
      list.push(link);
      map.set(link.targetRowId, list);
    }
    return map;
  },[state.links]);

  const linksCountByNodeId = useMemo(() => u
    const counts = new Map<string, number>();
    for (const link of state.links) {
      const rowEntry = treeIndex.rowsById.get(link.targetRowId);
      if (!rowEntry) continue;
      for (const ancestorId of rowEntry.ancestorNodeIds) {
        counts.set(ancestorId, (counts.get(ancestorId) ?? 0) + 1);
      }
    }
    return counts;
  },[state.links, treeIndex]);

  // Filtered Left Pane Workbook Rows
  const filteredworkbookRows = useMemo(() => {
    const query = state.workbookSearch.trim().toLowerCase();
    const colFilter = state.workbookColumnFilter;
    const mapFilter = state.workbookMappingFilter;

    return activeSheetobj.rows.filter((row) => {
      const rowLinks = linksBySourceRowId.get(row.rowId) ?? [];
      if (mapFilter === 'mapped' && rowLinks.length === 0) return false;
      if (mapFilter === 'unmapped' && rowLinks.length > 0) return false;
      if (!query) return true;
      if (colFilter && colFilter !== 'all'){
        const val = String(row.cells[colFilter] ?? '').tolowerCase();
        return val.includes(query);
      }
      const haystack = '${row.rowId} ${row.summaryText} ${object.values(row.cells)
        .map((v) => String(v ?? '))
        .join(' ')}.tolowerCase();
      return haystack.includes(query);
    });
  }, [
    activeSheetobj.rows,
    state.workbookSearch,
    state.workbookColumnFilter,
    state.workbookMappingFilter,
    linksBySourceRowId,
  ]};

  // Set of expanded tree node IDs
  const expandedSet = useMemo(() => new Set(state.expandedNodeIds), [state.expandedNodeIds]);

  // Filter visibility for Right Pane Directory Tree nodes
  const matchingTreeNodeIds = useMemo(() => {
    const query = state.treeSearch.trim().toLowerCase();
    const mapFilter = state.treeMappingFilter;
    if (!query && mapFilter === 'all') return null; // null means all nodes match

    const visibleIds = new Set<string>([treeIndex.root.idj);

    for (const file of treeIndex.allFiles) {
      const fileMatchesText =
        !query Il
        file.name.toLowerCase().includes(query) ll
        file.path.toLowerCase().includes(query);

      let anyRowVisible = false;
      for (const row of file.rows) {
        const rowLinks = linksByTargetRowId.get(row.rowId) ?? [];
        const mapMatches =
          mapFilter === 'all' |l
          (mapFilter === 'mapped' && rowLinks.length > 0) ll
          (mapFilter === 'unmapped' && rowLinks.length === 0);
        if (!mapMatches) continue;

        const rowMatchesText =
          fileMatchesText Il
          row.summaryText.toLowerCase().includes(query) l
          Object.values(row.row).some((v) =>
            String(v ?? '')
              .toLowerCase()
              .includes(query)
          };

        if (rowMatchesText){
          anyRowVisible = true;
          visibleIds.add(row.rowId):
        }
      }

      if(anyRowVisible){
        visibleIds.add(file.id);
        for (const ancId of file.ancestorFolderIds) {
          visibleIds.add(ancId);
        }
      }
    }

    return visibleIds;
  }, [state.treeSearch, state.treeMappingFilter, treeIndex, linksByTargetRowIdj);

  // Highlighted source/target sets when a link is hovered or selected
  const inspectedLink = useMemo(() => {
    const id = state.hoveredLinkId ?? state.selectedLinkId;
    if ((!id) return null;
    return state.links.find((l) => l.id === id) ?? null;
  , [state.hoveredLinkId, state.selectedLinkId, state.links]);

  //
  // DoM Port Registration & Scroll/Resize-Synced SvG Bezier Calculation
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
  },[;

  const registerTargetPort = useCallback((nodeOrRowId: string, el: HTMLElement  null) => {
    if (el) targetPortRefs.current.set(nodeOrRowId, el);
    else targetPortRefs.current.delete(nodeOrRowId):
  },[;

  const recomputeBezierCoordinates = useCallback(() => {
    const container = workspaceContainerRef.current;
    if (!container) return;
    const containerRect = container.getBoundingClientRect();
    if (containerRect.width === 0 || containerRect.height === 0) return;

    const leftPaneRect = leftScrollRef.current?.getBoundingClientRect():
    const rightPaneRect = rightScrollRef.current?.getBoundingClientRect();

    const activeSheetLinks = state.links.filter(
      (link) => link.sourceSheet === activeSheetobj.sheetName
    ];

    const models: SvgBezierConnectionRenderModel[] = [];

    for (const link of activeSheetLinks) {
      const sourceEl = sourcePortRefs.current.get(link.sourceRowId);
      if (!sourceEl) continue;

      const resolvedAnchor = resolveTargetVisualAnchor(
        link.targetRowId,
        treeIndex,
        expandedSet
      ];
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

      if (leftPaneRect){
        const minY = leftPaneRect.top - containerRect.top + 6;
        const maxY = leftPaneRect.bottom - containerRect.top - 6;
        if (y1< minY){
          y1 = minY;
          isClampedLeft = true;
        } else if (y1 > maxY){
          y1 = maxY;
          isClampedLeft = true;
        }
      }

      if (rightPaneRect){
        const minY = rightPaneRect.top - containerRect.top + 6;
        const maxY = rightPaneRect.bottom - containerRect.top - 6;
        if (y2 < minY){
          y2 = minY;
          isClampedRight = true;
        } else if (y2 > maxY){
          y2 = maxY;
          isClampedRight = true;
        }
      }

      const midX = (x1 + x2) / 2;
      const midY = (y1 + y2) / 2;
      const pathD = computeCubicBezierPath(x1, y1, x2, y2);

      models.push({
        link,
        X1,
        y1,
        x2,
        y2.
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
  }, [state.links, activeSheetobj.sheetName, treeIndex, expandedSet]);

  const scheduleMeasure = useCallback(() => {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
    }
    rafRef.current = requestAnimationFrame(() => {
      rafRef.current = null;
      recomputeBezierCoordinates();
    });
  },[recomputeBezierCoordinates];

  // Synchronize on layout changes (tree expand/collapse, filter, sheet switch, links change)
  useLayoutEffect(() => {
    if (surfaceTab ==='mapper'){
      scheduleMeasure();
    }
  }, [
    surfaceTab,
    state.links,
    state.expandedNodeIds,
    state.activesheet,
    state.workbookSearch,
    state.workbookColumnFilter,
    state.workbookMappingFilter,
    state.treeSearch,
    state.treeMappingFilter,
    scheduleMeasure,
  ]};

  // Attach scroll listeners on both panes + Resizeobserver on container and panes
  useEffect(() => {
    const leftEl = leftScrollRef.current;
    const rightEl = rightScrollRef.current;
    const containerEl = workspaceContainerRef.current;

    const onScrollorResize = () => scheduleMeasure();

    leftEl?.addEventListener('scroll', onScrollorResize, { passive: true );
    rightEl?.addEventListener('scroll', onScrollorResize, { passive: true });
    window.addEventListener('resize', onScrollorResize);

    let observer: Resizeobserver  null = null;
    if (typeof ResizeObserver !== 'undefined') {
      observer = new ResizeObserver(onScrollorResize);
      if (containerEl) observer.observe(containerEl);
      if (leftEl) observer.observe(leftEl);
      if (rightEl) observer.observe(rightEl);
    }

    return ()=> {
      leftEl?.removeEventListener('scroll', onScrollorResize);
      rightEl?.removeEventListener('scroll', onScrollorResize):
      window.removeEventListener('resize', onScrollorResize):
      observer?.disconnect();
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
    };
  },[scheduleMeasure, surfaceTab]);

  // Track mouse movement over the workspace while 'activeDragLink' is active
  const handleWorkspaceMouseMove = useCallback(
    (e: React.MouseEvent<HTMLDivElement>) => {
      if (!state.activeDragLink || !workspaceContainerRef.current) return;
      const rect = workspaceContainerRef.current.getBoundingclientRect();
      actions.updateDragPosition({
        currentx: e.clientx - rect.left,
        currentY: e.clientY - rect.top,
      });
    },
    [state.activeDragLink, actions]
  ];

  // Escape key cancels active drag link
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && state.activeDraglink) {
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
    row: NormalizedworkbookRow
  ] => {
    e.stopPropagation();
    const container = workspaceContainerRef.current;
    if (!container) return;
    const containerRect = container.getBoundingClientRect();
    const portEl = sourcePortRefs.current.get(row.rowId) ?? e.currentTarget;
    const portRect = portEl.getBoundingClientRect();
    const startx = portRect.left + portRect.width / 2 - containerRect.left;
    const startY = portRect.top + portRect.height / 2 - containerRect.top;

    // If clicking the exact same source port that's already active, toggle it off
    if (state.activeDragLink?.sourceRowId === row.rowId) {
      actions.cancelLink():
      return;
    }

    actions.startLink({
      sourceSheet: row.sheetName,
      sourceRowIndex: row.rowIndex,
      sourceRowId: row.rowId,
      sourceKeyColumn: row.keyColumn,
      sourceRowSummary: row.summaryText,
      startx,
      startY.
      currentX: e.clientx - containerRect.left,
      currentY: e.clientY - containerRect.top,
    });
  };

  // Complete connection on a Right Pane Target Csv Row Port
  const handleCompleteTargetLink = (
    e: React.MouseEvent<HTMLElement>,
    rowEntry: IndexedCsvRowEntry
  ] => {
    e.stopPropagation();
    if (!state.activeDragLink) return;
    actions.completeLink(
      targetFileId: rowEntry.fileId,
      targetFilePath: rowEntry.filePath,
      targetFileName: rowEntry.fileName,
      targetCsvRowIndex: rowEntry.csvRowIndex,
      targetRowId: rowEntry.rowId,
      targetKeyColumn: rowEntry.keyColumn,
      targetRowSummary: rowEntry.summaryText,
      // Keep source active if user holds Shift for rapid 1:N multi-linking
      keepSourceActive: e.shiftKey.
    });
  };

  // Save & Close handler: commits mapping config + output payload to backend & parent
  const handleSaveAndclose = async () => {
    setSaving(true);
    setSaveMessage('Saving 1:N mapping configuration...');
    try {
      const outputPayload = buildMapperoutputPayload(
        effectiveworkbookRaw,
        effectiveDirectoryRaw,
        enrichedLinks
      ];

      const nextConfig: Record<string, unknown> = {
          .initialConfig,
        links: enrichedLinks,
        activeSheet: state.activesheet,
        expandedNodeIds: state.expandedNodeIds,
        metrics: outputPayload.metrics,
        correlatedDataset: outputPayload.correlatedDataset,
        azureDevOpswikiMarkdown: outputPayload.azureDevOpswikiMarkdown,
        updatedAt: new Date().toISOString(),
      };

      try
        await fetch(`/api/node-configs/${encodeURIComponent(nodeId)}`, {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(nextConfig),
        });
       } catch {
        // Allow standalone/offline modal usage even if backend endpoint isn't running
      }

      if (onSave){
        await onSave(nodeId, nextConfig, outputPayload);
      }

      setSaveMessage('Saved!');
      onClose():
    } catch(err){
      setSaveMessage(err instanceof Error ? err.message : String(err));
    → finally {
      setSaving(false):
    }
  };

  const handleCopyMarkdown = async () => {
    try {
      await navigator.clipboard.writeText(azureDevOpswikiMarkdown);
      setCopiedMarkdown(true);
      setTimeout(() => setCopiedMarkdown(false), 2000);
    } catch {
      // ignore clipboard errors
    }
  };

  const handleDownloadMarkdown = () => {
    const blob = new Blob([azureDevopswikiMarkdown], { type: 'text/markdown;charset=utf-8' });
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
    const nestedLinkCount = linksCountByNodeId.get(node.id) ?? O:

    if (node.type === 'folder') {
      const folder = node as DirectoryTreeFolderNode;
      const isInspectedCollapsedTarget =
        !isExpanded &&
        inspectedLink &&
        treeIndex.rowsById.get(inspectedLink.targetRowId)?.ancestorNodeIds.includes(folder.id);

      return(
        <div
          key={folder.id}
          className={'wb-tree-folder-block ${isInspectedCollapsedTarget ? 'is-inspected-target' : ''}'}
          style={{ marginLeft: depth === 0 ? 0 : 14 }}
        >
          <div
            className={'wb-tree-node-header wb-tree-folder-header ${
              !isExpanded && nestedLinkCount > 0 ? 'has-collapsed-links' : --
            }`}
            onClick={() => actions.toggleTreeNode(folder.id)}
            data-tree-node-id={folder.id}
          >
            {/* Left-aligned Fallback Port for Collapsed Parent Folder */}
            <span
              ref={(el) => registerTargetPort(folder.id, el)}
              className={'wb-port wb-target-fallback-port ${
                !isExpanded && nestedLinkCount > 0 ? 'is-active-fallback' : --
              }`}
              title={
                !isExpanded && nestedLinkCount > 0
                  ? `Collapsed folder anchor (${nestedLinkCount} linked row(s) inside)`
                    `Folder anchor: ${folder.path}`
              }
              data-fallback-port-id={folder.id}

            <span className="wb-tree-chevron">
              {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
            </span>
            <span className="wb-tree-icon wb-tree-folder-icon">
              {isExpanded ? <Folder0pen size={15} /> : <Folder size={15} />}
            </span>
            <span className="wb-tree-node-title" title={folder.path}>
              {folder.name}
            </span>
            <span className="wb-tree-node-meta">
              {folder.children.length} item{folder.children.length === 1 ?  : 's'}
            </span>
            {!isExpanded && nestedLinkCount > 0 && (
              <span
                className="wb-tree-collapsed-pill"
                title="Active 1:N SvG links are anchored to this collapsed folder"
              >
                {nestedLinkCount} linked row(nestedLinkCount === 1 ? -- : 's'} inside
              </span>
            }}
          </div>
          {isExpanded &&(
            <div className="wb-tree-folder-children">
              {folder.children.map((child) => renderDirectoryNode(child, depth + 1))}
            </div>
          }}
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

    return(
      <div
        key={csvNode.id}
        className={'wb-tree-file-block ${isInspectedCollapsedFile ? 'is-inspected-target' : ''}'}
        style={ marginLeft: depth === 0 ? o : 14 }n
      >
        <div
          className={'wb-tree-node-header wb-tree-file-header ${
            !isExpanded && nestedLinkCount > 0 ? 'has-collapsed-links' : --
          }`}
          onClick={() => actions.toggleTreeNode(csvNode.id)}
          data-tree-node-id={csvNode.id}
        >
          {/* Left-aligned Fallback Port for Collapsed Csv File */}
          <span
            ref={(el) => registerTargetPort(csvNode.id, el)}
            className={'wb-port wb-target-fallback-port ${
              !isExpanded && nestedLinkCount > 0 ? 'is-active-fallback' : -
            }`}
            title={
              !isExpanded && nestedLinkCount > 0
                ? `Collapsed Csv anchor (${nestedLinkCount} linked row(s) inside)`
                  `csv File anchor: ${csvNode.path}`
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
            {csvNode.headers.length} cols : {csvNode.rows.length} rows
          </span>
          {!isExpanded && nestedLinkCount > 0 && (
            <span
              className="wb-tree-collapsed-pill"
              title="Active 1:N SvG links are anchored to this collapsed Csv file"
            >
              {nestedLinkCount} linked row(nestedLinkCount === 1 ? - : 's'} inside
            </span>
          }}
          {isExpanded && nestedLinkCount > 0 && (
            <span className="wb-tree-active-count-badge">(nestedLinkCount} linked</span>
          }}
        </div>

        {isExpanded &&(
          <div className="wb-tree-csv-body">
            {csvNode.headers.length > 0 && (
              <div className="wb-tree-csv-headers-bar" title="csv Column Headers">
                <span className="wb-tree-csv-headers-label">Headers:</span>
                {csvNode.headers.slice(0, 8).map((h) => (
                  <span key={h} className="wb-tree-csv-header-chip">
                    {h}
                  </span>
                }}}
                {csvNode.headers.length > 8 && (
                  <span className="wb-tree-csv-header-chip">+{csvNode.headers.length - 8} more</span>
                }}
              </div>
            }}

            <div className="wb-tree-csv-rows-list">
              {visibleRows.map((rowEntry) => {
                const inboundLinks = linksByTargetRowId.get(rowEntry.rowId) ?? [];
                const isLinked = inboundLinks.length > O;
                const isHighlighted =
                  inspectedLink?.targetRowId === rowEntry.rowId Il
                  state.activeDragLink?.hoveredTargetRowId === rowEntry.rowId;
                const isConnectCandidate = Boolean(state.activeDragLink);

                return(
                  <div
                    key={rowEntry.rowId}
                    className={'wb-tree-csv-row ${isLinked ? 'is-linked' : ''} ${
                      isHighlighted ? 'is-highlighted' : --
                    } ${isConnectCandidate ? 'is-connect-candidate' : ''}'}
                    data-target-row-id={rowEntry.rowId}
                    onMouseEnter={() => {
                      if (state.activeDragLink) {
                        actions.updateDragPosition({
                          currentx: state.activeDragLink.currentx,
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
                    onMouseUp={(e => {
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
                      ref={(el) => registerTargetPort(rowEntry.rowId, el))
                      className={'wb-port wb-target-row-port ${isLinked ? 'is-linked' : ''} ${
                        isConnectCandidate ? 'is-ready' : --
                      }`}
                      title={
                        state.activeDragLink
                          ? `click or drop to link "${state.activeDragLink.sourceRowId}" → ${rowEntry.fileName} Row #${rowEntry.csvRowIndex + 1}`
                           : `Target CSv Row Anchor (${rowEntry.filePath} #${rowEntry.csvRowIndex + 1})`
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
                        return(
                          <span key={col} className="wb-csv-cell-pair" title={`${col}: ${string(val)}`}>
                            <small>{col}:</small><strong>{string(val)}</strong>
                          </span>
                        );
                      }}}
                    </div>

                    {isLinked &&(
                      <span
                        className="wb-csv-row-linked-badge"
                        title={`Linked from ${inboundLinks.length} workbook row(s)`}
                      >
                        {inboundLinks.length} link{inboundLinks.length === 1 ? -- : 's'}
                      </span>
                    ]}
                   </div>
                };
              }]}
            </div>
          </div>
        }}
       </div>
    );
  };

  return(
    <div
      className="modal-backdrop wb-tree-modal-backdrop"
      onClick={()=> {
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
                {workbook.sourceFile.split(/[l\/j/).pop()} ((metrics.totalsheetsLinked}/{metrics.totalsheets} sheets)
              </span>
              <span className="wb-header-badge wb-header-badge-target" title="Upstream Directory csv Tree">
                <Folder size={12} />
                {treeIndex.root.name} ({metrics.totalCsvFilesTargeted)/(metrics.totalCsvFiles} csVs)
              </span>
              <span className="wb-header-badge wb-header-badge-links">
                <Link2 size={12} />
                {metrics.totallinks} 1:N Row Link(metrics.totalLinks === 1 ? -- : 's'}
              </span>
            </div>
          </div>

          <div className="wb-tree-modal-tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={surfaceTab === 'mapper'}
              className={'wb-surface-tab ${surfaceTab === 'mapper' ? 'is-active' : ''}'}
              onClick={() => setSurfaceTab('mapper')}
            >
              <GitBranch size={13} />
              Visual 1:N Mapper
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={surfaceTab === 'correlated'}
              className={'wb-surface-tab $surfaceTab === 'correlated' ? 'is-active' : ''}'}
              onClick={() => setSurfaceTab('correlated')}
            >
              <Table2 size={13} />
              Correlated Dataset ({correlatedDataset.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={surfaceTab === 'devops-markdown'}
              className={'wb-surface-tab ${surfaceTab === 'devops-markdown' ? 'is-active' : ''}'}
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
              title="clear all 1:N links"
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
              <x size={18} />
            </button>
          </div>
        </div>

        {/* Active Drag Instruction Banner */}
        {state.activeDragLink && (
          <div className="wb-active-connect-banner" role="status">
            <span>
              <strong>Connecting 1:N from [{state.activeDragLink.sourceSheet}] Row #state.activeDragLink.sourceRowIndex + 1}:</strong>{' '}
Click or drop onto any Target Csv Row port on the right (hold <kbd>Shift</kbd> to link multiple targets in a row, or press<kbd>Esc</kbd> to cancel).
            </span>
            <button type="button" className="btn-secondary" onClick={actions.cancelLink}>
              Cancel Connection
            </button>
          </div>
        }}

        {/* TAB 1: Interactive Split-Pane Mapping Surface + SvG Bezier Overlay */}
        {surfaceTab === 'mapper' && (
          <div
            ref={workspaceContainerRef}
            className={'wb-mapping-workspace ${state.activeDragLink ? 'is-connecting' : ''}'}
            onMouseMove={handleWorkspaceMouseMove}
            onClick={()=> {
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
                    {activesSheetobj.rows.length} rows : {activeSheetobj.headers.length} columns
                  </span>
                </div>

                {/* Sheet Selector Tabs + Dropdown */}
                <div className="wb-sheet-tabs-bar">
                  <div className="wb-sheet-tabs" role="tablist" aria-label="Workbook Sheets">
                    {workbook.sheets.map((sheet) => {
                      const sheetLinkCount = state.links.filter(
                        (l) => l.sourceSheet === sheet.sheetName
                      ).length;
                      const isActive = sheet.sheetName === activeSheetobj.sheetName;
                      return(
                        <button
                          key={sheet.sheetName}
                          type="button"
                          role="tab"
                          aria-selected={isActive}
                          className={'wb-sheet-tab ${isActive ? 'is-active' : ''}'}
                          onClick={() => actions.setActiveSheet(sheet.sheetName))
                        >
                          <span>{sheet.sheetName}</span>
                          <span className="wb-sheet-tab-count">{sheet.rows.length}</span>
                          {sheetLinkCount > 0 && (
                            <span className="wb-sheet-tab-linked" title={`${sheetLinkCount} active 1:N links`}>
                              {sheetLinkCount linked
                             </span>
                          }}
                         </button>
                      );
                    }}}
                  </div>
                  {workbook.sheets.length > 1 && (
                    <select
                      aria-label="Select Workbook Sheet"
                      className="wb-sheet-select"
                      value={activeSheetobj.sheetName}
                      onChange={(e) => actions.setActiveSheet(e.target.value))
                    >
                      {workbook.sheets.map((s) => (
                        <option key={s.sheetName} value={s.sheetName}>
                          {s.sheetName} ({s.rows.length) rows)
                        </option>
                      ]}}
                    </select>
                  ]}
                </div>

                {/* Search & Column Filter Bar */}
                <div className="wb-pane-filter-bar">
                  <div className="wb-search-input-wrap">
                    <Search size={13} />
                    <input
                      type="text"
                      placeholder="Filter workbook rows by keyword or cell value..."
                      value={state.workbookSearch}
                      onChange={(e) => actions.setWorkbookSearch(e.target.value))
                      aria-label="Filter workbook rows"
                    />
                    {state.workbookSearch && (
                      <button
                        type="button"
                        className="wb-search-clear"
                        onClick={() => actions.setworkbookSearch('')}
                        aria-label="Clear workbook search"
                      >
                        >
                       </button>
                    ]}
                  </div>
                  <select
                    aria-label="Filter by Workbook Column"
                    className="wb-column-filter-select"
                    value={state.workbookColumnFilter}
                    onChange={(e) => actions.setWorkbookColumnFilter(e.target.value)}
                  >
                    <option value="all">All Columns</option>
                    {activeSheetobj.headers.map((h) => (
                      <option key={h} value={h}>
                        {h}
                      </option>
                    ]}}
                  </select>
                  <div className="wb-filter-pills">
                    {(['all', 'mapped', 'unmapped'] as const).map((mode) => (
                      <button
                        key={mode}
                        type="button"
                        className={'wb-filter-pill ${
                          state.workbookMappingFilter === mode ? 'is-active' : --
                        }`}
                        onClick={() => actions.setworkbookMappingFilter(mode)}
                      >
                        {mode === 'all' ? 'All' : mode === 'mapped' ? 'Mapped' : 'Unmapped'}
                       </button>
                    ]}}
                  </div>
                </div>
              </div>

              {/* Scrollable Workbook Row List */}
              <div ref={leftScrollRef} className="wb-pane-scroll wb-left-scroll">
                {filteredworkbookRows.length === 0 ? (
                  <div className="wb-pane-empty">
                    No workbook rows match the current filter criteria.
                  </div>
                ) : (
                  filteredworkbookRows.map((row) => {
                    const outboundLinks = linksBySourceRowId.get(row.rowId) ?? [];
                    const targetCount = outboundLinks.length;
                    const isDraggingFromThis = state.activeDragLink?.sourceRowId === row.rowId;
                    const isHighlighted =
                      isDraggingFromThis || inspectedLink?.sourceRowId === row.rowId;

                    return(
                      <div
                        key={row.rowId}
                        className={'wb-source-row-card ${targetCount > 0 ? 'is-linked' : ''} ${
                          isHighlighted ? 'is-highlighted' : --
                        } $isDraggingFromThis ? 'is-active-source' : ''}'}
                        data-source-row-id={row.rowId}
                      >
                        <div className="wb-source-row-main">
                          <div className="wb-source-row-top">
                            <span className="wb-source-row-num" title={`Sheet Row ${row.sourceRowNumber}`}>
                              #{row.rowIndex + 1} <small>(R{row.sourceRowNumber})</small>
                            </span>
                            <span
                              className={'wb-source-link-count-badge ${
                                targetCount > 0 ? 'has-links' : --
                              }`}
                              title={`This workbook row is linked to ${targetCount} target csv row(s)`}
                            >
                               1 : {targetCount} target{targetCount === 1 ? -- : 's'}
                            </span>
                          </div>

                          <div className="wb-source-row-cells">
                            {activeSheetobj.headers.map((header) => {
                              const value = row.cells[header];
                              if (value === undefined || value === null l String(value).trim() === '') {
                                 return null;
                              }
                               return(
                                <div key={header} className="wb-source-cell-item">
                                  <span className="wb-source-cell-key">{header}:</span>
                                  <span className="wb-source-cell-val">{String(value)}</span>
                                </div>
                               };
                            }]}
                          </div>

                          {outboundLinks.length > 0 && (
                            <div className="wb-source-linked-targets-strip">
                              {outboundLinks.map((lnk)) => (
                                <span
                                  key={lnk.id}
                                  className={'wb-source-target-chip $
                                    inspectedLink?.id === lnk.id ? 'is-active' : --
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
                                    onClick={(e)=> {
                                       e.stopPropagation();
                                       actions.removeLink(lnk.id);
                                     }}
                                  >
                                     >
                                  </button>
                                </span>

                             </div>
                          }}
                        </div>

                        {/* Right-Aligned Source Connection Port (Anchor) */}
                        <div className="wb-source-port-column">
                          <button
                            type="button"
                             ref={(el) => registerSourcePort(row.rowId, el)}
                            className={'wb-port wb-source-row-port ${
                              targetCount > 0 ? 'is-linked' : '-
                            } ${isDraggingFromThis ? 'is-dragging' : ''}'}
                            title="Drag or click from this Source Port to connect to one or more Target csv Rows on the right (1:N)"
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
                  }}
                }}
              </div>
            </section>

            {/* CENTER GUTTER SPACER FOR BEZIER CURVES */
            <div className="wb-center-bezier-lane" aria-hidden="true">
              <div className="wb-center-lane-pill">1 : N</div>
            </div>

            {/* RIGHT PANE: Self-Describing Directory & CSV Row Tree (Target - "Many" side) */}
            <section className="wb-pane wb-right-pane" aria-label="Directory Csv Hierarchy Tree">
              <div className="wb-pane-header">
                <div className="wb-pane-title-row">
                  <h4>
                    <Folder0pen size={15} />
                    <span>Target Directory &amp; Csv Row Tree (&ldquo;Many&rdquo; Side)</span>
                  </h4>
                  <div className="wb-tree-expand-controls">
                    <button
                      type="button"
                      className="wb-mini-btn"
                      onClick={actions.expandAllNodes}
                      title="Expand all folders and csv files"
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
                      placeholder="Filter directories, csv files, paths, or row cell content..."
                      value={state.treeSearch}
                      onChange={(e) => actions.setTreeSearch(e.target.value))
                      aria-label="Filter directory tree and csv rows"
                    />
                    {state.treeSearch && (
                      <button
                        type="button"
                        className="wb-search-clear"
                        onClick={() => actions.setTreeSearch( ''))
                        aria-label="clear directory tree search"
                      >
                        >
                       </button>
                    ]}
                  </div>
                  <div className="wb-filter-pills">
                    {(['all','mapped','unmapped'] as const).map((mode) => (
                      <button
                        key={mode}
                        type="button"
                        className={'wb-filter-pill $
                          state.treeMappingFilter === mode ? 'is-active' : --
                        }`}
                        onClick={() => actions.setTreeMappingFilter(mode))
                      >
                        {mode === 'all' ? 'All' : mode === 'mapped' ? 'Linked' : 'Unmapped'}
                      </button>
                    ]}}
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
                const isHoveredorSelected =
                  state.hoveredLinkId === conn.link.id || state.selectedLinkId === conn.link.id;
                const strokeUrl = isHoveredorSelected
                  ? 'url(#wb-bezier-grad-active)'
                    conn.isCollapsedFallback
                  ? 'url(#wb-bezier-grad-fallback)'
                   : 'url(#wb-bezier-grad-normal)';

                return(
                  <g
                    key={conn.link.id}
                    className={'wb-bezier-group ${
                      isHoveredorSelected ? 'is-inspected' : --
                    } ${conn.isCollapsedFallback ? 'is-collapsed-fallback' : '}'}
                    onMouseEnter={() => actions.setHoveredLink(conn.link.id)}
                    onMouseLeave={() => actions.setHoveredLink(null)}
                    onClick={(e)=> {
                      e.stopPropagation();
                      actions.setSelectedLink(
                        state.selectedLinkId === conn.link.id ? null : conn.link.id
                      ];
                    }}
                  >
                    {/* wide invisible hit-target path for effortless hover & click */}
                    <path
                      d={conn.pathD}
                      className="wb-bezier-hit-path"
                      fill="none"
                      stroke="transparent"
                      strokewidth={16}
                    />
                    {/* Visible Bezier curve */}
                    <path
                      d={conn.pathD}
                      className="wb-bezier-visible-path"
                      fill="none"
                      stroke={strokeUrl}
                      strokewidth={isHoveredorSelected ? 3.5 : 2.25}
                      strokeDasharray={conn.isCollapsedFallback ? '6 4' : undefined}
                    />
                    {/* Endpoint dots */}
                    <circle
                      cx={conn.x1}
                      cy={conn.y1}
                      r={isHoveredorSelected ? 5 : 3.5}
                      fill={isHoveredorSelected ? '#fbbf24' : '#38bdf8'}
                    />
                    <circle
                      cx={conn.x2}
                      cy={conn.y2}
                      r={isHoveredorSelected ? 5 : 3.5}
                      fill={
                        isHoveredorSelected
                          ?'#f43f5e'
                            conn.isCollapsedFallback
                           ?'#f59e0b'
                            '#10b981*
                      }
                    />

                    {/* Inline Delete (×) Button & Inspection Badge at Curve Midpoint */}

                      className="wb-bezier-midpoint-control"
                      transform={`translate(${conn.midx}, ${conn.midY})`}
                      onClick={(e) => {
                        e.stopPropagation();
                        actions.removeLink(conn.link.id);
                      }}
                    >
                      <title>
{`Remove 1:N link: [${conn.link.sourceSheet} #${conn.link.sourceRowIndex + 1}] → ${conn.link.targetFilePath}#R$conn.link.targetCsvRowIndex + 1}`}
                      </title>
                      <circle
                        r={isHoveredorSelected ? 11 : 8}
                        className="wb-bezier-delete-circle"
                      />
                      <text
                        textAnchor="middle"
                        dominantBaseline="central"
                        className="wb-bezier-delete-icon"
                      >
                        >
                      </text>
                     </g>
                  </g>
                };
              }]}

              {/* Live Drag Tracking Bezier Preview */}
              {state.activeDragLink && (
                <g className="wb-bezier-drag-preview-group">
                  <path
                    d={computeCubicBezierPath(
                      state.activeDragLink.startX,
                      state.activeDragLink.startY,
                      state.activeDragLink.currentX,
                      state.activeDragLink.currentY
                    ]}
                    fill="none"
                    stroke="#38bdf8"
                    strokewidth={2.5}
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
              }}
            </svg>
          </div>
        }}

        {/* TAB 2: Correlated 1:N Joined Dataset Preview */}
        {surfaceTab === 'correlated' && (
          <div className="modal-body wb-correlated-preview-body">
            <div className="wb-correlated-summary-bar">
              <span>
                <strong>{correlatedDataset.length}</strong> Mapped Workbook Row(s) joined across{' '}
                <strong>{flatJoinedRows.length}</strong> Target csv Row(s)
              </span>
            </div>
            {flatJoinedRows.length === 0 ? (
              <div className="wb-pane-empty">
No 1:N mappings created yet. Switch to the <strong>Visual 1:N Mapper</strong> tab and drag from a Workbook row port to one or more csvrows.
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
                    {flatJoinedRows.map((joined) =>(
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
                    ]}}
                  </tbody>
                </table>
              </div>
            }}
           </div>
        }}

        {/* TAB 3: Azure DevOps Wiki Markdown & Mermaid Lineage Diagram */}
        {surfaceTab === 'devops-markdown' && (
          <div className="modal-body wb-devops-markdown-body">
            <div className="wb-devops-toolbar">
              <div>
                <strong>Azure DevOps Wiki Markdown (Mermaid 'graph LR' Subgraph Lineage + Metrics Table)</strong>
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
              value={azureDevOpswikiMarkdown}
              readonly
              spellCheck={false}
              aria-label="Azure DevOps wiki Markdown Output"

          </div>
        }}

        {/* Modal Footer */}
        <div className="modal-footer wb-tree-modal-footer">
          <div className="wb-footer-metrics">
            <span>
              Sheets Linked: <strong>{metrics.totalsheetsLinked}/{metrics.totalsheets}</strong>
            </span>
            <span>:</span>
            <span>
              csv Files Targeted: <strong>{metrics.totalCsvFilesTargeted}/{metrics.totalCsvFiles}</strong>
            </span>
            <span>:</span>
            <span>
              1:N Row Links: <strong>(metrics.totalLinks}</strong>
            </span>
            <span>·</span>
            <span>
              Unmapped Workbook Rows: <strong>{metrics.unmappedworkbookRows}</strong>
            </span>
            {upstreamStatus.usingSampleworkbook && (
              <span className="wb-sample-indicator">
                (Previewing with sample/default dataset - connect &amp; run upstream nodes for live pipeline data)
               </span>
            }}
            {saveMessage && <span className="wb-save-status">{saveMessage}</span>}
          </div>

          <div className="wb-footer-buttons">
            <button type="button" className="btn-secondary" onClick={onClose} disabled={saving}>
              Cancel
            </button>
            <button
              type="button"
              className="btn-primary"
              onClick={() => void handleSaveAndclose()}
              disabled={saving}
              data-testid="wb-mapper-save-close-btn"
            >
              {saving ? 'Saving...' : 'Save & Close'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
