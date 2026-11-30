import React, { useMemo, useState } from 'react';
import {
  ArrowDownToLine,
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  Database,
  Download,
  FileSpreadsheet,
  FolderTree,
  GitBranch,
  Link2,
  Settings2,
} from 'lucide-react';
import { NODE_HEIGHT, NODE_WIDTH } from '../dag/layout.js';
import type {
  NodeArtifactSummary,
  NodeExecutionStatus,
  ProcessTraceEvent,
  WorkflowNodeDefinition,
} from '../dag/types.js';
import { databaseTooltip, type NodeDatabaseDetails } from '../dag/NodeDatabaseInspector.js';
import { nodeType, type GraphEdge } from '../../workflow-model.js';
import {
  createDefaultSampleDirectoryTreePayload,
  createDefaultSampleWorkbookPayload,
  indexDirectoryTree,
  normalizeDirectoryTreePayload,
  normalizeWorkbookPayload,
  type DirectoryTreeJsonNode,
  type MappingSummaryMetrics,
  type RowMappingLink,
  type WorkbookJsonPayload,
  type WorkbookToDirectoryMapperConfig,
  type WorkbookToDirectoryMapperOutputPayload,
} from '../types/workbookTreeMapping.types.js';
import {
  computeMappingMetrics,
  generateAzureDevOpsWikiMarkdown,
} from '../hooks/useWorkbookTreeMappingReducer.js';
import { WorkbookToTreeMappingModal } from './WorkbookToTreeMappingModal.js';

export interface WorkbookToDirectoryMapperNodeProps {
  definition: WorkflowNodeDefinition;
  artifact?: NodeArtifactSummary;
  config?: WorkbookToDirectoryMapperConfig & Record<string, unknown>;
  connectedEdges?: GraphEdge[];
  workbookPayload?: WorkbookJsonPayload | Record<string, any> | null;
  directoryTreePayload?: DirectoryTreeJsonNode | Record<string, any> | null;
  x: number;
  y: number;
  status: NodeExecutionStatus;
  error: string | null;
  latestTrace?: ProcessTraceEvent | null;
  selected: boolean;
  onSelect: (nodeId: string) => void;
  onConfigure?: (nodeId: string) => void;
  onConfigSaved?: (
    nodeId: string,
    config: Record<string, unknown>,
    outputPayload?: WorkbookToDirectoryMapperOutputPayload
  ) => void;
  onDragStart: (nodeId: string, clientX: number, clientY: number) => void;
  onOutput: (nodeId: string) => void;
  onInput: (nodeId: string, portId: string, sourceId?: string) => void;
  onRemove: (nodeId: string) => void;
  database?: NodeDatabaseDetails;
  onDatabase?: (nodeId: string) => void;
  resultsTargets?: Array<{ id: string; name: string }>;
  onResults?: (tabId: string) => void;
}

export const WorkbookToDirectoryMapperNode: React.FC<WorkbookToDirectoryMapperNodeProps> = ({
  definition,
  config = {},
  connectedEdges = [],
  workbookPayload,
  directoryTreePayload,
  x,
  y,
  status,
  error,
  latestTrace,
  selected,
  onSelect,
  onConfigure,
  onConfigSaved,
  onDragStart,
  onOutput,
  onInput,
  onRemove,
  database,
  onDatabase,
  resultsTargets = [],
  onResults,
}) => {
  const [detailsExpanded, setDetailsExpanded] = useState(false);
  const [internalModalOpen, setInternalModalOpen] = useState(false);
  const [exportedFeedback, setExportedFeedback] = useState(false);

  const typeDef = useMemo(() => {
    try {
      return nodeType(definition.type ?? definition.id);
    } catch {
      return {
        id: 'workbook-to-directory-mapper',
        label: 'Workbook to Directory Mapper',
        telemetry: 'worksheets' as const,
        inputs: [
          { id: 'workbook', label: 'workbook', accepts: ['workbook' as const, 'json' as const], optional: true },
          { id: 'directoryTree', label: 'directoryTree', accepts: ['directory-structure' as const, 'json' as const], optional: true },
        ],
        outputs: [{ id: 'output', label: 'output', accepts: ['json' as const], multiple: true }],
      };
    }
  }, [definition.type, definition.id]);

  // Determine connection status for Upstream Input A (Workbook JSON) & Input B (Directory CSV Tree JSON)
  const workbookEdge = useMemo(
    () =>
      connectedEdges.find(
        (e) => e.target === definition.id && (e.targetPort === 'workbook' || e.targetPort === 'primary')
      ),
    [connectedEdges, definition.id]
  );

  const directoryEdge = useMemo(
    () =>
      connectedEdges.find(
        (e) => e.target === definition.id && (e.targetPort === 'directoryTree' || e.targetPort === 'lookup')
      ),
    [connectedEdges, definition.id]
  );

  const isWorkbookConnected = Boolean(workbookEdge || workbookPayload || (definition.dependencies?.length ?? 0) >= 1);
  const isDirectoryConnected = Boolean(directoryEdge || directoryTreePayload || (definition.dependencies?.length ?? 0) >= 2);

  const links: RowMappingLink[] = useMemo(
    () => (Array.isArray(config.links) ? (config.links as RowMappingLink[]) : []),
    [config.links]
  );

  // Compute live summary metrics from persisted config or current payloads
  const summaryMetrics: MappingSummaryMetrics = useMemo(() => {
    if (config.metrics && typeof config.metrics === 'object' && 'totalLinks' in config.metrics) {
      return {
        ...(config.metrics as MappingSummaryMetrics),
        totalLinks: links.length,
      };
    }
    const wb = normalizeWorkbookPayload(workbookPayload ?? createDefaultSampleWorkbookPayload());
    const tree = indexDirectoryTree(
      normalizeDirectoryTreePayload(directoryTreePayload ?? createDefaultSampleDirectoryTreePayload())
    );
    return computeMappingMetrics(wb, tree, links);
  }, [config.metrics, workbookPayload, directoryTreePayload, links]);

  const perSheetSummary = useMemo(() => {
    const map = new Map<string, number>();
    for (const l of links) {
      map.set(l.sourceSheet, (map.get(l.sourceSheet) ?? 0) + 1);
    }
    return [...map.entries()];
  }, [links]);

  const targetedFilesList = useMemo(() => {
    const map = new Map<string, number>();
    for (const l of links) {
      const name = l.targetFileName || l.targetFilePath.split('/').pop() || l.targetFilePath;
      map.set(name, (map.get(name) ?? 0) + 1);
    }
    return [...map.entries()].slice(0, 4);
  }, [links]);

  const handleOpenConfigure = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (onConfigure) {
      onConfigure(definition.id);
    } else {
      setInternalModalOpen(true);
    }
  };

  const handleExportDevOpsMarkdown = async (e: React.MouseEvent) => {
    e.stopPropagation();
    let md = typeof config.azureDevOpsWikiMarkdown === 'string' ? config.azureDevOpsWikiMarkdown : '';
    if (!md) {
      const wb = normalizeWorkbookPayload(workbookPayload ?? createDefaultSampleWorkbookPayload());
      const tree = indexDirectoryTree(
        normalizeDirectoryTreePayload(directoryTreePayload ?? createDefaultSampleDirectoryTreePayload())
      );
      md = generateAzureDevOpsWikiMarkdown(wb, tree, links);
    }

    try {
      await navigator.clipboard?.writeText(md);
    } catch {
      // ignore clipboard restriction
    }

    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${definition.id}-devops-wiki-lineage.md`;
    a.click();
    URL.revokeObjectURL(url);

    setExportedFeedback(true);
    setTimeout(() => setExportedFeedback(false), 2000);
  };

  return (
    <>
      <div
        className={`dag-node dag-node-${status} wb-mapper-dag-node ${
          selected ? 'dag-node-selected' : ''
        } ${detailsExpanded ? 'is-expanded' : ''}`}
        style={{
          left: x,
          top: y,
          width: NODE_WIDTH + 30,
          minHeight: NODE_HEIGHT,
          height: 'auto',
        }}
        title="Drag to reposition, click Configure to open the 1:N Workbook-to-Directory Mapping Surface"
        onClick={() => onSelect(definition.id)}
        data-node-type={definition.type ?? definition.id}
        data-node-label={definition.label}
        data-testid={`wb-mapper-node-${definition.id}`}
      >
        {/* Node Header */}
        <div
          className="dag-node-header dag-node-drag-handle"
          onMouseDown={(e) => {
            e.preventDefault();
            onDragStart(definition.id, e.clientX, e.clientY);
          }}
        >
          <span className={`dag-node-heatlamp dag-node-heatlamp-${status}`} title={`Status: ${status}`} />
          <GitBranch size={14} className="wb-node-header-icon" />
          <span className="dag-node-title">{definition.label}</span>
          {onDatabase && (
            <button
              type="button"
              className="dag-database-button"
              aria-label={`Open SQLite source for ${definition.label}`}
              title={databaseTooltip(database)}
              onMouseDown={(event) => event.stopPropagation()}
              onClick={(event) => {
                event.stopPropagation();
                onDatabase(definition.id);
              }}
            >
              <Database size={14} />
            </button>
          )}
        </div>

        {/* Upstream Connection Status Indicators */}
        <div className="wb-node-upstream-status-grid">
          <div
            className={`wb-upstream-pill ${isWorkbookConnected ? 'is-connected' : 'is-disconnected'}`}
            title={
              workbookEdge
                ? `Connected to ${workbookEdge.source}`
                : 'Upstream Input A: Workbook JSON (Convert Workbook to JSON)'
            }
          >
            <FileSpreadsheet size={11} />
            <span>Input A: Workbook</span>
            <strong>{isWorkbookConnected ? workbookEdge?.source ?? 'Ready' : 'Unlinked'}</strong>
          </div>
          <div
            className={`wb-upstream-pill ${isDirectoryConnected ? 'is-connected' : 'is-disconnected'}`}
            title={
              directoryEdge
                ? `Connected to ${directoryEdge.source}`
                : 'Upstream Input B: Directory CSV Tree JSON (Qualiframe Scanner)'
            }
          >
            <FolderTree size={11} />
            <span>Input B: CSV Tree</span>
            <strong>{isDirectoryConnected ? directoryEdge?.source ?? 'Ready' : 'Unlinked'}</strong>
          </div>
        </div>

        {/* Live Summary Badges */}
        <div className="wb-node-metrics-badges">
          <span className="wb-node-metric-badge wb-badge-sheets" title="Total Sheets Linked">
            Sheets: <strong>{summaryMetrics.totalSheetsLinked}/{summaryMetrics.totalSheets}</strong>
          </span>
          <span className="wb-node-metric-badge wb-badge-files" title="Total CSV Files Targeted">
            CSVs: <strong>{summaryMetrics.totalCsvFilesTargeted}/{summaryMetrics.totalCsvFiles}</strong>
          </span>
          <span className="wb-node-metric-badge wb-badge-links" title="Total 1:N Row Links">
            <Link2 size={10} /> <strong>{summaryMetrics.totalLinks}</strong> 1:N Links
          </span>
          <span
            className="wb-node-metric-badge wb-badge-orphans"
            title="Unmapped Workbook Rows / Unmapped CSV Files"
          >
            Unmapped: <strong>{summaryMetrics.unmappedWorkbookRows}R / {summaryMetrics.unmappedCsvFiles}F</strong>
          </span>
        </div>

        {/* Expandable Summary Details (Dynamically Resizes Card) */}
        <div className="wb-node-expand-row">
          <button
            type="button"
            className="wb-node-expand-toggle"
            onClick={(e) => {
              e.stopPropagation();
              setDetailsExpanded((prev) => !prev);
            }}
          >
            {detailsExpanded ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
            <span>{detailsExpanded ? 'Hide 1:N Details' : 'Expand 1:N Summary'}</span>
          </button>
        </div>

        {detailsExpanded && (
          <div className="wb-node-expanded-details" onClick={(e) => e.stopPropagation()}>
            {links.length === 0 ? (
              <div className="wb-node-details-empty">
                No 1:N row links configured yet. Click <strong>Configure</strong> to open the interactive mapping canvas.
              </div>
            ) : (
              <>
                <div className="wb-node-details-section">
                  <div className="wb-node-details-label">Linked Sheets (1 Side):</div>
                  {perSheetSummary.map(([sheet, count]) => (
                    <div key={sheet} className="wb-node-details-item">
                      <span>{sheet}</span>
                      <strong>{count} link(s)</strong>
                    </div>
                  ))}
                </div>
                <div className="wb-node-details-section">
                  <div className="wb-node-details-label">Targeted CSV Files (N Side):</div>
                  {targetedFilesList.map(([file, count]) => (
                    <div key={file} className="wb-node-details-item">
                      <span title={file}>{file}</span>
                      <strong>{count} row(s)</strong>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>
        )}

        {latestTrace && (
          <div className={`dag-node-trace dag-node-trace-${latestTrace.level}`} title={latestTrace.message}>
            {latestTrace.level.toUpperCase()}: {latestTrace.message}
          </div>
        )}
        {status === 'failed' && error && <div className="dag-node-error">{error}</div>}

        {/* Action Buttons: Prominent Configure + Quick Export DevOps Markdown + Remove */}
        <div className="wb-node-actions-bar">
          <button
            type="button"
            className="dag-node-configure-btn wb-node-configure-primary"
            title="Open the interactive Workbook-to-Directory 1:N Mapping Surface Modal"
            onClick={handleOpenConfigure}
            data-testid="wb-mapper-configure-btn"
          >
            <Settings2 size={12} />
            <span>Configure</span>
          </button>

          {links.length > 0 && (
            <button
              type="button"
              className="dag-node-configure-btn wb-node-export-md-btn"
              title="Export Azure DevOps Wiki Markdown with Mermaid 1:N Lineage Diagram"
              onClick={(e) => void handleExportDevOpsMarkdown(e)}
              data-testid="wb-mapper-export-md-btn"
            >
              {exportedFeedback ? <Check size={11} /> : <Download size={11} />}
              <span>{exportedFeedback ? 'Exported!' : 'Export DevOps Markdown'}</span>
            </button>
          )}

          <button
            type="button"
            className="dag-node-configure-btn"
            title="Remove node and its connections"
            onClick={(event) => {
              event.stopPropagation();
              onRemove(definition.id);
            }}
          >
            Remove
          </button>
        </div>

        {resultsTargets.length > 0 && onResults && (
          <div className="dag-result-targets">
            {resultsTargets.map((target) => (
              <button
                key={target.id}
                type="button"
                title={`Output to Results / ${target.name}`}
                onClick={(event) => {
                  event.stopPropagation();
                  onResults(target.id);
                }}
              >
                <ArrowDownToLine size={11} />
                <span>Results / {target.name}</span>
              </button>
            ))}
          </div>
        )}

        {/* Input & Output Ports */}
        <div className="dag-input-ports">
          {typeDef.inputs.map((port) => (
            <button
              key={port.id}
              type="button"
              className="dag-port"
              title={`Connect input: ${port.label}`}
              onClick={(event) => {
                event.stopPropagation();
                onInput(definition.id, port.id);
              }}
              onDragOver={(event) => event.preventDefault()}
              onDrop={(event) => {
                event.preventDefault();
                event.stopPropagation();
                onInput(definition.id, port.id, event.dataTransfer.getData('matrix/source'));
              }}
            >
              {port.label}
            </button>
          ))}
        </div>

        <button
          type="button"
          className="dag-port dag-output-port"
          title="Drag to an input, or click output then input. Supports fan-out."
          draggable
          onDragStart={(event) => {
            event.stopPropagation();
            event.dataTransfer.setData('matrix/source', definition.id);
          }}
          onClick={(event) => {
            event.stopPropagation();
            onOutput(definition.id);
          }}
        >
          Output
        </button>
      </div>

      {internalModalOpen && (
        <WorkbookToTreeMappingModal
          nodeId={definition.id}
          label={definition.label}
          workbookPayload={workbookPayload}
          directoryTreePayload={directoryTreePayload}
          initialConfig={config}
          onClose={() => setInternalModalOpen(false)}
          onSave={(id, nextCfg, outputPayload) => {
            onConfigSaved?.(id, nextCfg, outputPayload);
            setInternalModalOpen(false);
          }}
        />
      )}
    </>
  );
};
