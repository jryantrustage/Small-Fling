import React from 'react';
import type { ArtifactCount, NodeArtifactSummary, NodeExecutionStatus, ProcessTraceEvent, WorkflowNodeDefinition, WorkItemCacheStatus } from './types';
import { NODE_HEIGHT, NODE_WIDTH } from './layout';
import { nodeType } from '../../workflow-model';
import { ArrowDownToLine, Database } from 'lucide-react';
import { databaseTooltip, type NodeDatabaseDetails } from './NodeDatabaseInspector';

interface DagNodeProps {
  definition: WorkflowNodeDefinition;
  artifact?: NodeArtifactSummary;
  config?: Record<string, unknown>;
  cache?: WorkItemCacheStatus | null;
  x: number;
  y: number;
  status: NodeExecutionStatus;
  error: string | null;
  wiqlCount: number | null;
  latestTrace: ProcessTraceEvent | null;
  selected: boolean;
  onSelect: (nodeId: string) => void;
  onConfigure: (nodeId: string) => void;
  onDragStart: (nodeId: string, clientX: number, clientY: number) => void;
  onOutput: (nodeId: string) => void;
  onInput: (nodeId: string, portId: string, sourceId?: string) => void;
  onRemove: (nodeId: string) => void;
  database?: NodeDatabaseDetails;
  onDatabase: (nodeId: string) => void;
  resultsTargets: Array<{ id: string; name: string }>;
  onResults: (tabId: string) => void;
}

const rows = (items: ArtifactCount[] | undefined, limit: number, format: (item: ArtifactCount) => string) =>
  (items ?? []).slice(0, limit).map((item) => <div key={item.name} className="dag-node-telemetry-row" title={format(item)}>{format(item)}</div>);
const fmt = (value: number) => value.toLocaleString();
function ago(iso?: string | null): string {
  if (!iso) return '';
  const minutes = Math.round((Date.now() - Date.parse(iso)) / 60000);
  if (!Number.isFinite(minutes)) return '';
  return minutes < 1 ? 'just now' : minutes < 60 ? `${minutes}m ago` : minutes < 2880 ? `${Math.round(minutes / 60)}h ago` : `${Math.round(minutes / 1440)}d ago`;
}

/** Card telemetry derived from the instance's self-describing artifact; cache-backed kinds also show the local work item store. */
function renderTelemetry(definition: WorkflowNodeDefinition, artifact: NodeArtifactSummary | undefined, config: Record<string, unknown>, cache: WorkItemCacheStatus | null | undefined, wiqlCount: number | null): React.ReactNode {
  const details = artifact?.details ?? {};
  const live = wiqlCount !== null ? <div className="dag-node-telemetry-live">Test query: {fmt(wiqlCount)} in scope</div> : null;
  const when = artifact?.createdAt ? <div className="dag-node-telemetry-meta">Last output {ago(artifact.createdAt)}</div> : null;
  switch (definition.telemetry) {
    case 'workItemFetch':
      return <div className="dag-node-telemetry">
        <div>{cache ? `${fmt(cache.workItemCount)} cached work item(s)` : 'Cache status loading...'}</div>
        {live}
        <div className={`dag-node-badge ${config.enabled ? 'dag-node-badge-live' : 'dag-node-badge-cache'}`}>{config.enabled ? `Fetch from ADO${config.incrementalUpdates === false ? ' (full)' : ' (incremental)'}` : 'Cached only - ADO fetch off'}</div>
        {artifact && <div className="dag-node-telemetry-row">Last run: {fmt(artifact.count)} id(s) fetched</div>}
        {rows(cache?.workItemsByType, 2, (row) => `${row.name}: ${fmt(row.count)}`)}
        {cache?.watermarks[definition.id] && <div className="dag-node-telemetry-meta" title="Incremental ChangedDate watermark">Synced through {new Date(cache.watermarks[definition.id]!).toLocaleString()}</div>}
      </div>;
    case 'contentSync':
      if (!details.topPhrases) return <div className="dag-node-telemetry">
        <div>{cache ? `${fmt(cache.workItemCount)} work item(s) stored` : 'Cache status loading...'}</div>
        {cache && <div>{fmt(cache.mediaAssetCount)} image(s) extracted</div>}
        {artifact && <div className="dag-node-telemetry-row">Last run: {fmt(details.workItems ?? artifact.count)} refreshed</div>}
        {rows(cache?.workItemsByType, 2, (row) => `${row.name}: ${fmt(row.count)}`)}
      </div>;
      break;
    default:
      break;
  }
  if (!artifact) return <div className="dag-node-telemetry-empty">No output for this instance yet</div>;
  if (details.worksheets) {
    const totalRows = details.worksheets.reduce((sum, sheet) => sum + sheet.count, 0);
    return (
      <div className="dag-node-telemetry">
        {details.sourceFile && <div className="dag-node-telemetry-source" title={details.sourceFile}>{details.sourceFile.split(/[\\/]/).pop()}</div>}
        <div>{details.worksheets.length} worksheet(s) · {fmt(totalRows)} row(s)</div>
        {rows([...details.worksheets].sort((a, b) => b.count - a.count), 3, (sheet) => `${sheet.name}: ${fmt(sheet.count)} rows`)}
        {when}
      </div>
    );
  }
  if (details.topPhrases) {
    return <div className="dag-node-telemetry">
      <div>{fmt(details.workItems ?? 0)} work item(s) matched · {fmt(artifact.count)} match(es)</div>
      {definition.telemetry === 'phraseMatches' && live}
      {rows(details.topPhrases, definition.telemetry === 'matchCount' ? 1 : 3, (row) => `"${row.name}": ${fmt(row.count)}`)}
      {when}
    </div>;
  }
  if (details.phrases !== undefined) {
    return <div className="dag-node-telemetry">
      <div>{fmt(artifact.count)} search phrase(s){details.phrases !== artifact.count ? ` · ${fmt(details.phrases)} unique` : ''}</div>
      {rows(details.phraseSources, 3, (row) => `${row.name}: ${fmt(row.count)}`)}
      {when}
    </div>;
  }
  if (details.outputs) {
    return <div className="dag-node-telemetry">
      <div>{details.outputs.length} routed output(s)</div>
      {rows(details.outputs, 3, (row) => `${row.name.length > 22 ? `${row.name.slice(0, 22)}…` : row.name}: ${fmt(row.count)}`)}
      {when}
    </div>;
  }
  return <div className="dag-node-telemetry" title={`Output revision ${artifact.revision}`}>
    <div>{artifact.types.join(' | ') || 'empty'}: {fmt(artifact.count)} element(s)</div>
    {details.workItems !== undefined && <div className="dag-node-telemetry-row">{fmt(details.workItems)} work item(s)</div>}
    {when}
  </div>;
}

export const DagNode: React.FC<DagNodeProps> = ({ definition, artifact, config = {}, cache, x, y, status, error, wiqlCount, latestTrace, selected, onSelect, onConfigure, onDragStart, onOutput, onInput, onRemove, database, onDatabase, resultsTargets, onResults }) => {
  const type = nodeType(definition.type ?? definition.id);
  const displayLabel =
    (definition.type === 'tab-data-table-result' || definition.type === 'adhoc-query-view') &&
    typeof config.tabName === 'string' &&
    config.tabName.trim()
      ? config.tabName.trim()
      : definition.label;
  return (
    <div className={`dag-node dag-node-${status} ${selected ? 'dag-node-selected' : ''}`} style={{ left: x, top: y, width: NODE_WIDTH, minHeight: NODE_HEIGHT }} title="Drag to reposition, click Configure to edit" onClick={() => onSelect(definition.id)} data-node-type={definition.type ?? definition.id} data-node-label={definition.label} data-tour-id='DagNode:DagNode:div:drag-to-reposition-click'>
      <div className="dag-node-header dag-node-drag-handle" onMouseDown={(e) => { e.preventDefault(); onDragStart(definition.id, e.clientX, e.clientY); }} data-tour-id='DagNode:DagNode:div:div'>
        <span className={`dag-node-heatlamp dag-node-heatlamp-${status}`} title={`Status: ${status}`} />
        <span className="dag-node-title">{displayLabel}</span>
        <button type="button" className="dag-database-button" aria-label={`Open SQLite source for ${displayLabel}`} title={databaseTooltip(database)} onMouseDown={event => event.stopPropagation()} onClick={event => { event.stopPropagation(); onDatabase(definition.id); }} data-tour-id='DagNode:DagNode:button:open-sqlite-source-for'><Database size={14} /></button>
      </div>
      {renderTelemetry(definition, artifact, config, cache, wiqlCount)}
      {latestTrace && (
        <div className={`dag-node-trace dag-node-trace-${latestTrace.level}`} title={latestTrace.message}>
          {latestTrace.level.toUpperCase()}: {latestTrace.message}
        </div>
      )}
      {status === 'failed' && error && <div className="dag-node-error">{error}</div>}
      <button className="dag-node-configure-btn" title={definition.type === 'adhoc-query-view' || definition.type === 'tab-data-table-result' ? `Results / ${displayLabel}` : 'Configure node'} onClick={(e) => { e.stopPropagation(); onConfigure(definition.id); }} data-tour-id='DagNode:DagNode:button:configure-node'>{definition.type === 'adhoc-query-view' ? 'Configure Results' : 'Configure'}</button>
      <button className="dag-node-configure-btn" title="Remove node and its connections" onClick={(event) => { event.stopPropagation(); onRemove(definition.id); }} data-tour-id='DagNode:DagNode:button:remove-node-and-its-conn'>Remove</button>
      {resultsTargets.length > 0 && <div className="dag-result-targets">{resultsTargets.map(target => <button key={target.id} type="button" title={`Output to Results / ${target.name}`} onClick={event => { event.stopPropagation(); onResults(target.id); }} data-tour-id='DagNode:DagNode:button:output-to-results'><ArrowDownToLine size={11} /><span>Results / {target.name}</span></button>)}</div>}
      <div className="dag-input-ports">
        {type.inputs.map((port) => (
          <button
            key={port.id}
            className="dag-port"
            title={`Connect input: ${port.label}`}
            onClick={(event) => { event.stopPropagation(); onInput(definition.id, port.id); }}
            onDragOver={(event) => event.preventDefault()}
            onDrop={(event) => { event.preventDefault(); event.stopPropagation(); onInput(definition.id, port.id, event.dataTransfer.getData('matrix/source')); }}
            data-tour-id='DagNode:DagNode:button:connect-input'
          >
            {port.label}
          </button>
        ))}
      </div>
      <button className="dag-port dag-output-port" title="Drag to an input, or click output then input. Supports fan-out." draggable onDragStart={(event) => { event.stopPropagation(); event.dataTransfer.setData('matrix/source', definition.id); }} onClick={(event) => { event.stopPropagation(); onOutput(definition.id); }} data-tour-id='DagNode:DagNode:button:drag-to-an-input-or-clic'>Output</button>
    </div>
  );
};
