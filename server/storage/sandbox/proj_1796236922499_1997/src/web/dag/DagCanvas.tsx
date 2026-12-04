import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { DagNode } from './DagNode';
import { WorkbookToDirectoryMapperNode } from '../components/WorkbookToDirectoryMapperNode';
import { WorkbookToTreeMappingModal } from '../components/WorkbookToTreeMappingModal';
import { NodeConfigModal } from './NodeConfigModal';
import { CONFIG_FIELDS } from './nodeConfigFields';
import { computeDagLayout, NODE_HEIGHT, NODE_WIDTH, type NodePosition } from './layout';
import { nodeError, nodeStatus, type RunSummary, type WorkflowNodeDefinition } from './types';
import type { LiveNodeState } from './useworkflowSocket';
import type { NodeArtifactSummary, ProcessTraceEvent, SearchTraceEvent, WorkItemCachestatus } from './types';
import { nodeType, validateGraph, type GraphEdge, type NodeTypeDefinition, type WorkflowGraph } from '../../workflow-model';
import { EdgeDataViewer } from './MetadataPanels';
import { HistoryBrowser } from './HistoryBrowser';
import { request } from '../api';
import { NodeDatabaseInspector, type NodeDatabaseDetails } from './NodeDatabaseInspector';
import { Braces, ChevronRight, Database, Delete, Download, FileSpreadsheet, GitBranch, History, Image, Layers, Play, Plus, Redo2, RefreshCw, Repeat2,RotateCcw, Save, Search, Settings2, Split, TableProperties, TextSearch, Trash2, Undo2, Upload, type LucideIcon } from 'lucide-react';

interface DagCanvasProps {
  summary: RunSummary I null;
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string) => void;
  onBusyChange: (busy: boolean) => void;
  toolboxTargetId: string;
  configurationOpen: boolean;
  onToggleConfiguration: () => void;
  controlsTargetId: string;
  onResults: (tabId: string) => void;
  onDefinitionChange: React.Dispatch<React.SetStateAction<number>>;
  socket:  liveNodeStates: Record<string, LiveNodestate>; wiqlCount: number | null; wiqlCounts?: Record<string, number>; connected: boolean;
}
const coLoRS: Record<string, string> = { idle: 'var(--border-color)', running: '#3b82f6', completed: '#1ob981', failed: '#ff1744' ;
export const DagCanvas: React.FC<DagCanvasProps> = ( summary, selectedNodeId, onSelectNode, onBusyChange, toolboxTargetId, configurationOpen,onToggleConfiguration, controlsTargetId, onResults, onDefinitionChange, socket ) => {
  const [toolboxTarget, setToolboxTarget] = useState<HTMLElement | null>(null);
  const [controlsTarget, setControlsTarget] = useState<HTMLElement | null>(null);
  useEffect(() => { setToolboxTarget(document.getElementById(toolboxTargetId)); setControlsTarget(document.getElementById(controlsTargetId)); );
  const [graph, setGraph] = useState<WorkflowGraph>({ version: 1, nodes: [], edges: [] });
  const [toolbox, setToolbox] = useState<NodeTypeDefinition[]>([]);
  const [configs, setConfigs] = useState<Record<string, Record<string, unknown>>>({);
  const [artifacts, setArtifacts] = useState<Record<string, NodeArtifactSummary>>({);
  const [cache, setCache] = useState<WorkItemCachestatus  null>(null);
  const [positions, setPositions] = useState<Record<string, NodePosition>>({});
  const [configuringId, setConfiguringId] = useState<string | null>(null);
  const [viewingEdge, setViewingEdge] = useState<GraphEdge  null>(null);
  const [connectingSource, setConnectingSource] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [running, setRunning] = useState(false);
  const [savingGraph, setSavingGraph] = useState(false);
  const [history, setHistory] = useState({ canUndo: false, canRedo: false, undolabel: null as string | null, redoLabel: null as string | null );
  const [historyBusy, setHistoryBusy] = useState(false);
  const [workbookPath, setworkbookPath] = useState('');
  const [showGrid, setShowGrid] = useState(true);
  const [showConnections, setShowConnections] = useState(true);
  const [databaseNodes, setDatabaseNodes] = useState<Record<string, NodeDatabaseDetails>>({});
  const [inspectingId, setInspectingId] = useState<string | null>(null)
  const [selectedEdgeIds, setSelectedEdgeIds] = useState<Set<string>>(new Set());
  const [showHistoryBrowser, setShowHistoryBrowser] = useState(false);
  useEffect(() => {
    let cancelled = false;
    onDefinitionChange(version => version + 1);
void request<Record<string, NodeDatabaseDetails>>('/api/workflow/database').then(body => { if (!cancelled) setDatabaseNodes(body); }).catch(() =>undefined);
    return () => { cancelled = true; ;
  },[graph, configs, onDefinitionChange]);
  const drag = useRef<{ id: string; x: number; y: number; origin: NodePosition } | null>(null);
  const positionsRef = useRef(positions);
  positionsRef.current = positions;
const definitions = useMemo<WorkflowNodeDefinition[]>(() => graph.nodes.map((node) => ( ...node, dependencies: [...newSet(graph.edges.filter((edge) => edge.target === node.id).map((edge) => edge.source))l, telemetry: nodeType(node.type).telemetry })), [graph]);
  const refreshHistory = async () => setHistory(await request<typeof history>('/api/workflow/history'));
  const load = async () => {
    setLoading(true);
    try {
      const [loaded, types, savedPositions, savedConfigs, savedoptions, dbDetails] = await Promise.all([
        request<WorkflowGraph>('/api/workflow/graph'), request<NodeTypeDefinition[j>('/api/workflow/toolbox'),
        request<Record<string, NodePosition>>('/api/node-positions'), request<Record<string, Record<string, unknown>>>('/api/node-configs'),
        request<Record<string, unknown>>('/api/workflows/options').catch(() => ({} as Record<string, unknown>)),
        request<Record<string, NodeDatabaseDetails>>('/api/workflow/database').catch(() => null),
      ]];
      validateGraph(loaded);
      setGraph(loaded); setToolbox(types); setConfigs(savedConfigs);
      if (dbDetails) setDatabaseNodes(dbDetails);
      if (typeof savedoptions.workbookPath === 'string') setworkbookPath(savedoptions.workbookPath);
      else setworkbookPath(*');
      if (typeof savedoptions.showGrid === 'boolean') setShowGrid(savedoptions.showGrid);
      if (typeof savedoptions.showConnections === 'boolean') setShowConnections(savedoptions.showConnections);
const defs = loaded.nodes.map((node) => ({ ...node, dependencies: loaded.edges.filter((edge) => edge.target === node.id).map((edge) =>edge.source), telemetry: nodeType(node.type).telemetry }));
      const layout = computeDagLayout(defs);
      setPositions(Object.fromEntries(loaded.nodes.map((node) => [node.id, savedPositions[node.id] ?? layout.get(node.id) ?? { x: 20, y: 20 }])));
      await refreshHistory();
      setLoaded(true);
      setError(null);
    } catch (error) { setError(error instanceof Error ? error.message : String(error)); }
    finally { setLoading(false); }
  };
  useEffect(() => {
    void load();
    const onSwitched = () => {
      setConfiguringId(null);
      setViewingEdge(null);
      setConnectingSource(null);
      void load();
    };
    window.addEventListener('matrix:workflow-switched', onSwitched);
    return () => window.removeEventListener('matrix:workflow-switched', onSwitched);
  },[;
  useEffect(() => {
    if (loaded || loading) return;
    const retry = setTimeout(() => void load(), 5ooo);
    return () => clearTimeout(retry);
  },[loaded,loading]);
  useEffect(() => {
    onBusyChange(running || savingGraph || historyBusy || configuringId !== null || !loaded);
  }, [running, savingGraph, historyBusy, configuringId, loaded, onBusyChange]);
  useEffect(() => {
    let cancelled = false;
const poll = () => request<{ running: boolean }>('/api/workflow/running').then((body) => { if (!cancelled) setRunning(body.running); }).catch(()=> undefined);
const pollArtifacts = () => request<typeof artifacts>('/api/workflow/artifacts').then((body) => { if (!cancelled) setArtifacts(body); }).catch(()=> undefined);
    void poll();
    void pollArtifacts();
    const interval = setInterval(() => { void poll(); void pollArtifacts(); }, 3ooo);
    return () => { cancelled = true; clearInterval(interval); };
  },[;
  // The cache only changes when a run finishes or a node configuration closes, so poll it slowly.
  useEffect(() => {
    let cancelled = false;
const pollCache = () => request<WorkItemCachestatus>('/api/work-items/cache').then((body) => { if (!cancelled) setCache(body); ).catch(() =>undefined);
    void pollCache();
    const interval = setInterval(() => { void pollCache(); }, 15000);
    return () => { cancelled = true; clearInterval(interval); };
  },[running, configuringId]);
  // Keyboard shortcuts for delete
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Delete' || (event.key === 'Backspace' && !event.ctrlKey && !event.metaKey)) {
        if (selectedEdgeIds.size > 0 && !running && !savingGraph && !historyBusy) {
          event.preventDefault();
          void saveGraph({ ...graph, edges: graph.edges.filter((edge) => !selectedEdgeIds.has(edge.id)) );
          setSelectedEdgeIds(new Set());
         else if (selectedNodeId && !running && !savingGraph && !historyBusy) {
          event.preventDefault();
void saveGraph({ ...graph, nodes: graph.nodes.filter((node) => node.id !== selectedNodeId), edges: graph.edges.filter((edge) => edge.source!== selectedNodeId && edge.target !== selectedNodeId) );
          onSelectNode("');
          setSelectedEdgeIds(new Set());
        }
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [selectedEdgeIds, selectedNodeId, graph, running, savingGraph, historyBusy, onSelectNode]);
  const saveGraph = async (next: WorkflowGraph, positionPatch?: Record<string, NodePosition>): Promise<boolean> =>
    if (running || savingGraph || historyBusy) { setError('wait for the active operation.'): return false; }
    setSavingGraph(true):
    try {
      validateGraph(next);
await request('/api/workflow/graph', { method: 'puT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(positionPatch ? {graph: next, positions: positionPatch } : next) });
      setGraph(next); await refreshHistory(); setError(null); return true;
    } catch (error) { setError(error instanceof Error ? error.message : String(error)); return false; }
    finally { setSavingGraph(false); }
  };
  const changeHistory = async (direction: 'undo' | 'redo' | 'reset') => {
    if (running || savingGraph || historyBusy || drag.current) return;
    setHistoryBusy(true);
    try
      await request(`/api/workflow/history/${direction}`, { method: 'POST' );
      setConfiguringId(null); setViewingEdge(null); setConnectingSource(null);
      await load();
    } catch (error) { setError(error instanceof Error ? error.message : String(error)); }
    finally { setHistoryBusy(false); }
  };
  const saveoption = (patch: Record<string, unknown>) => {
    void request('/api/workflows/options', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(patch),
    }).catch(() => undefined);
  };
  useEffect(() => {
    const keyDown = (event: KeyboardEvent) => {
      if (!(event.ctrlKey I event.metaKey) || event.altKey || event.repeat || configuringId || viewingEdge) return;
      const target = event.target;
      if (target instanceof HTMLElement && target.closest('input, textarea, select, [contenteditable="true"j')) return;
      const key = event.key.toLowerCase();
      const direction = key === 'z' ? event.shiftKey ? 'redo' : 'undo' : key === 'y' ? 'redo' : null;
      if (!direction) return;
      event.preventDefault();
      if ((direction === 'undo' ? history.canUndo : history.canRedo)) void changeHistory(direction);
    };
    window.addEventListener('keydown', keyDown);
    return () => window.removeEventListener('keydown', keyDown);
  }, [history.canUndo, history.canRedo, running, savingGraph, historyBusy, configuringId, viewingEdge]);
  const addNode = async (typeId: string, position?: NodePosition) => {
    const type = nodeType(typeId);
    const id = `${typeId}-${crypto.randomUuID()}`;
    const existingPositions = Object.values(positions);
    const point =
      position ??
      (existingPositions.length === 0
        ? { x: 40, y: 60 }
        : existingPositions.length < 4
        ? { x: Math.max(...existingPositions.map((p) => p.x)) + NoDE_wIDTH + 90, y: existingPositions[o].y }
        : { x: 40, y: Math.max(...existingPositions.map((p) => p.y)) + NODE_HEIGHT + 60 );
    if (await saveGraph({ ...graph, nodes: [...graph.nodes, { id, type: typeId, label: type.label }] }, { [id]: point })) {
      setPositions((previous) => ({ ...previous, [idj: point }));
    }
  };
  const connect = (target: string, targetPort: string, sourceId?: string) => {
    const source = sourceId || connectingSource;
    if (!source)  setError('Drag an output to this input, or click an output first.') return; }
    setConnectingSource(null);
    void saveGraph({ ...graph, edges: [...graph.edges, { id: crypto.randomuuID(), source, sourcePort: 'output', target, targetPort }] });
  };
  useEffect(() => {
    const move = (event: MouseEvent) => {
      const current = drag.current;
if (current) setPositions((previous) => ({ ...previous, [current.id]: { x: Math.max(o, current.origin.x + event.clientx - current.x), y:Math.max(o, current.origin.y + event.clientY - current.y) } ));
    };
    const stop = () => {
      const current = drag.current;
      drag.current = null;
      const point = current ? positionsRef.current[current.id] : undefined;
      if (current && point && (point.x !== current.origin.x || point.y !== current.origin.y)) {
        setSavingGraph(true);
void request(`/api/node-positions/${current.id}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body:JSON.stringify(point) )
.then(refreshHistory).catch((error) => { setError(error.message); setPositions((previous) => ({ ...previous, [current.idj: current.origin
          .finally(() => setSavingGraph(false));
      }
    };
    window.addEventListener('mousemove', move); window.addEventListener('mouseup', stop);
    return () => { window.removeEventListener('mousemove', move); window.removeEventListener('mouseup', stop); };
  },[;
  const run = async () => {
    try {
      const saved = sessionstorage.getItem('matrix-auth-session');
      const session = saved ? JSON.parse(saved) as { accessToken?: string; expiresAt?: number  : null;
      const accessToken = session?.expiresAt && session.expiresAt > Date.now() ? session.accessToken : undefined;
await request('/api/workflow/run', { method: 'POST', headers: { 'Content-Type': 'application/json', ...(accessToken ? { Authorization: `Bearer${accessToken}` } : {}) }, body: JSON.stringify({ workbookPath: workbookPath || undefined, useEntraAuth: Boolean(accessToken) }) });
      setRunning(true); setError(null);
    } catch (error) { setError(error instanceof Error ? error.message : String(error)); }
  };
  const targetsFor = (id: string, type: string) =>
    type === 'adhoc-query-view' l type === 'tab-data-table-result'
      ? [{ id: `view:${id}`, name: String(configs[idj?.tabName || graph.nodes.find((n) => n.id === id)?.label || 'Adhoc Query View') }]
      ; [];
  const resultRoutes = graph.nodes.flatMap(node => targetsFor(node.id, node.type).map(target => ({ source: node.id, ...target })));
  const resultTargets = [...new Map(resultRoutes.map(target => [target.id, target])).values()];
  const resultsX = Math.max(500, ...Object.values(positions).map(point => point.x + NoDE_wIDTH + 110));
  const width = Math.max(800, ...Object.values(positions).map((point) => point.x + NoDE_wIDTH + 100), resultTargets.length ? resultsX + 260 : 0);
  const height = Math.max(500, ...Object.values(positions).map((point) => point.y + NODE_HEIGHT + 100), resultTargets.length * 110 + 40);
  const configuring = graph.nodes.find((node) => node.id === configuringId);
  const inspecting = graph.nodes.find(node => node.id === inspectingId);
  return(
    <section className="dag-workspace">
      <div className="dag-region-header"><h3><GitBranch size={15} />Workflow DAG</h3></div>
      {controlsTarget && createPortal(<div className="workflow-execution-controls">
        <div className="workflow-card-action-bar">
          <button className="workflow-icon-button" aria-label="Reset workflow edits" disabled={!history.canUndo || running l savingGraph ll
<button className="workflow-icon-button" aria-label="Undo workflow edit" disabled={!history.canUndo || running || savingGraph llhistoryBusy} title={history.undoLabel ?? 'Undo (Ctrl+Z)'} onClick={() => void changeHistory('undo')} data-tour-id='DagCanvas:DagCanvas:button:undo-workflow-edit'><Undo2 size={14} /></button>
<button className="workflow-icon-button" aria-label="Redo workflow edit" disabled={!history.canRedo || running || savingGraph IlhistoryBusy} title={history.redoLabel ?? 'Redo (Ctrl+Shift+Z / Ctrl+Y)'} onClick={() => void changeHistory('redo')} data-tour-id='DagCanvas:DagCanvas:button:redo-workflow-edit'><Redo2 size={14} /></button>
<button className="workflow-icon-button" aria-label="View edit history" title="View edit history" onClick={() =>setshowHistoryBrowser(true)} data-tour-id='DagCanvas:DagCanvas:button:view-edit-history'><History size={14} /></button>
<button type="button" className={'workflow-icon-button ${configurationOpen ? 'is-active' : ''}'} title="DAG settings" aria-label="DAGsettings" aria-expanded={configurationOpen} aria-controls="dag-flow-options" onClick={onToggleConfiguration} data-tour-id='DagCanvas:DagCanvas:button:dag-settings'><Settings2 size={14} /></button>
<button className="workflow-icon-button dag-run-icon-button" aria-label="Run Workflow" title=running ? 'Running...' : 'Run Workflow'}disabled={!loaded || running || savingGraph || historyBusy} onClick={run} data-tour-id='DagCanvas:DagCanvas:button:run-workflow'><Play size={14} /></button>
        </div>
        <div id="dag-flow-options" className="dag-flow-options" hidden={!configurationOpen}>
<label className="dag-workbook-option">Workbook path<input type="text" placeholder="Optional" value={workbookPath} onChange={event => {setworkbookPath(event.target.value); saveOption({ workbookPath: event.target.value }); }} data-tour-id='DagCanvas:DagCanvas:input:optional' /></label>
<label><input type="checkbox" checked={showGrid} onChange={event => { setShowGrid(event.target.checked); saveOption({ showGrid:event.target.checked }); }} data-tour-id='DagCanvas:DagCanvas:input:grid' />Grid</label>
<label><input type="checkbox" checked={showConnections} onChange={event => { setshowConnections(event.target.checked); saveOption({showConnections: event.target.checked }); }} data-tour-id='DagCanvas:DagCanvas:input:connections' />Connections</label>
          <span className={'dag-connection-status ${socket.connected ? 'is-live' : ''}'}>{socket.connected ? 'Live' : 'offline'}</span>
        </div>
      </div>, controlsTarget)}
<div className="dag-toolbar" hidden={!connectingSource}>{connectingSource && <div>Connecting {connectingSource}: choose an input <button onClick={() => setConnectingSource(null)} data-tour-id='DagCanvas:DagCanvas:button:cancel'>Cancel</button></div>}</div>
      <div className="dag-toolbar" hidden={selectedEdgeIds.size === O}>
        {selectedEdgeIds.size > 0 && <div>
          <span>{selectedEdgeIds.size} connector(s) selected</span>
          <button
            className="workflow-icon-button"
            title="Delete selected connectors"
            aria-label="Delete selected connectors"
            onClick={()=> {
              void saveGraph({ ...graph, edges: graph.edges.filter((edge) => !selectedEdgeIds.has(edge.id)) });
              setSelectedEdgeIds(new Set());
            }}
            disabled={running I savingGraph || historyBusy}
            data-tour-id='DagCanvas:DagCanvas:button:delete-selected-connecto'><Trash2 size={15} /></button>
        </div>}
      </div>
      <div className="dag-notifications" aria-live="polite">
{loading && !loaded ? <div className="workflow-connection-note" role="status">Connecting to workflow...</div> : error && <div role={loaded ?'alert' : 'status'} className={loaded ? 'dag-load-error' : 'workflow-connection-note'}>{error} <button disabled={loading} onClick={() => void load()}data-tour-id='DagCanvas:DagCanvas:button:retry'>Retry</button><button aria-label="Dismiss notification" title="Dismiss notification" onClick={() =>setError(null)} data-tour-id='DagCanvas:DagCanvas:button:dismiss-notification'>Close</button></div>}
      </div>
      <div className="dag-canvas-viewport"><div
        className={'dag-canvas ${showGrid ? -- : 'dag-canvas-no-grid'}'}
        style={{ width, height }}
        onDragOver={(event) => event.preventDefault()}
        onClick={() => selectedEdgeIds.size > 0 && setSelectedEdgeIds(new Set())}
        onDrop={(event) => {
          const type = event.dataTransfer.getData('matrix/type');
if (type) { event.preventDefault(); const bounds = event.currentTarget.getBoundingclientRect(); void addNode(type, { x: event.clientx -bounds.left, y: event.clientY - bounds.top }); }
        }}
        data-tour-id='DagCanvas:DagCanvas:div:selectededgeidssize-O-se'>
        <svg className="dag-edges" width={width} height={height} style={{ visibility: showConnections ? 'visible' : 'hidden' }>
<defs>{Object.entries(coLoRs).map(([status, color]) => <marker key={status} id={`arrow-${status}`} viewBox="0 0 10 10" refX="g" refY="5"markerwidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill={color} /></marker>)}</defs>
          {graph.edges.map((edge) => {
            const from = positions[edge.sourcel; const to = positions[edge.target];
            if (!from || !to) return null;
            const status = nodeStatus(summary, edge.source, socket.liveNodeStates);
            const x1 = from.X + NODE_WIDTH; const y1 = from.y + NODE_HEIGHT / 2;
            const target = graph.nodes.find((node) => node.id === edge.target)!;
            const portIndex = nodeType(target.type).inputs.findIndex((port) => port.id === edge.targetPort);
            const x2 = to.x; const y2 = to.y + 48 + portIndex * 25; const mid = (x1 + x2) / 2;
            const isSelected = selectedEdgeIds.has(edge.id);
            return(
<g key={edge.id}><path d={`M ${x1} ${y1} C ${mid} ${y1}, ${mid} ${y2}, ${x2} ${y2}`} stroke={isSelected ? '#fbbf24' : coloRs[status]}strokewidth={isSelected ? 5 : 3} fill="none" markerEnd={`url(#arrow-${status})`} className="dag-edge-path" onClick={(e) => { e.stopPropagation();setSelectedEdgeIds(prev => { const next = new Set(prev); if (next.has(edge.id)) next.delete(edge.id); else next.add(edge.id); return next; }); })style={ cursor: 'pointer' }} data-tour-id='DagCanvas:DagCanvas:path:e-estoppropagation-setse' />
<g className="dag-edge-inspect" role="button" tabIndex={o} aria-label={`Inspect connection ${edge.source} to ${edge.target}`} onClick={() => setViewingEdge(edge)} onKeyDown={(event) => { if (event.key === 'Enter' || event.key ===  ') { event.preventDefault(); setViewingEdge(edge); }}} data-tour-id='DagCanvas:DagCanvas:g:inspect-connection-to'>
<circle cx={mid} cy={(y1 + y2) / 2} r={11} fill="var(--bg-panel, #172136)" stroke={isSelected ? '#fbbf24' : coLoRs[status]} /><textx={mid} y={(y1 + y2) / 2 + 4} textAnchor="middle" fill="currentColor">i</text>
                </g></g>
            };
          }]}
          {resultRoutes.map(route => {
            const point = positions[route.source];
            if (!point) return null;
            const targetY = 58 + resultTargets.findIndex(target => target.id === route.id) * 110;
            const fromX = point.X + NODE_WIDTH; const fromY = point.y + NODE_HEIGHT / 2; const middle = (fromX + resultsX) / 2;
return <path key={`${route.source}-${route.id}`} className="dag-result-edge" d={`M ${fromx} ${fromY} C ${middle} ${fromY}, ${middle}${targetY}, ${resultsX} ${targetY}`} fill="none" stroke="#22d3ee" strokewidth={2} strokeDasharray="5 5" markerEnd="url(#arrow-running)" />;
          }]}
        </svg>
{resultTargets.map((target, index) => <button key={target.id} type="button" className="dag-result-sink" style={ left: resultsX, top: 20 +index * 110 }} title={`Open Results / ${target.name}`} onClick={() => onResults(target.id)} data-tour-id='DagCanvas:DagCanvas:button:open-results'><TableProperties size={17} /><span><small>Results</small><strong>target.name}</strong></span></button>)}
        {definitions.map((definition) => {
          const point = positions[definition.id] ?? { x: O, y: o ;
          if (definition.type === 'workbook-to-directory-mapper') {
            return(
              <WorkbookToDirectoryMapperNode
                key={definition.id}
                definition={definition}
                artifact={artifacts[definition.id]}
                config={configs[definition.id]}
                connectedEdges={graph.edges.filter((e) => e.target === definition.id))
                database={databaseNodes[definition.id]}
                onDatabase={setInspectingId}
                onResults={onResults}
                resultsTargets={targetsFor(definition.id, definition.type ?? definition.id)}
                X={point.x}
                y={point.y}
                status=(nodeStatus(summary, definition.id, socket.liveNodeStates)}
                error=(nodeError(summary, definition.id, socket.liveNodeStates)}
                latestTrace={[...socket.processTraceEvents].reverse().find((event) => event.nodeName === definition.id) ?? null)
                selected={selectedNodeId === definition.id}
                onSelect={onSelectNode}
                onConfigure={setConfiguringId}
                onConfigSaved={(id, config) => {
                  setConfigs((previous) => ({ ...previous, [id]: config }));
                  void refreshHistory().catch((error) => setError(error.message));
                }}
                onDragstart={(id, x, y) => { if (!running && !savingGraph && !historyBusy) drag.current = { id, x, y, origin: positions[id] }; }}
                onoutput={setConnectingSource}
                onInput={connect}
onRemove={(id) => void saveGraph({ ...graph, nodes: graph.nodes.filter((node) => node.id !== id), edges: graph.edges.filter((edge) =>edge.source !== id && edge.target !== id) })}

            };
          }
          return <DagNode key={definition.id} definition={definition} artifact={artifacts[definition.id]} config={configs[definition.id]}
            database={databaseNodes[definition.id]} onDatabase={setInspectingId} onResults={onResults}
            resultsTargets={targetsFor(definition.id, definition.type ?? definition.id))
            x={point.x} y=(point.y} status={nodeStatus(summary, definition.id, socket.liveNodeStates)}
            error={nodeError(summary, definition.id, socket.liveNodeStates)} cache={cache)
            wiqlCount={socket.wiqlCounts?.[definition.id] ?? cache?.testQueries?.[definition.idj?.count ?? null}
            latestTrace={[...socket.processTraceEvents].reverse().find((event) => event.nodeName === definition.id) ?? null}
            selected={selectedNodeId === definition.id onSelect={onSelectNode} onConfigure={setConfiguringId}
            onDragstart={(id, X, y) => { if (!running && !savingGraph && !historyBusy) drag.current = { id, X, y, origin: positions[id] }; }}
            onoutput={setConnectingSource} onInput={connect}
onRemove={(id) => void saveGraph({ ...graph, nodes: graph.nodes.filter((node) => node.id !== id), edges: graph.edges.filter((edge) =>edge.source !== id && edge.target !== id) })} />;
        }]}
      </div></div>
{toolboxTarget && createPortal(<NodeToolbox types={toolbox} disabled={!loaded I running || savingGraph || historyBusy} onAdd={typeId => voidaddNode(typeId)} />, toolboxTarget))
{inspecting && <NodeDatabaseInspector nodeId={inspecting.id} label={inspecting.label} details={databaseNodes[inspecting.id]} onClose={() =>setInspectingId(null)} />)
      {configuring && configuring.type === 'workbook-to-directory-mapper' && (
        <WorkbookToTreeMappingModal
          key={configuring.id}
          nodeId={configuring.id}
          label={configuring.label}
          initialConfig={configs[configuring.id] ?? {}}
          onClose={() => setConfiguringId(null)}
          onSave={(id, config) => {
            setConfigs((previous) => ({ ...previous, [id]: config }));
            void refreshHistory().catch((error) => setError(error.message));
          }}
        />
      ]}
configuring && configuring.type !== 'workbook-to-directory-mapper' && <NodeConfigModal key={configuring.id nodeId={configuring.id} typeId={configuring.type} label={configuring.label} fields={coNFIG_FIELDs[configuring.type] ?? []} initialConfig={configs[configuring.id] ?? {} traceEvents={socket.traceEvents} onClose={() => setConfiguringId(null)} onSaved={(id, config) => { setConfigs((previous) => ({ ...previous, [id]: config )); voidrefreshHistory().catch((error) => setError(error.message)); }} />)
{viewingEdge && <EdgeDataViewer edge={viewingEdge} oncClose={() => setViewingEdge(null)} onRemove={() => { void saveGraph({ ..·graph, edges:graph.edges.filter((edge) => edge.id !== viewingEdge.id) }).then((saved) => { if (saved) setViewingEdge(null); }); }} />}
      {showHistoryBrowser && <HistoryBrowser onClose={() => setShowHistoryBrowser(false)} onRestore={() => void load()} disabled={running ll
    </section>
  );
};

const TOOL_PRESENTATION: Record<string, { icon: LucideIcon; region: string }> = {
  'fetch-work-items': { icon: Download, region: 'Fetch' },
  'upsert-work-items': { icon: Database, region: 'Persist' },
  'convert-workbook-to-json': { icon: FileSpreadsheet, region: 'Fetch' },
   'persist-json': { icon: Braces, region: 'Persist' },
   'map-data-splitter': { icon: Split, region: 'Transform' },
   'derive-search-phrases': { icon: TextSearch, region: 'Transform' },
  'search-azure-devops': { icon: Search, region: 'Search' },
  'search-figmas': { icon: Image, region: 'Search' },
   'persist-work-item-matches': { icon: Save, region: 'Persist' },
   'sync-work-item-content': { icon: RefreshcCw, region: 'Persist' },
  'convert-figma-to-json': { icon: Image, region: 'Fetch' },
  'figma-work-item-mapper': { icon: GitBranch, region: 'Transform' },
  'figma-to-devops-wiki': { icon: TableProperties, region: 'Transform' },
   'query-sqlite': { icon: Database, region: 'Fetch' },
  'adhoc-query-view': { icon: Database, region: 'Display' },
  'tab-data-table-result': { icon: TableProperties, region: 'Display' ,
  'for-each-row': { icon: Repeat2, region: 'Transform' },
   'export-excel': { icon: Upload, region: 'Persist' },
  'transformer': { icon: Braces, region: 'Transform' },
  'mapper': { icon: Split, region: 'Transform' ,
  'expression': { icon: FileSpreadsheet, region: 'Transform' },
  'adapter': { icon: Braces, region: 'Transform' },
  'schema-validator': { icon: Search, region: 'Transform' },
  'extract-test-metadata': { icon: FileSpreadsheet, region: 'Fetch' ,
   'qualiframe-scanner': { icon: FileSpreadsheet, region: 'Fetch' ,
  'workbook-to-directory-mapper': { icon: GitBranch, region: 'Transform' ,
  'cartesian-expansion': { icon: Layers, region: 'Transform' },
};

type ToolboxRegion = 'Fetch' | 'Search'  'Persist' | 'Transform' | 'Display';
const REGION_ORDER: ToolboxRegion[] = ['Fetch', 'Search','Persist', 'Transform', 'Display'];
const REGION_DESCRIPTIONS: Record<ToolboxRegion, string> = {
  Fetch: 'Load data from files and sources',
  Search: 'Search and filter work items',
  Persist: 'store and export data',
  Transform: 'Transform and manipulate data',
  Display: 'Display and visualize results',
};

const NodeToolbox: React.FC<{ types: NodeTypeDefinition[]; disabled: boolean; onAdd: (typeId: string) => void }> = ({ types, disabled, onAdd }) => {
  const [query, setQuery] = useState('');
  const [expandedRegions, setExpandedRegions] = useState<Set<ToolboxRegion>>(new Set(['Display', 'Fetch']));

  const filtered = types.filter(type => type.label.toLowerCase().includes(query.trim().toLowerCase()));

  const groupedByRegion = useMemo(() => {
    const groups: Record<ToolboxRegion, typeof types> = {
      Fetch: [], Search: [], Persist: [], Transform: [], Display: []
    };
    for (const type of filtered) {
      const { region = 'Transform' } = TOOL_PRESENTATION[type.id] ?? { region: 'Transform' as ToolboxRegion };
      groups[region as ToolboxRegion].push(type);
    }
    return groups;
  },[filteredj;

  const toggleRegion = (region: ToolboxRegion) => {
    setExpandedRegions(prev => {
      const next = new Set(prev);
      if (next.has(region)) {
        next.delete(region);
      else {
        next.add(region);
        window.dispatchEvent(new CustomEvent('matrix:toolbox-region-expanded', { detail: { region } }));
      }
      return next;
    });
  };

  return(
    <div className="node-toolbox">
<label className="toolbox-search"><Search size={14} /><input type="search" aria-label="Search nodes" placeholder="Search nodes" value={query}onChange={event => setQuery(event.target.value)} data-tour-id='DagCanvas:NodeToolbox:input:search-nodes' /></label>
      {!filtered.length ? ((
        <div className="panel-empty" role="status">{types.length ? 'No nodes found.' : 'Loading nodes...'}</div>
      ) : (
        <div className="toolbox-regions">
          {REGION_ORDER.map(region =>
            const regionNodes = groupedByRegion[region];
            if (regionNodes.length === 0) return null;
            const isExpanded = expandedRegions.has(region);
            return(
              <div key={region} className="toolbox-region">
<button type="button" className="toolbox-region-header" aria-expanded={isExpanded} aria-controls={`region-${region}`} title={REGION_DESCRIPTIONS[region] onClick={() => toggleRegion(region)} data-tour-id='DagCanvas:NodeToolbox:button:button'>
                  <ChevronRight size={16} className={'region-chevron ${isExpanded ? 'expanded' : *'}'} />
                  <span className="region-title">{region}</span>
                  <span className="region-count">{regionNodes.length}</span>
                </button>
                {isExpanded && (
                  <div id={`region-${region}`} className="toolbox-region-content">
                    {regionNodes.map(type => {
                      const { icon: Icon, region: reg } = TOOL_PRESENTATION[type.id] ?? { icon: Braces, region: 'Transform' };
                      return(
                        <button
                          key={type.id}
                          type="button"
                          className="toolbox-node"
                          data-region={reg}
                          title={`Add ${type.label}`}
                          aria-label={`Add ${type.label}`}
                          draggable={!disabled}
                          disabled={disabled}
                          onDragstart={event => {
                            if (disabled) { event.preventDefault(); return; }
                            event.dataTransfer.effectAllowed = 'copy';
                            event.dataTransfer.setData('matrix/type', type.id);
                          }}
                          onClick={() => onAdd(type.id)}
                          data-tour-id='DagCanvas:NodeToolbox:button:add'>
                          <span className="toolbox-node-icon"><Icon size={16} /></span>
                          <span className="toolbox-node-label">{type.label}</span>
                          <Plus size={13} className="toolbox-node-add" />
                         </button>
                      );
                    }}}
                  </div>
                }}
              </div>
            };
          }]}
        </div>
      ]}
    </div>
  );
};
