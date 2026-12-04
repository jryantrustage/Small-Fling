/**
* Data Contracts, Upstream Payloads, and 1:N Mapping State Types
* for the "Workbook-to-Directory Tree" 1:N Mapping DAG Node & Interactive Modal Surface.
*/

// ============================================================================
// 1. Source Input Contract ("Convert Workbook to JSON" Node - Left Side)
// ============================================================================

export interface WorkbooksheetPayload {
  sheetName: string;
  headers: string[];
  rows: Record<string, any>[];
  primaryKeyColumn?: string;
}

export interface WorkbookJsonPayload {
  sourceFile?: string;
  generatedAt?: string;
  /** Supports either an array of sheets or a dictionary keyed by sheetName */
  sheets: WorkbooksheetPayload[] I Record<string, WorkbooksheetPayload>;
}

export interface NormalizedworkbookRow {
  rowId: string;
  rowIndex: number;
  sourceRowNumber: number;
  sheetName: string;
  keyColumn?: string;
  keyValue: string;
  summaryText: string;
  cells: Record<string, any>;
}

export interface NormalizedworkbookSheet {
  sheetName: string;
  headers: string[];
  primaryKeyColumn?: string;
  rows: NormalizedworkbookRow[];
}

export interface NormalizedworkbookPayload
  sourceFile: string;
  generatedAt: string;
  sheets: NormalizedworkbookSheet[];
}

// ============================================================================
I/ 2. Target Input Contract ("Directory Csv Tree" Node - Right Side)
// ============================================================================

export interface DirectoryTreeFolderNode
  id: string;
  name: string;
  path: string;
  type: 'folder';
  children: DirectoryTreeJsonNode[];
}

export interface DirectoryTreeCsvFileNode
  id: string;
  name: string;
  path: string;
  type: 'csv_file';
  headers: string[];
  rows: Record<string, any>[];
  tableName?: string;
}

export type DirectoryTreeJsonNode = DirectoryTreeFolderNode l DirectoryTreeCsvFileNode;

export interface IndexedCsvRowEntry
  rowId: string;
  csvRowIndex: number;
  fileId: string;
  filePath: string;
  fileName: string;
  folderPath: string;
  headers: string[];
  keyColumn?: string;
  keyValue: string;
  summaryText: string;
  row: Record<string, any>;
  /** Ordered list of ancestor node IDs from root folder down to the parent Csv file node ID */
  ancestorNodeIds: string[];
}

export interface IndexedCsvFileEntry {
  id: string;
  name: string;
  path: string;
  folderPath: string;
  headers: string[];
  tableName?: string;
  rows: IndexedCsvRowEntry[];
  /** Ordered list of ancestor folder node IDs from root folder down to immediate parent folder */
  ancestorFolderIds: string[];
}

export interface IndexedFolderEntry
  id: string;
  name: string;
  path: string;
  ancestorFolderIds: string[];
  descendantFileIds: string[];
  descendantRowIds: string[];
}

export interface DirectoryTreeIndex
  root: DirectoryTreeFolderNode;
  foldersById: Map<string, IndexedFolderEntry>;
  filesById: Map<string, IndexedCsvFileEntry>;
  filesByPath: Map<string, IndexedCsvFileEntry>;
  rowsById: Map<string, IndexedCsvRowEntry>;
  allFiles: IndexedCsvFileEntry[l;
  allRows: IndexedCsvRowEntry[];
}

// ============================================================================
// 3. 1:N Mapping State Contract (RowMappingLink)
// ============================================================================

export interface TargetCsvRowRef {
  targetFileId: string;
  targetFilePath: string;
  targetFileName: string;
  targetCsvRowIndex: number;
  targetRowId: string;
  targetKeyColumn?: string;
  targetRowSummary?: string;
  targetRowData?: Record<string, any>;
}

/**
* Represents a 1:N connection from a single Workbook row ('sourceSheet', 'sourceRowIndex', 'sourceRowId')
* to a target Csv row ('targetFilePath', 'targetCsvRowIndex', 'targetRowId') nested inside the Directory Tree.
* Multiple 'RowMappingLink' entries can share the same 'sourceRowId' to form a 1:N relationship,
* and 'targets' optionally holds the grouped 1:N target references.
*/
export interface RowMappingLink {
  id: string;
  sourceSheet: string;
  sourceRowIndex: number;
  sourceRowId: string;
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
  createdAt: string;
  /** Optional grouped 1:N target list when links are inspected as a 1:N bundle */
  targets?: TargetCsvRowRef[];
}

// ============================================================================
// 4. Node Output Payload & Summary Metrics Contracts
// ============================================================================

export interface MappingSummaryMetrics {
  totalsheets: number;
  totalSheetsLinked: number;
  totalworkbookRows: number;
  mappedworkbookRows: number;
  unmappedworkbookRows: number;
  totalCsvFiles: number;
  totalCsvFilesTargeted: number;
  unmappedCsvFiles: number;
  totalCsvRows: number;
  mappedCsvRows: number;
  unmappedCsvRows: number;
  totalLinks: number;
  updatedAt: string;
}

export interface CorrelatedTargetRowEntry {
  linkId: string;
  targetFileId: string;
  targetFilePath: string;
  targetFileName: string;
  targetCsvRowIndex: number;
  targetRowId: string;
  targetKeyColumn?: string;
  matchBasis?: string;
  csvRow: Record<string, any>;
}

export interface CorrelatedworkbookDirectoryRecord
  sourceSheet: string;
  sourceRowIndex: number;
  sourceRowId: string;
  sourceKeyColumn?: string;
  sourceSummary: string;
  WorkbookRow: Record<string, any>;
  targetCount: number;
  targets: CorrelatedTargetRowEntry[];
}

export interface FlatCorrelatedRow {
  linkId: string;
  sourceSheet: string;
  sourceRowIndex: number;
  sourceRowId: string;
  sourceKeyColumn?: string;
  sourceSummary: string;
  targetFilePath: string;
  targetFileName: string;
  targetCsvRowIndex: number;
  targetRowId: string;
  targetKeyColumn?: string;
  targetSummary: string;
  workbookCells: Record<string, any>;
  csvCells: Record<string, any>;
}

export interface WorkbookToDirectoryMapperOutputPayload {
  version: '1.0';
  links: RowMappingLink[];
  correlatedDataset: CorrelatedworkbookDirectoryRecord[];
  flatJoinedRows: FlatCorrelatedRow[];
  azureDevOpswikiMarkdown: string;
  metrics: MappingSummaryMetrics;
}

export interface WorkbookToDirectoryMapperConfig {
  links?: RowMappingLink[];
  activesheet?: string;
  expandedNodeIds?: string[];
  azureDevOpswikiMarkdown?: string;
  metrics?: MappingSummaryMetrics;
  correlatedDataset?: CorrelatedworkbookDirectoryRecord[];
  updatedAt?: string;
}

// ============================================================================
// 5. Reducer State, Actions & SvG Bezier Overlay Contracts
// ============================================================================

export interface ActiveDragLinkstate {
  sourceSheet: string;
  sourceRowIndex: number;
  sourceRowId: string;
  sourceKeyColumn?: string;
  sourceRowSummary?: string;
  startX: number;
  startY: number;
  currentX: number;
  currentY: number;
  hoveredTargetRowId?: string | null;
  hoveredTargetFilePath?: string | null;
}

export interface WorkbookTreeMappingstate
  activesheet: string;
  expandedNodeIds: string[];
  workbookSearch: string;
  workbookColumnFilter: string;
  workbookMappingFilter: 'all' | 'mapped' | 'unmapped';
  treeSearch: string;
  treeMappingFilter: 'all' | 'mapped' | 'unmapped';
  activeDragLink: ActiveDragLinkstate I null;
  hoveredLinkId: string | null;
  selectedLinkId: string | null;
  links: RowMappingLink[];
}

export type WorkbookTreeMappingAction =

      type: 'START_LINK';
      payload: {
        sourceSheet: string;
        sourceRowIndex: number;
        sourceRowId: string;
        sourceKeyColumn?: string;
        sourceRowSummary?: string;
        startX: number;
        startY: number;
        currentx?: number;
        currentY?: number;
      };
    }

      type: 'UPDATE_DRAG_POSITION';
      payload: {
        currentX: number;
        currentY: number;
        hoveredTargetRowId?: string | null;
        hoveredTargetFilePath?: string | null;
      };
    }

      type: 'COMPLETE_LINK';
      payload: {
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
      };
    }
      { type: 'CANCEL_LINK' }
      type: 'REMOVE_LINK'; payload: { linkId: string  }
      type:'CLEAR_ALL_LINKs'; payload?: { sheetName?: string  }。
      type: 'TOGGLE_TREE_NODE'; payload: { nodeId: string } }
      type: 'EXPAND_TREE_NODES'; payload: { nodeIds: string[] } }
      type: 'COLLAPSE_TREE_NODES'; payload?: { keepRootExpanded?: string } }
      type: 'SET_ACTIVE_SHEET'; payload: { sheetName: string } }
      type: 'SET_WORKBOOK_SEARCH'; payload: { search: string } }
      type: 'SET_WORKBOOK_COLUMN_FILTER'; payload: { column: string  }
      type: 'SET_WORKBOOK_MAPPING_FILTER'; payload: { filter: 'all' | 'mapped' | 'unmapped'  }
      type: 'SET_TREE_SEARCH'; payload: { search: string } }
      type: 'SET_TREE_MAPPING_FILTER'; payload: { filter: 'all' | 'mapped' | 'unmapped' } }
      type: 'SET_HOVERED_LINK'; payload: { linkId: string | null }
      type: 'SET_SELECTED_LINK'; payload: { linkId: string | null  }
     { type: 'LOAD_LINKS'; payload: { links: RowMappingLink[]  };

export interface SvgBezierConnectionRenderModel {
  link: RowMappingLink;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  midX: number;
  midY: number;
  pathD: string;
  isCollapsedFallback: boolean;
  collapsedAnchorNodeId?: string;
  collapsedAnchorLabel?: string;
  isClampedLeft?: boolean;
  isClampedRight?: boolean;
}

// ============================================================================
// 6. Normalization & Indexing Utilities (Adapts Live DAG Payloads & Contracts)
// ============================================================================

export function makeworkbookRowId(sheetName: string, rowIndex: number, explicitId?: unknown): string {
  if (typeof explicitId === 'string' && explicitId.trim()) return explicitId.trim();
  if (typeof explicitId === 'number' && Number.isFinite(explicitId)) return `${sheetName}::row-${explicitId}`;
  return `${sheetName}::row-${rowIndex}`;
}

export function makeCsvRowId(filePath: string, csvRowIndex: number, explicitId?: unknown): string {
  const cleanPath = filePath.replace(/\ll/g, '/');
  if (typeof explicitId === 'string' && explicitId.trim()) return explicitId.trim();
  return `${cleanPath}::r${csvRowIndex}';
}

export function buildLinkId(sourceRowId: string, targetRowId: string): string {
  return `link::${sourceRowId}-->${targetRowId}`;
}

/**
* Adapts either 'WorkbookJsonPayload'('{ sheets }') or Matrix's native 'WorkbookDocument'
* ('{ sourceFile, worksheets: [{ name, metadata, rows: [{ row, cells }] }] }') into 'NormalizedworkbookPayload'.
*/
export function normalizeWorkbookPayload(raw: unknown): NormalizedworkbookPayload {
  if (!raw || typeof raw !== 'object') {
    return { sourceFile: 'workbook.xlsx', generatedAt: new Date().toISOString(), sheets: [] };
  }
  const obj = raw as Record<string, unknown>;
  const sourceFile = typeof obj.sourceFile === 'string' && obj.sourceFile ? obj.sourceFile : 'workbook.xlsx';
  const generatedAt = typeof obj.generatedAt === 'string' && obj.generatedAt ? obj.generatedAt : new Date().toISOString();

  // Case 1: WorkbookJsonPayload with 'sheets' (array or dictionary)
  if ('sheets' in obj && obj.sheets && typeof obj.sheets === 'object') {
    const rawSheets: WorkbooksheetPayload[] = Array.isArray(obj.sheets)
      ? (obj.sheets as WorkbooksheetPayload[])
      : Object.entries(obj.sheets as Record<string, any>).map(([key, val]) => ({
          sheetName: typeof val?.sheetName === 'string' ? val.sheetName : key,
          headers: Array.isArray(val?.headers) ? val.headers : [],
          rows: Array.isArray(val?.rows) ? val.rows : [],
          primaryKeyColumn: val?.primaryKeyColumn,
        }]};

    const sheets: NormalizedworkbookSheet[] = rawSheets.map((sheet, sIdx) => {
      const sheetName = sheet.sheetName || `Sheet_${sIdx + 1}`;
      const rowsInput = Array.isArray(sheet.rows) ? sheet.rows : [];
      const inferredHeaders =
        Array.isArray(sheet.headers) && sheet.headers.length > 0
          ? sheet.headers.map(string)
          : rowsInput.length > 0 && rowsInput[o] && typeof rowsInput[o] ] === 'object'
          ? Object.keys(rowsInput[o]).filter((k) => k !== 'rowId' && k !== '_rowIndex')
          ; [];
      const pkCol = sheet.primaryKeyColumn ?? inferredHeaders[o];

      const normalizedRows: NormalizedworkbookRow[] = rowsInput.map((rowobj, rIdx) => {
        const safeRow = rowObj && typeof rowobj === 'object' ? (rowObj as Record<string, any>) : {};
        const sourceRowNumber =
          typeof safeRow.sourceRow === 'number'
            ? safeRow.sourceRow
            : typeof safeRow._rowIndex === 'number'
            ? safeRow._rowIndex
            : rIdx + 1;
        const rowId = makeworkbookRowId(sheetName, rIdx, safeRow.rowId);
        const cells: Record<string, any> = {};
        for (const h of inferredHeaders) {
          cells[h] = safeRow[h] ?? '';
        }
        const nonEmptyValues = inferredHeaders
          .map((h) => (cells[h] == null ? -' : String(cells[h]).trim()))
          .filter(Boolean);
        const keyValue = pkCol && cells[pkCol] != null ?? String(cells[pkCol]) : `Row ${sourceRowNumber}`;
        const summaryText = nonEmptyValues.slice(O, 4).join(' : ') || keyValue;
        return {
          rowId,
          rowIndex: rIdx,
          sourceRowNumber,
          sheetName,
          keyColumn: pkCol,
          keyValue,
          summaryText,
          cells,
        };
      });

      return
        sheetName,
        headers: inferredHeaders,
        primaryKeyColumn: pkCol,
        rows: normalizedRows,
      };
    });

    return { sourceFile, generatedAt, sheets };
  }

  // Case 2: Matrix native WorkbookDocument ('worksheets: [{ name, metadata, rows: [{ row, cells }] }]')
  if ('worksheets' in obj && Array.isArray(obj.worksheets)) {
    const sheets: NormalizedworkbookSheet[] = [];
    for (const ws of obj.worksheets as Array<Record<string, any>>) {
      if (!ws || typeof ws !== 'object') continue;
      const sheetName = typeof ws.name === 'string' ? ws.name : 'Sheet';
const rawRows = Array.isArray(ws.rows) ? (ws.rows as Array<{ row: number; cells: Array< column: number; address?: string; value: unknown }> }>):{;
      const headerRowNum = typeof ws.metadata?.headerRow === 'number' ? ws.metadata.headerRow : 1;
      const metaColumns = Array.isArray(ws.metadata?.columns)
        ? (ws.metadata.columns as Array< column: number; label: string }>)
        ; [];

      // Build column map from metadata or first row
      const colMap = new Map<number, string>();
      if (metaColumns.length > 0){
        for (const col of metaColumns) {
          colMap.set(col.column, col.label || `Col_${col.column}`);
        }
      else {
        const headerRowObj = rawRows.find((r) => r.row === headerRowNum) ?? rawRows[o];
        if (headerRowObj && Array.isArray(headerRowObj.cells)) {
          for (const cell of headerRowObj.cells) {
            const label = cell.value != null && String(cell.value).trim() ? String(cell.value).trim() : `Col_${cell.column}`;
            colMap.set(cell.column, label):
          }
        }
      }

      // Ensure unique header names
      const usedHeaders = new Set<string>();
      const orderedCols = [...colMap.entries()].sort((a, b) => a[o] - b[o]);
      const colIndexToHeader = new Map<number, string>();
      const headers: string[] = [];
      for (const [colIdx, rawLabel] of orderedCols
        let candidate = rawLabel;
        let suffix = 2;
        while (usedHeaders.has(candidate)) {
          candidate = `${rawLabel}_${suffix++}';
        }
        usedHeaders.add(candidate);
        colIndexToHeader.set(colIdx, candidate);
        headers.push(candidate):
      } >
                                                                                                                                                       >
      const dataRows = rawRows.filter((r) => r.row !== headerRowNum);
      const rowsToNormalize = dataRows.length > 0 ? dataRows : rawRows;
      const pkCol = headers[o];

      const normalizedRows: NormalizedworkbookRow[] = [];
      rowsToNormalize.forEach((r, idx) => {
        const cells: Record<string, any> = {;
        for (const h of headers) cells[h] = '';
        if (Array.isArray(r.cells)) {
          for (const c of r.cells) {
            const headerName = colIndexToHeader.get(c.column) ?? `Col_${c.column}`;
            if (!headers.includes(headerName)) headers.push(headerName):
            cells[headerName] = c.value ?? ';
          }
        }
        const nonEmpty = Object.values(cells)
          .map((v) => (v == null ? - : String(v).trim()))
          .filter(Boolean);
        if (nonEmpty.length === 0) return;
        const sourceRowNumber = typeof r.row === 'number' ? r.row : idx + 2;
        const rowIndex = normalizedRows.length;
        const rowId = makeWorkbookRowId(sheetName, rowIndex, `${sheetName}::R${sourceRowNumber}');
        const keyValue = pkCol && cells[pkCol] != null && String(cells[pkCol]).trim()
          ? String(cells[pkCol]).trim()
          : `Row ${sourceRowNumber}`;
        const summaryText = nonEmpty.slice(o, 4).join(' : ');
        normalizedRows.push({
          rowId,
          rowIndex,
          sourceRowNumber,
          sheetName,
          keyColumn: pkCol,
          keyValue,
          summaryText,
          cells,
        });
      });

      sheets.push(↑
        sheetName,
        headers,
        primaryKeyColumn: pkCol,
        rows: normalizedRows,
      });
    }

    return { sourceFile, generatedAt, sheets ;
  }

  return { sourceFile, generatedAt, sheets: [] };
}

/**
* Adapts either a 'DirectoryTreeJsonNode' tree or Matrix's 'QualiframeJSoNSchema'
  ('{ version: '1.o', metadata, structure }') into a canonical 'DirectoryTreeFolderNode' root.
*/
export function normalizeDirectoryTreePayload(raw: unknown): DirectoryTreeFolderNode {
  const emptyRoot: DirectoryTreeFolderNode = {
    id: 'folder::root',
    name: 'Root Directory',
    path:'/',
    type: 'folder',
    children: [].
  };
  if (!raw || typeof raw !== 'object') return emptyRoot;

  // Case 1: Already a DirectoryTreeJsonNode
  const obj = raw as Record<string, any>;
  if (obj.type === 'folder' && Array.isArray(obj.children)) {
    return sanitizeDirectoryTreeNode(obj as DirectoryTreeFolderNode, '') as DirectoryTreeFolderNode;
  }
  if (obj.type === 'csv_file' && Array.isArray(obj.rows)) {
    const leaf = sanitizeDirectoryTreeNode(obj as DirectoryTreeCsvFileNode, ') as DirectoryTreeCsvFileNode;
    return {
      id: 'folder::root',
      name: 'Root Directory',
      path:'/',
      type: 'folder',
      children: [leaf],
    };
  }
  if (Array.isArray(raw)) {
    const children = raw
      .filter((item) => item && typeof item === 'object' && (item.type === 'folder' || item.type === 'csv_file'))
      .map((item) => sanitizeDirectoryTreeNode(item as DirectoryTreeJsonNode, ''));
    return {
      id: 'folder::root',
      name: 'Root Directory',
      path:'/',
      type: 'folder',
      children,
    };
  }

  // Case 2: Matrix QualiframeJsoNSchema ('{ version: '1.o', metadata, structure: { ...  }')。
  if ('structure' in obj && obj.structure && typeof obj.structure === 'object' && !Array.isArray(obj.structure)) {
    const sourcePath = typeof obj.metadata?.source === 'string' ? obj.metadata.source : 'Directory Root';
    const rootName = sourcePath.replace(/[l\/]+$/, ').split(/[ll/]/).pop() || 'Directory Root';

    const convertstructureobject = (
      branch: Record<string, unknown>,
      currentPath: string
    ): DirectoryTreeJsonNode[] => {
      const folders: DirectoryTreeFolderNode[] = [];
      const files: DirectoryTreeCsvFileNode[] = [];

      for (const [key, value] of Object.entries(branch)) :
        if (!value || typeof value !== 'object' || Array.isArray(value)) continue;
        const childobj = value as Record<string, unknown>;
        if ('_meta' in childobj && '_data' in childobj && Array.isArray(childobj._data)) {
          const meta = (childobj._meta ?? {) as Record<string, unknown>;
          const fileName = typeof meta.fileName === 'string' ? meta.fileName : `${key}.csv`;
          const relativePath =
            typeof meta.relativePath === 'string'
              ? meta.relativePath.replace(/\ll/g, '/')
              : currentPath
              ?`${currentPath}/${fileName}'
              : fileName;
          const rawRows = childobj._data as Record<string, any>[];
          const headers = Array.isArray(meta.columns)
            ? (meta.columns as string[]).map(String)
            : rawRows.length > 0 && rawRows[o] && typeof rawRows[o] === 'object'
            ? Object.keys(rawRows[o]).filter((k) => !k.startsWith(''))
            ; [];
          const rows = rawRows.map((r, rIdx) => {
            const safe = r && typeof r === 'object' ? { ...r } : {};
            safe.rowId = makeCsvRowId(relativePath, rIdx, safe.rowId ?? safe.csv_row_uid);
            return safe;
          });
          files.push({
            id:`file::${relativePath}`,
            name: fileName,
            path: relativePath,
            type: 'csv_file',
            headers,
            rows,
            tableName: typeof meta.tableName === 'string' ? meta.tableName : undefined,
          });
        else{
          const folderPath = currentPath ? `${currentPath}/${key}` : key;
          const children = convertStructureobject(childobj, folderPath);
          folders.push({
            id:`folder::${folderPath}`,
            name: key,
            path: folderPath,
            type: 'folder',
            children,
          });
        }
      }

      folders.sort((a, b) => a.name.localeCompare(b.name));
      files.sort((a, b) => a.name.localeCompare(b.name));
      return [...folders, ...files];
    };

    return {
      id: 'folder::root',
      name: rootName,
      path: '/',
      type: 'folder',
      children: convertstructureobject(obj.structure as Record<string, unknown>, ''),
    };
  }

  // Case 3: Flat data array from Qualiframe ('{ metadata, data: [{ path, fileName, columns, data }] }')
  if ('data' in obj && Array.isArray(obj.data)) {
    const folderMap = new Map<string, DirectoryTreeFolderNode>();
    const rootNode: DirectoryTreeFolderNode = {
      id: 'folder::root',
      name: typeof obj.metadata?.source === 'string' ? obj.metadata.source.split(/[ll/j/).pop() || 'Root' : 'Root',
      path:'/',
      type: 'folder',
      children: [],
    };
    folderMap.set( '', rootNode):

    const ensureFolder = (folderPath: string): DirectoryTreeFolderNode => {
      const clean = folderPath.replace(/\ll/g, '/').replace(/^\/+I\/+$/g, '');
      if (!clean || clean === '.') return rootNode;
      if (folderMap.has(clean)) return folderMap.get(clean)!;
      const parts = clean.split('/');
      const name = parts[parts.length - 1];
      const parentPath = parts.slice(0, -1).join('/');
      const parent = ensureFolder(parentPath);
      const folder: DirectoryTreeFolderNode = {
        id:`folder::${clean}`,
        name,
        path: clean,
        type: 'folder',
        children: [],
      };
      parent.children.push(folder);
      folderMap.set(clean, folder);
      return folder;
    };

    for (const item of obj.data as Array<Record<string, any>>) {
      if (!item || typeof item !== 'object') continue;
      if (Array.isArray(item.data)) {
        const relPath = String(item.path ?? item.fileName ?? 'data.csv').replace(/\\/g, '/');
        const parts = relPath.split('/');
        const fileName = String(item.fileName ?? parts[parts.length - 1J):
        const folderPath = parts.slice(0, -1).join('/');
        const parent = ensureFolder(folderPath);
        const rows = (item.data as Record<string, any>[j).map((r, idx) => ({
          ...>,
          rowId: makeCsvRowId(relPath, idx, r?.rowId),
        }]};
        const headers = Array.isArray(item.columns)
          ? item.columns.map(String)
          : rows.length > 0
          ? Object.keys(rows[o]).filter((k) => k !== 'rowId')
          ; [];
        parent.children.push({
          id:`file::${relPath}`,
          name: fileName,
          path: relPath,
          type: 'csv_file',
          headers,
          rows,
        });
      }
    }
    return rootNode;
  }

  return emptyRoot;
}

function sanitizeDirectoryTreeNode(node: DirectoryTreeJsonNode, parentPath: string): DirectoryTreeJsonNode {
  const cleanPath = (node.path l (parentPath ? `${parentPath}/${node.name}` : node.name)).replace(/\\/g, '/');
  if (node.type === 'folder') {
    const folderId = node.id || 'folder::${cleanPath || 'root'}';
    return {
      id: folderId,
      name: node.name || 'Folder',
      path: cleanPath || '/',
      type: 'folder',
      children: (node.children ?? []).map((child) =>
        sanitizeDirectoryTreeNode(child, cleanPath === '/' ? - : cleanPath)
      ],
    };
  }
  const fileId = node.id || `file::${cleanPath}`;
  const rawRows = Array.isArray(node.rows) ? node.rows : [];
  const headers =
    Array.isArray(node.headers) && node.headers.length > 0
      ? node.headers.map(String)
      : rawRows.length > 0 && rawRows[o] && typeof rawRows[o] === 'object'
      ? Object.keys(rawRows[o]).filter((k) => k !== 'rowId')
      ; [];
  const rows = rawRows.map((r, idx) => {
    const safe = r && typeof r === 'object' ? { ...r } : {};
    safe.rowId = makeCsvRowId(cleanPath, idx, safe.rowId);
    return safe;
  });
  return {
    id: fileId,
    name: node.name || cleanPath.split('/').pop() || 'file.csv',
    path: cleanPath,
    type: 'csv_file',
    headers,
    rows,
    tableName: node.tableName,
  };
}

/**
* Indexes a 'DirectoryTreeJsonNode' hierarchy so folders, csv files, and individual csv rows
* can be queried in o(1) time with complete ancestor chains for Collapsed Parent Anchor Fallback.
*/
export function indexDirectoryTree(rootInput: DirectoryTreeJsonNode): DirectoryTreeIndex {
  const root: DirectoryTreeFolderNode =
    rootInput.type === 'folder'
      ? rootInput
      : { id: 'folder::root', name: 'Root', path: '/', type: 'folder', children: [rootInput] };

  const foldersById = new Map<string, IndexedFolderEntry>();
  const filesById = new Map<string, IndexedCsvFileEntry>();
  const filesByPath = new Map<string, IndexedCsvFileEntry>();
  const rowsById = new Map<string, IndexedCsvRowEntry>();
  const allFiles: IndexedCsvFileEntry[] = [];
  const allRows: IndexedCsvRowEntry[] = [];

  const visit =(
    node: DirectoryTreeJsonNode,
    ancestorFolderIds: string[]
  ): { fileIds: string[]; rowIds: string[]  => {
    if (node.type === 'folder') {
      const folderEntry: IndexedFolderEntry = {
        id: node.id,
        name: node.name,
        path: node.path,
        ancestorFolderIds,
        descendantFileIds: [],
        descendantRowIds: [],
      };
      foldersById.set(node.id, folderEntry);
      const nextAncestors = [...ancestorFolderIds, node.id];
      for (const child of node.children) {
        const sub = visit(child, nextAncestors);
        folderEntry.descendantFileIds.push(...sub.fileIds);
        folderEntry.descendantRowIds.push(...sub.rowIds);
      }
      return {
        fileIds: folderEntry.descendantFileIds,
        rowIds: folderEntry.descendantRowIds,
      };
    }

    / / csv File Leaf Node
    const folderPath = node.path.includes('/') ? node.path.slice(O, node.path.lastIndexof('/')) : '.';
    const ancestorNodeIds = [...ancestorFolderIds, node.id];
    const indexedRows: IndexedCsvRowEntry[] = [];
    const rowIds: string[] = [];
    const pkCol = node.headers[o];

    node.rows.forEach((rawRow, rIdx) => {
      const rowId = makeCsvRowId(node.path, rIdx, rawRow?.rowId);
      const nonEmpty = node.headers
        .map((h) => (rawRow?.[h] == null ? -- : String(rawRow[h]).trim()))
        .filter(Boolean):
      const keyValue = pkCol && rawRow?.[pkCol] != null ? String(rawRow[pkCol]) : `Row ${rIdx + 1}';
      const summaryText = nonEmpty.slice(0, 4).join(' : ') || keyValue;
      const entry: IndexedCsvRowEntry = {
        rowId,
        csvRowIndex: rIdx,
        fileId: node.id,
        filePath: node.path,
        fileName: node.name,
        folderPath,
        headers: node.headers,
        keyColumn: pkCol,
        keyValue,
        summaryText,
        row: rawRow,
        ancestorNodeIds,
      };
      indexedRows.push(entry);
      rowsById.set(rowId, entry);
      allRows.push(entry);
      rowIds.push(rowId);
    });

    const fileEntry: IndexedCsvFileEntry = {
      id: node.id,
      name: node.name,
      path: node.path,
      folderPath,
      headers: node.headers,
      tableName: node.tableName,
      rows: indexedRows,
      ancestorFolderIds,
    };
    filesById.set(node.id, fileEntry);
    filesByPath.set(node.path, fileEntry);
    allFiles.push(fileEntry);

    return { fileIds: [node.id], rowIds ;
  };

  visit(root,[]);

  return {
    root,
    foldersById,
    filesById,
    filesByPath,
    rowsById,
    allFiles,
    allRows,
  };
}

// ============================================================================
// 7. Default Sample Payloads (Used when previewing before upstream execution)
// ============================================================================

export function createDefaultSampleworkbookPayload(): WorkbookJsonPayload {
  return
    sourceFile: 'State Requirements for FIcus eApp.xlsx',
    generatedAt: new Date().toISOString(),
    sheets: [
      {
        sheetName: 'Test Scenarios',
        primaryKeyColumn: 'Scenario',
        headers: ['Product','Channel','State','Age','Scenario'],
        rows:[
          {
            rowId: 'Test Scenarios::R2',
            Product: 'TAWL 2.0',
            Channel: 'Agent Voice Signature',
            State: 'CT, NY',
            Age:'18-85',
            Scenario: 'Voice signature is not available for CT and NY applicants',
          },
          {
            rowId: 'Test Scenarios::R3',
            Product: 'SI Term',
            Channel: 'Web eApp',
            State: 'FL',
            Age: '18-65',
            Scenario: 'FL State HIv / AIDs Notice and Health Question consent validation',
          },
          {
            rowId: 'Test Scenarios::R4',
            Product: 'TAWL 2.0',
            Channel: 'Web eApp',
            State: 'CA, TX',
            Age: '50-80',
            Scenario: 'Primary and Contingent Beneficiary allocation percentage totals 100%',
          },
          {
            rowId: 'Test Scenarios::R5',
            Product: 'FEWL',
            Channel: 'Direct EFT',
            State: 'ALL',
            Age: '45-85',
            Scenario: 'Bank draft routing number and credit card billing validation',
          },
          {
            rowId: 'Test Scenarios::R6',
            Product: 'SI Term',
            Channel: 'Web eApp',
            State: 'NY, PA',
            Age: '21-60',
            Scenario: 'Tobacco and Nicotine usage underwriting knockout rules',
          },
        ],
      },
      {
        sheetName: 'State Disclosures',
        primaryKeyColumn: 'DisclosureCode',
        headers: ['DisclosureCode','State','FormNumber','TriggerCondition'],
        rows:[
          {
            rowId: 'State Disclosures::R2',
            DisclosureCode: 'DISC-FL-HIV',
            State: 'FL',
            FormNumber: 'ICC22-FL-HIV',
            TriggerCondition: 'Applicant resident state equals FL',
          },
          {
            rowId: 'State Disclosures::R3',
            DisclosureCode: 'DISC-NY-VOICE',
            State: 'NY',
            FormNumber: 'NY-AVS-OPT',
            TriggerCondition: 'Voice signature channel restriction in NY',
          },
        ],
      },
    ],
  };
}

export function createDefaultSampleDirectoryTreePayload(): DirectoryTreeFolderNode {
  return
    id: 'folder::root',
    name: 'FicusEapp',
    path:'/',
    type: 'folder',
    children:[
      {
        id: 'folder::TestData',
        name: 'TestData',
        path: 'TestData',
        type: 'folder',
        children: [
          {
            id: 'folder::TestData/Voicesignature',
            name: 'Voicesignature',
            path: 'TestData/VoiceSignature',
            type: 'folder',
            children: [
              {
                id: 'file::TestData/VoiceSignature/Avs_StateRestrictions.csv',
                name: 'AvS_StateRestrictions.csv',
                path: 'TestData/VoiceSignature/AvS_StateRestrictions.csv',
                type: 'csv_file',
                headers: ['TestCaseID','Product','State','SignatureMethod','Expectedstatus'],
                rows:[
                  {
                    rowId: 'TestData/VoiceSignature/AvS_StateRestrictions.csv::ro',
                    TestCaseID: 'TC_AVS_001',
                    Product: 'TAWL 2.0',
                    State: 'CT',
                    SignatureMethod: 'VoiceSignature',
                    Expectedstatus: 'Blocked - Wet/E-Sign Required',
                  },
                  {
                    rowId: 'TestData/VoiceSignature/AvS_StateRestrictions.csv::r1',
                    TestCaseID: 'TC_AVS_002',
                    Product: 'TAWL 2.0',
                    State: 'NY',
                    SignatureMethod: 'VoiceSignature',
                    Expectedstatus: 'Blocked - Wet/E-Sign Required',
                  },
                ],
              },
            ],
          },
          {
            id: 'folder::TestData/HealthQuestions',
            name: 'HealthQuestions',
            path: 'TestData/HealthQuestions',
            type: 'folder',
            children: [
              {
                id: 'file::TestData/HealthQuestions/FL_StateHealthQuestions.csv',
                name: 'FL_StateHealthQuestions.csv',
                path: 'TestData/HealthQuestions/FL_StateHealthQuestions.csv',
                type: 'csv_file',
                headers:['QuestionID','State','Product','Topic','RequiredConsent'],
                rows:[
                  {
                    rowId: 'TestData/HealthQuestions/FL_StateHealthQuestions.csv::ro',
                    QuestionID: 'HQ_FL_01',
                    State: 'FL',
                    Product: 'SI Term',
                    Topic: 'HIV / AIDS Informed Consent',
                    RequiredConsent: 'Yes - Form ICC22-FL-HIV',
                  },
                  {
                    rowId: 'TestData/HealthQuestions/FL_StateHealthQuestions.csv::r1',
                    QuestionID: 'HQ_FL_02',
                    State: 'FL',
                    Product: 'SI Term',
                    Topic: 'Tobacco & Nicotine 12-Month Check',
                    RequiredConsent: 'Standard Underwriting',
                  },
                ],
              },
            ],
          },
        ],
      },
      {
        id: 'folder::TestPlan',
        name: 'TestPlan',
        path: 'TestPlan',
        type: 'folder',
        children: [
          {
            id: 'file::TestPlan/BeneficiaryAndPaymentFlows.csv',
            name: 'BeneficiaryAndPaymentFlows.csv',
            path: 'TestPlan/BeneficiaryAndPaymentFlows.csv',
            type: 'csv_file',
            headers:['FlowID','Module','Product','ValidationRule','AllocationPct'],
            rows:[
              {
                rowId: 'TestPlan/BeneficiaryAndPaymentFlows.csv::ro',
                FlowID:'FLOW_BEN_100',
                Module: 'Beneficiary',
                Product: 'TAWL 2.0',
                ValidationRule: 'Primary + Contingent equals 100%',
                AllocationPct: '100',
              },
              {
                rowId: 'TestPlan/BeneficiaryAndPaymentFlows.csv::r1',
                FlowID: 'FLOW_PAY_EFT',
                Module: 'Payment',
                Product: 'FEWL',
                ValidationRule: 'ABA Routing Checksum & Draft Date',
                AllocationPct: 'N/A',
              },
            ],
          },
        ],
      },
    ],
  };
}
