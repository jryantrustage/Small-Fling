import { useCallback, useMemo, useReducer } from 'react';
import {
  buildLinkId,
  indexDirectoryTree,
  normalizeDirectoryTreePayload,
  normalizeWorkbookPayload,
  type CorrelatedTargetRowEntry,
  type CorrelatedWorkbookDirectoryRecord,
  type DirectoryTreeIndex,
  type FlatCorrelatedRow,
  type MappingSummaryMetrics,
  type NormalizedWorkbookPayload,
  type RowMappingLink,
  type TargetCsvRowRef,
  type WorkbookToDirectoryMapperOutputPayload,
  type WorkbookTreeMappingAction,
  type WorkbookTreeMappingState,
} from '../types/workbookTreeMapping.types.js';

//
// 1. Pure Reducer Implementation (No XState — Strongly Typed React useReducer)
//

export function createInitialMappingState(options?: {
  initialSheet?: string;
  initialExpandedNodeIds?: string[];
  initialLinks?: RowMappingLink[];
}): WorkbookTreeMappingState {
  return {
    activeSheet: options?.initialSheet ?? '',
    expandedNodeIds: options?.initialExpandedNodeIds ?? ['folder::root'],
    workbookSearch: '',
    workbookColumnFilter: 'all',
    workbookMappingFilter: 'all',
    treeSearch: '',
    treeMappingFilter: 'all',
    activeDragLink: null,
    hoveredLinkId: null,
    selectedLinkId: null,
    links: Array.isArray(options?.initialLinks) ? options.initialLinks : [],
  };
}

export function workbookTreeMappingReducer(
  state: WorkbookTreeMappingState,
  action: WorkbookTreeMappingAction
): WorkbookTreeMappingState {
  switch (action.type) {
    case 'START_LINK': {
      const {
        sourceSheet,
        sourceRowIndex,
        sourceRowId,
        sourceKeyColumn,
        sourceRowSummary,
        startX,
        startY,
        currentX,
        currentY,
      } = action.payload;
      return {
        ...state,
        activeDragLink: {
          sourceSheet,
          sourceRowIndex,
          sourceRowId,
          sourceKeyColumn,
          sourceRowSummary,
          startX,
          startY,
          currentX: currentX ?? startX,
          currentY: currentY ?? startY,
          hoveredTargetRowId: null,
          hoveredTargetFilePath: null,
        },
      };
    }

    case 'UPDATE_DRAG_POSITION': {
      if (!state.activeDragLink) return state;
      return {
        ...state,
        activeDragLink: {
          ...state.activeDragLink,
          currentX: action.payload.currentX,
          currentY: action.payload.currentY,
          hoveredTargetRowId:
            action.payload.hoveredTargetRowId !== undefined
              ? action.payload.hoveredTargetRowId
              : state.activeDragLink.hoveredTargetRowId,
          hoveredTargetFilePath:
            action.payload.hoveredTargetFilePath !== undefined
              ? action.payload.hoveredTargetFilePath
              : state.activeDragLink.hoveredTargetFilePath,
        },
      };
    }

    case 'COMPLETE_LINK': {
      const activeSource = state.activeDragLink;
      const sourceSheet = action.payload.sourceSheet ?? activeSource?.sourceSheet;
      const sourceRowIndex = action.payload.sourceRowIndex ?? activeSource?.sourceRowIndex;
      const sourceRowId = action.payload.sourceRowId ?? activeSource?.sourceRowId;
      const sourceKeyColumn = action.payload.sourceKeyColumn ?? activeSource?.sourceKeyColumn;
      const sourceRowSummary = action.payload.sourceRowSummary ?? activeSource?.sourceRowSummary;

      if (!sourceSheet || sourceRowIndex === undefined || !sourceRowId) {
        return { ...state, activeDragLink: null };
      }

      const {
        targetFileId,
        targetFilePath,
        targetFileName,
        targetCsvRowIndex,
        targetRowId,
        targetKeyColumn,
        targetRowSummary,
        matchBasis,
        keepSourceActive,
      } = action.payload;

      // Enforce duplicate prevention on (sourceRowId, targetRowId) while allowing 1:N from sourceRowId
      const duplicateExists = state.links.some(
        (existing) =>
          (existing.sourceRowId === sourceRowId && existing.targetRowId === targetRowId) ||
          (existing.sourceSheet === sourceSheet &&
            existing.sourceRowIndex === sourceRowIndex &&
            existing.targetFilePath === targetFilePath &&
            existing.targetCsvRowIndex === targetCsvRowIndex)
      );

      if (duplicateExists) {
        return {
          ...state,
          activeDragLink: keepSourceActive ? state.activeDragLink : null,
        };
      }

      const newLink: RowMappingLink = {
        id: buildLinkId(sourceRowId, targetRowId),
        sourceSheet,
        sourceRowIndex,
        sourceRowId,
        sourceKeyColumn,
        sourceRowSummary,
        targetFileId,
        targetFilePath,
        targetFileName,
        targetCsvRowIndex,
        targetRowId,
        targetKeyColumn,
        targetRowSummary,
        matchBasis: matchBasis ?? 'Visual 1:N Link',
        createdAt: new Date().toISOString(),
      };

      return {
        ...state,
        links: [...state.links, newLink],
        selectedLinkId: newLink.id,
        activeDragLink: keepSourceActive ? state.activeDragLink : null,
      };
    }

    case 'CANCEL_LINK':
      return {
        ...state,
        activeDragLink: null,
      };

    case 'REMOVE_LINK': {
      const nextLinks = state.links.filter((link) => link.id !== action.payload.linkId);
      return {
        ...state,
        links: nextLinks,
        hoveredLinkId: state.hoveredLinkId === action.payload.linkId ? null : state.hoveredLinkId,
        selectedLinkId: state.selectedLinkId === action.payload.linkId ? null : state.selectedLinkId,
      };
    }

    case 'CLEAR_ALL_LINKS': {
      const sheetFilter = action.payload?.sheetName;
      const nextLinks = sheetFilter
        ? state.links.filter((link) => link.sourceSheet !== sheetFilter)
        : [];
      return {
        ...state,
        links: nextLinks,
        hoveredLinkId: null,
        selectedLinkId: null,
        activeDragLink: null,
      };
    }

    case 'TOGGLE_TREE_NODE': {
      const { nodeId } = action.payload;
      const exists = state.expandedNodeIds.includes(nodeId);
      const nextExpanded = exists
        ? state.expandedNodeIds.filter((id) => id !== nodeId)
        : [...state.expandedNodeIds, nodeId];
      return {
        ...state,
        expandedNodeIds: nextExpanded,
      };
    }

    case 'EXPAND_TREE_NODES': {
      const merged = new Set([...state.expandedNodeIds, ...action.payload.nodeIds]);
      return {
        ...state,
        expandedNodeIds: [...merged],
      };
    }

    case 'COLLAPSE_TREE_NODES': {
      const rootId = action.payload?.keepRootExpanded ?? 'folder::root';
      return {
        ...state,
        expandedNodeIds: rootId ? [rootId] : [],
      };
    }

    case 'SET_ACTIVE_SHEET':
      return {
        ...state,
        activeSheet: action.payload.sheetName,
        workbookColumnFilter: 'all',
        activeDragLink: null,
      };

    case 'SET_WORKBOOK_SEARCH':
      return {
        ...state,
        workbookSearch: action.payload.search,
      };

    case 'SET_WORKBOOK_COLUMN_FILTER':
      return {
        ...state,
        workbookColumnFilter: action.payload.column,
      };

    case 'SET_WORKBOOK_MAPPING_FILTER':
      return {
        ...state,
        workbookMappingFilter: action.payload.filter,
      };

    case 'SET_TREE_SEARCH':
      return {
        ...state,
        treeSearch: action.payload.search,
      };

    case 'SET_TREE_MAPPING_FILTER':
      return {
        ...state,
        treeMappingFilter: action.payload.filter,
      };

    case 'SET_HOVERED_LINK':
      return {
        ...state,
        hoveredLinkId: action.payload.linkId,
      };

    case 'SET_SELECTED_LINK':
      return {
        ...state,
        selectedLinkId: action.payload.linkId,
      };

    case 'LOAD_LINKS': {
      // Deduplicate on load
      const seen = new Set<string>();
      const deduped: RowMappingLink[] = [];
      for (const link of action.payload.links) {
        const key = `${link.sourceRowId}-->${link.targetRowId}`;
        if (!seen.has(key)) {
          seen.add(key);
          deduped.push({
            ...link,
            id: link.id || buildLinkId(link.sourceRowId, link.targetRowId),
          });
        }
      }
      return {
        ...state,
        links: deduped,
      };
    }

    default:
      return state;
  }
}

//
// 2.Collapsed Parent Anchor Fallback Resolution
// ============================================================================

export interface ResolvedTargetVisualAnchor {
  kind: 'csv_row' | 'collapsed_file' | 'collapsed_folder';
  anchorNodeId: string;
  label: string;
  isCollapsedFallback: boolean;
}

/**
 * Given a target CSV row ID and the set of currently expanded tree node IDs,
 * finds the exact DOM anchor port to connect the SVG Bezier curve to.
 * If an ancestor folder or the parent CSV file is collapsed, smoothly falls back
 * to the highest collapsed ancestor's port so curves never disappear or float in mid-air.
 */
export function resolveTargetVisualAnchor(
  targetRowId: string,
  treeIndex: DirectoryTreeIndex,
  expandedSet: Set<string>
): ResolvedTargetVisualAnchor | null {
  const rowEntry = treeIndex.rowsById.get(targetRowId);
  if (!rowEntry) return null;

  // Walk ancestor chain from root folder down to the CSV file node
  for (const ancestorId of rowEntry.ancestorNodeIds) {
    if (!expandedSet.has(ancestorId)) {
      const folder = treeIndex.foldersById.get(ancestorId);
      if (folder) {
        return {
          kind: 'collapsed_folder',
          anchorNodeId: folder.id,
          label: folder.name,
          isCollapsedFallback: true,
        };
      }
      const file = treeIndex.filesById.get(ancestorId);
      if (file) {
        return {
          kind: 'collapsed_file',
          anchorNodeId: file.id,
          label: file.name,
          isCollapsedFallback: true,
        };
      }
    }
  }

  return {
    kind: 'csv_row',
    anchorNodeId: rowEntry.rowId,
    label: `${rowEntry.fileName}#R${rowEntry.csvRowIndex + 1}`,
    isCollapsedFallback: false,
  };
}

//
// 3. Metrics, 1:N Dataset Correlation & Azure DevOps Mermaid/Markdown Generator
//

export function computeMappingMetrics(
  workbook: NormalizedWorkbookPayload,
  treeIndex: DirectoryTreeIndex,
  links: RowMappingLink[]
): MappingSummaryMetrics {
  const totalSheets = workbook.sheets.length;
  const totalWorkbookRows = workbook.sheets.reduce((sum, s) => sum + s.rows.length, 0);
  const totalCsvFiles = treeIndex.allFiles.length;
  const totalCsvRows = treeIndex.allRows.length;

  const validWorkbookRowIds = new Set<string>();
  const rowSheetMap = new Map<string, string>();
  for (const sheet of workbook.sheets) {
    for (const row of sheet.rows) {
      validWorkbookRowIds.add(row.rowId);
      rowSheetMap.set(row.rowId, sheet.sheetName);
    }
  }

  const linkedSheetNames = new Set<string>();
  const mappedWorkbookRowIds = new Set<string>();
  const targetedCsvFilePaths = new Set<string>();
  const mappedCsvRowIds = new Set<string>();

  for (const link of links) {
    linkedSheetNames.add(link.sourceSheet || rowSheetMap.get(link.sourceRowId) || 'Sheet');
    mappedWorkbookRowIds.add(link.sourceRowId);
    if (link.targetFilePath) targetedCsvFilePaths.add(link.targetFilePath);
    mappedCsvRowIds.add(link.targetRowId);
  }

  const mappedWorkbookRows = mappedWorkbookRowIds.size;
  const unmappedWorkbookRows = Math.max(0, totalWorkbookRows - mappedWorkbookRows);
  const totalCsvFilesTargeted = targetedCsvFilePaths.size;
  const unmappedCsvFiles = Math.max(0, totalCsvFiles - totalCsvFilesTargeted);
  const mappedCsvRows = mappedCsvRowIds.size;
  const unmappedCsvRows = Math.max(0, totalCsvRows - mappedCsvRows);

  return {
    totalSheets,
    totalSheetsLinked: linkedSheetNames.size,
    totalWorkbookRows,
    mappedWorkbookRows,
    unmappedWorkbookRows,
    totalCsvFiles,
    totalCsvFilesTargeted,
    unmappedCsvFiles,
    totalCsvRows,
    mappedCsvRows,
    unmappedCsvRows,
    totalLinks: links.length,
    updatedAt: new Date().toISOString(),
  };
}

export function buildCorrelatedDataset(
  workbook: NormalizedWorkbookPayload,
  treeIndex: DirectoryTreeIndex,
  links: RowMappingLink[]
): {
  correlatedDataset: CorrelatedWorkbookDirectoryRecord[];
  flatJoinedRows: FlatCorrelatedRow[];
  enrichedLinks: RowMappingLink[];
} {
  const workbookRowsById = new Map<
    string,
    { sheetName: string; rowIndex: number; keyColumn?: string; summaryText: string; cells: Record<string, any> }
  >();
  for (const sheet of workbook.sheets) {
    for (const row of sheet.rows) {
      workbookRowsById.set(row.rowId, {
        sheetName: sheet.sheetName,
        rowIndex: row.rowIndex,
        keyColumn: row.keyColumn,
        summaryText: row.summaryText,
        cells: row.cells,
      });
    }
  }

  const groupedBySource = new Map<string, RowMappingLink[]>();
  for (const link of links) {
    const existing = groupedBySource.get(link.sourceRowId) ?? [];
    existing.push(link);
    groupedBySource.set(link.sourceRowId, existing);
  }

  const correlatedDataset: CorrelatedWorkbookDirectoryRecord[] = [];
  const flatJoinedRows: FlatCorrelatedRow[] = [];
  const enrichedLinks: RowMappingLink[] = [];

  for (const [sourceRowId, sourceLinks] of groupedBySource.entries()) {
    const wbRow = workbookRowsById.get(sourceRowId);
    const firstLink = sourceLinks[0];
    const sourceSheet = wbRow?.sheetName ?? firstLink.sourceSheet;
    const sourceRowIndex = wbRow?.rowIndex ?? firstLink.sourceRowIndex;
    const sourceKeyColumn = wbRow?.keyColumn ?? firstLink.sourceKeyColumn;
    const sourceSummary = wbRow?.summaryText ?? firstLink.sourceRowSummary ?? sourceRowId;
    const workbookCells = wbRow?.cells ?? {};

    const targets: CorrelatedTargetRowEntry[] = [];
    const targetRefs: TargetCsvRowRef[] = [];

    for (const link of sourceLinks) {
      const csvRowEntry = treeIndex.rowsById.get(link.targetRowId);
      const csvCells = csvRowEntry?.row ?? {};
      const targetSummary =
        csvRowEntry?.summaryText ??
        link.targetRowSummary ??
        `${link.targetFileName}#R${link.targetCsvRowIndex + 1}`;
      const targetKeyColumn = csvRowEntry?.keyColumn ?? link.targetKeyColumn;

      targets.push({
        linkId: link.id,
        targetFileId: link.targetFileId,
        targetFilePath: link.targetFilePath,
        targetFileName: link.targetFileName,
        targetCsvRowIndex: link.targetCsvRowIndex,
        targetRowId: link.targetRowId,
        targetKeyColumn,
        matchBasis: link.matchBasis,
        csvRow: csvCells,
      });

      targetRefs.push({
        targetFileId: link.targetFileId,
        targetFilePath: link.targetFilePath,
        targetFileName: link.targetFileName,
        targetCsvRowIndex: link.targetCsvRowIndex,
        targetRowId: link.targetRowId,
        targetKeyColumn,
        targetRowSummary: targetSummary,
        targetRowData: csvCells,
      });

      flatJoinedRows.push({
        linkId: link.id,
        sourceSheet,
        sourceRowIndex,
        sourceRowId,
        sourceKeyColumn,
        sourceSummary,
        targetFilePath: link.targetFilePath,
        targetFileName: link.targetFileName,
        targetCsvRowIndex: link.targetCsvRowIndex,
        targetRowId: link.targetRowId,
        targetKeyColumn,
        targetSummary,
        workbookCells,
        csvCells,
      });
    }

    for (const link of sourceLinks) {
      enrichedLinks.push({
        ...link,
        sourceRowSummary: sourceSummary,
        targets: targetRefs,
      });
    }

    correlatedDataset.push({
      sourceSheet,
      sourceRowIndex,
      sourceRowId,
      sourceKeyColumn,
      sourceSummary,
      workbookRow: workbookCells,
      targetCount: targets.length,
      targets,
    });
  }

  return { correlatedDataset, flatJoinedRows, enrichedLinks };
}

function escapeMd(value: unknown): string {
  return String(value ?? '')
    .replace(/\r?\n/g, ' ')
    .replace(/\|/g, '\\|')
    .trim();
}

function sanitizeMermaidId(raw: string): string {
  return raw.replace(/[^a-zA-Z0-9_]/g, '_');
}

function sanitizeMermaidLabel(raw: string, maxLen = 44): string {
  const cleaned = raw.replace(/["[\]{}()<>|#`]/g, ' ').replace(/\s+/g, ' ').trim();
  return cleaned.length > maxLen ? `${cleaned.slice(0, maxLen - 1)}…` : cleaned;
}

/**
 * Generates an Azure DevOps Wiki Markdown string containing a Mermaid.js `graph LR`
 * subgraph lineage diagram and 1:N mapping metrics & traceability tables.
 */
export function generateAzureDevOpsWikiMarkdown(
  workbook: NormalizedWorkbookPayload,
  treeIndex: DirectoryTreeIndex,
  links: RowMappingLink[]
): string {
  const metrics = computeMappingMetrics(workbook, treeIndex, links);
  const { correlatedDataset } = buildCorrelatedDataset(workbook, treeIndex, links);

  const lines: string[] = [
    '# Workbook-to-Directory CSV Tree (1:N) Lineage & Mapping Report',
    '',
    `> **Source Workbook:** \`${escapeMd(workbook.sourceFile)}\` | **Target Directory Root:** \`${escapeMd(treeIndex.root.name)}\` | **Generated:** \`${metrics.updatedAt}\``,
    '',
    '## 1. Mapping Coverage & Summary Metrics',
    '',
    '| Metric | Count | Details |',
    '|---|---:|---|',
    `| **Workbook Sheets Linked** | **${metrics.totalSheetsLinked} / ${metrics.totalSheets}** | Active sheets with 1:N outbound links |`,
    `| **Workbook Rows Mapped** | **${metrics.mappedWorkbookRows} / ${metrics.totalWorkbookRows}** | ${metrics.unmappedWorkbookRows} unmapped workbook row(s) |`,
    `| **Total 1:N Row Links** | **${metrics.totalLinks}** | Persisted 1:N row-level connections |`,
    `| **Target CSV Files Linked** | **${metrics.totalCsvFilesTargeted} / ${metrics.totalCsvFiles}** | ${metrics.unmappedCsvFiles} orphaned/unmapped CSV file(s) |`,
    `| **Target CSV Rows Linked** | **${metrics.mappedCsvRows} / ${metrics.totalCsvRows}** | ${metrics.unmappedCsvRows} unmapped CSV row(s) |`,
    '',
    '## 2. Mermaid.js 1:N Subgraph Lineage Diagram',
    '',
    '```mermaid',
    'graph LR',
  ];

  if (correlatedDataset.length === 0) {
    lines.push(
      '  subgraph Workbook["Workbook Sheets (Source - 1)"]',
      '    WB_EMPTY["No Workbook Rows Linked Yet"]',
      '  end',
      '  subgraph DirectoryTree["Directory CSV Tree (Target - N)"]',
      '    CSV_EMPTY["No Target CSV Rows Linked Yet"]',
      '  end',
      '  WB_EMPTY -. "Configure 1:N Links" .-> CSV_EMPTY'
    );
  } else {
    // Group source nodes by sheet
    const bySheet = new Map<string, CorrelatedWorkbookDirectoryRecord[]>();
    for (const rec of correlatedDataset) {
      const list = bySheet.get(rec.sourceSheet) ?? [];
      list.push(rec);
      bySheet.set(rec.sourceSheet, list);
    }

    lines.push('  subgraph Workbook["Workbook Sheets & Rows (Source - 1)"]');
    for (const [sheetName, records] of bySheet.entries()) {
      const sheetNodeId = `SG_WB_${sanitizeMermaidId(sheetName)}`;
      lines.push(`    subgraph ${sheetNodeId}["Sheet: ${sanitizeMermaidLabel(sheetName, 36)}"]`);
      for (const rec of records.slice(0, 25)) {
        const srcId = `WB_${sanitizeMermaidId(rec.sourceRowId)}`;
        const label = sanitizeMermaidLabel(
          `R${rec.sourceRowIndex + 1}: ${rec.sourceSummary}`,
          42
        );
        lines.push(`      ${srcId}["${label}"]`);
      }
      lines.push('    end');
    }
    lines.push('  end');

    // Group target nodes by folder/file
    const byFile = new Map<string, CorrelatedTargetRowEntry[]>();
    for (const rec of correlatedDataset) {
      for (const tgt of rec.targets) {
        const list = byFile.get(tgt.targetFilePath) ?? [];
        if (!list.some((item) => item.targetRowId === tgt.targetRowId)) {
          list.push(tgt);
        }
        byFile.set(tgt.targetFilePath, list);
      }
    }

    lines.push('  subgraph DirectoryTree["Directory CSV Hierarchy (Target - Many)"]');
    for (const [filePath, targets] of byFile.entries()) {
      const fileSubId = `SG_CSV_${sanitizeMermaidId(filePath)}`;
      lines.push(`    subgraph ${fileSubId}["${sanitizeMermaidLabel(filePath, 44)}"]`);
      for (const tgt of targets.slice(0, 30)) {
        const tgtId = `CSV_${sanitizeMermaidId(tgt.targetRowId)}`;
        const rowPreview = Object.values(tgt.csvRow ?? {})
          .filter((v) => v != null && String(v).trim() && !String(v).includes('::r'))
          .slice(0, 2)
          .join(' · ');
        const label = sanitizeMermaidLabel(
          `Row ${tgt.targetCsvRowIndex + 1}${rowPreview ? ': ' + rowPreview : ''}`,
          40
        );
        lines.push(`      ${tgtId}["${label}"]`);
      }
      lines.push('    end');
    }
    lines.push('  end');

    // Render 1:N edges
    for (const rec of correlatedDataset.slice(0, 25)) {
      const srcId = `WB_${sanitizeMermaidId(rec.sourceRowId)}`;
      for (const tgt of rec.targets.slice(0, 30)) {
        const tgtId = `CSV_${sanitizeMermaidId(tgt.targetRowId)}`;
        lines.push(`  ${srcId} ==>|"1:N"| ${tgtId}`);
      }
    }
  }

  lines.push('```', '', '## 3. Correlated 1:N Row Traceability Matrix', '');

  if (correlatedDataset.length === 0) {
    lines.push('_No 1:N row mappings have been configured yet._');
  } else {
    lines.push(
      '| Workbook Sheet | Source Row | Workbook Row Summary | Linked CSV Rows (N) | Target CSV File Paths & Row Indices |',
      '|---|---:|---|---:|---|'
    );
    for (const rec of correlatedDataset) {
      const targetList = rec.targets
        .map((t) => `\`${escapeMd(t.targetFilePath)}#R${t.targetCsvRowIndex + 1}\``)
        .join(', ');
      lines.push(
        `| ${escapeMd(rec.sourceSheet)} | ${rec.sourceRowIndex + 1} | ${escapeMd(rec.sourceSummary)} | **${rec.targetCount}** | ${targetList} |`
      );
    }
  }

  return lines.join('\n');
}

export function buildMapperOutputPayload(
  workbookRaw: unknown,
  directoryTreeRaw: unknown,
  links: RowMappingLink[]
): WorkbookToDirectoryMapperOutputPayload {
  const workbook = normalizeWorkbookPayload(workbookRaw);
  const treeRoot = normalizeDirectoryTreePayload(directoryTreeRaw);
  const treeIndex = indexDirectoryTree(treeRoot);
  const metrics = computeMappingMetrics(workbook, treeIndex, links);
  const { correlatedDataset, flatJoinedRows, enrichedLinks } = buildCorrelatedDataset(
    workbook,
    treeIndex,
    links
  );
  const azureDevOpsWikiMarkdown = generateAzureDevOpsWikiMarkdown(workbook, treeIndex, enrichedLinks);

  return {
    version: '1.0',
    links: enrichedLinks,
    correlatedDataset,
    flatJoinedRows,
    azureDevOpsWikiMarkdown,
    metrics,
  };
}

/**
 * Heuristic auto-correlator that inspects Workbook sheet rows and Directory CSV rows
 * for shared domain tokens (product, state code, scenario keywords) and generates candidate 1:N links.
 */
export function suggestAutoCorrelatedLinks(
  workbook: NormalizedWorkbookPayload,
  treeIndex: DirectoryTreeIndex,
  activeSheetName?: string
): RowMappingLink[] {
  const sheets = activeSheetName
    ? workbook.sheets.filter((s) => s.sheetName === activeSheetName)
    : workbook.sheets;
  const suggested: RowMappingLink[] = [];
  const seen = new Set<string>();

  for (const sheet of sheets) {
    for (const wbRow of sheet.rows) {
      const wbText = `${wbRow.keyValue} ${wbRow.summaryText} ${Object.values(wbRow.cells).join(' ')}`.toLowerCase();
      const tokens = wbText
        .split(/[^a-z0-9]+/)
        .filter((t) => t.length >= 2 && !['the', 'and', 'for', 'not', 'are', 'with', 'all', 'row'].includes(t));

      for (const csvRow of treeIndex.allRows) {
        const csvText = `${csvRow.filePath} ${csvRow.summaryText} ${Object.values(csvRow.row).join(' ')}`.toLowerCase();
        let score = 0;
        for (const token of tokens) {
          if (token.length === 2 && new RegExp(`\\b${token}\\b`, 'i').test(csvText)) {
            score += 2;
          } else if (token.length >= 4 && csvText.includes(token)) {
            score += 3;
          }
        }
        if (score >= 4) {
          const key = `${wbRow.rowId}-->${csvRow.rowId}`;
          if (!seen.has(key)) {
            seen.add(key);
            suggested.push({
              id: buildLinkId(wbRow.rowId, csvRow.rowId),
              sourceSheet: sheet.sheetName,
              sourceRowIndex: wbRow.rowIndex,
              sourceRowId: wbRow.rowId,
              sourceKeyColumn: wbRow.keyColumn,
              sourceRowSummary: wbRow.summaryText,
              targetFileId: csvRow.fileId,
              targetFilePath: csvRow.filePath,
              targetFileName: csvRow.fileName,
              targetCsvRowIndex: csvRow.csvRowIndex,
              targetRowId: csvRow.rowId,
              targetKeyColumn: csvRow.keyColumn,
              targetRowSummary: csvRow.summaryText,
              matchBasis: 'Auto-Correlated 1:N',
              createdAt: new Date().toISOString(),
            });
          }
        }
      }
    }
  }

  return suggested;
}

// ============================================================================
// 4. React Hook (`useWorkbookTreeMappingReducer`)
// ============================================================================

export interface UseWorkbookTreeMappingOptions {
  workbook: NormalizedWorkbookPayload;
  treeIndex: DirectoryTreeIndex;
  initialLinks?: RowMappingLink[];
  initialSheet?: string;
  initialExpandedNodeIds?: string[];
}

export function useWorkbookTreeMappingReducer({
  workbook,
  treeIndex,
  initialLinks = [],
  initialSheet,
  initialExpandedNodeIds,
}: UseWorkbookTreeMappingOptions) {
  const defaultSheet = initialSheet || workbook.sheets[0]?.sheetName || '';
  const defaultExpanded = useMemo(() => {
    if (initialExpandedNodeIds && initialExpandedNodeIds.length > 0) {
      return initialExpandedNodeIds;
    }
    // Expand root and top-level folders + first few CSV files by default for immediate visibility
    const ids = new Set<string>([treeIndex.root.id]);
    for (const child of treeIndex.root.children.slice(0, 4)) {
      ids.add(child.id);
      if (child.type === 'folder') {
        for (const sub of child.children.slice(0, 3)) {
          ids.add(sub.id);
          if (sub.type === 'folder') {
            for (const leaf of sub.children.slice(0, 2)) {
              ids.add(leaf.id);
            }
          }
        }
      }
    }
    return [...ids];
  }, [initialExpandedNodeIds, treeIndex.root]);

  const [state, dispatch] = useReducer(
    workbookTreeMappingReducer,
    {
      initialSheet: defaultSheet,
      initialExpandedNodeIds: defaultExpanded,
      initialLinks,
    },
    createInitialMappingState
  );

  const activeSheetName =
    state.activeSheet && workbook.sheets.some((s) => s.sheetName === state.activeSheet)
      ? state.activeSheet
      : workbook.sheets[0]?.sheetName ?? '';

  const startLink = useCallback(
    (payload: {
      sourceSheet: string;
      sourceRowIndex: number;
      sourceRowId: string;
      sourceKeyColumn?: string;
      sourceRowSummary?: string;
      startX: number;
      startY: number;
      currentX?: number;
      currentY?: number;
    }) => dispatch({ type: 'START_LINK', payload }),
    []
  );

  const updateDragPosition = useCallback(
    (payload: {
      currentX: number;
      currentY: number;
      hoveredTargetRowId?: string | null;
      hoveredTargetFilePath?: string | null;
    }) => dispatch({ type: 'UPDATE_DRAG_POSITION', payload }),
    []
  );

  const completeLink = useCallback(
    (payload: {
      sourceSheet?: string;
      sourceRowIndex?: number;
      sourceRowId?: string;
      sourceKeyColumn?: string;
      sourceRowSummary?: string;
      targetFileId: string;
      targetFilePath: string;
      targetFileName: string;
      targetCsvRowIndex: number;
      targetRowId: string;
      targetKeyColumn?: string;
      targetRowSummary?: string;
      matchBasis?: string;
      keepSourceActive?: boolean;
    }) => dispatch({ type: 'COMPLETE_LINK', payload }),
    []
  );

  const cancelLink = useCallback(() => dispatch({ type: 'CANCEL_LINK' }), []);

  const removeLink = useCallback(
    (linkId: string) => dispatch({ type: 'REMOVE_LINK', payload: { linkId } }),
    []
  );

  const clearAllLinks = useCallback(
    (sheetName?: string) => dispatch({ type: 'CLEAR_ALL_LINKS', payload: { sheetName } }),
    []
  );

  const toggleTreeNode = useCallback(
    (nodeId: string) => dispatch({ type: 'TOGGLE_TREE_NODE', payload: { nodeId } }),
    []
  );

  const expandAllNodes = useCallback(() => {
    const allIds: string[] = [
      ...treeIndex.foldersById.keys(),
      ...treeIndex.filesById.keys(),
    ];
    dispatch({ type: 'EXPAND_TREE_NODES', payload: { nodeIds: allIds } });
  }, [treeIndex]);

  const collapseAllNodes = useCallback(() => {
    dispatch({
      type: 'COLLAPSE_TREE_NODES',
      payload: { keepRootExpanded: treeIndex.root.id },
    });
  }, [treeIndex.root.id]);

  const setActiveSheet = useCallback(
    (sheetName: string) => dispatch({ type: 'SET_ACTIVE_SHEET', payload: { sheetName } }),
    []
  );

  const setWorkbookSearch = useCallback(
    (search: string) => dispatch({ type: 'SET_WORKBOOK_SEARCH', payload: { search } }),
    []
  );

  const setWorkbookColumnFilter = useCallback(
    (column: string) => dispatch({ type: 'SET_WORKBOOK_COLUMN_FILTER', payload: { column } }),
    []
  );

  const setWorkbookMappingFilter = useCallback(
    (filter: 'all' | 'mapped' | 'unmapped') =>
      dispatch({ type: 'SET_WORKBOOK_MAPPING_FILTER', payload: { filter } }),
    []
  );

  const setTreeSearch = useCallback(
    (search: string) => dispatch({ type: 'SET_TREE_SEARCH', payload: { search } }),
    []
  );

  const setTreeMappingFilter = useCallback(
    (filter: 'all' | 'mapped' | 'unmapped') =>
      dispatch({ type: 'SET_TREE_MAPPING_FILTER', payload: { filter } }),
    []
  );

  const setHoveredLink = useCallback(
    (linkId: string | null) => dispatch({ type: 'SET_HOVERED_LINK', payload: { linkId } }),
    []
  );

  const setSelectedLink = useCallback(
    (linkId: string | null) => dispatch({ type: 'SET_SELECTED_LINK', payload: { linkId } }),
    []
  );

  const loadLinks = useCallback(
    (links: RowMappingLink[]) => dispatch({ type: 'LOAD_LINKS', payload: { links } }),
    []
  );

  const autoSuggestLinks = useCallback(
    (onlyActiveSheet = false) => {
      const candidates = suggestAutoCorrelatedLinks(
        workbook,
        treeIndex,
        onlyActiveSheet ? activeSheetName : undefined
      );
      dispatch({
        type: 'LOAD_LINKS',
        payload: { links: [...state.links, ...candidates] },
      });
    },
    [workbook, treeIndex, activeSheetName, state.links]
  );

  const metrics = useMemo(
    () => computeMappingMetrics(workbook, treeIndex, state.links),
    [workbook, treeIndex, state.links]
  );

  const { correlatedDataset, flatJoinedRows, enrichedLinks } = useMemo(
    () => buildCorrelatedDataset(workbook, treeIndex, state.links),
    [workbook, treeIndex, state.links]
  );

  const azureDevOpsWikiMarkdown = useMemo(
    () => generateAzureDevOpsWikiMarkdown(workbook, treeIndex, enrichedLinks),
    [workbook, treeIndex, enrichedLinks]
  );

  return {
    state: {
      ...state,
      activeSheet: activeSheetName,
    },
    dispatch,
    actions: {
      startLink,
      updateDragPosition,
      completeLink,
      cancelLink,
      removeLink,
      clearAllLinks,
      toggleTreeNode,
      expandAllNodes,
      collapseAllNodes,
      setActiveSheet,
      setWorkbookSearch,
      setWorkbookColumnFilter,
      setWorkbookMappingFilter,
      setTreeSearch,
      setTreeMappingFilter,
      setHoveredLink,
      setSelectedLink,
      loadLinks,
      autoSuggestLinks,
    },
    metrics,
    correlatedDataset,
    flatJoinedRows,
    enrichedLinks,
    azureDevOpsWikiMarkdown,
  };
}
