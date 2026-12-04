import React, { useEffect, useRef, useState } from 'react';
import { DagCanvas } from './dag/DagCanvas';
import { AuthBar } from './AuthBar';
import { matchKey, WorkItemMatchesGrid } from './dag/WorkItemMatchesGrid';
import { TabDataTableResultGrid } from './dag/TabDataTableResultGrid';
import type { RunSummary } from './dag/types';
import type { FigmaLinkRow } from './dag/types';
import type { ProcessTraceEvent, ProcessTraceLevel, SearchTraceEvent } from './dag/types';
import { useworkflowSocket } from './dag/useworkflowSocket';
import { WorkflowToolbar } from './dag/WorkflowToolbar';
import { request } from './api';
import { Activity, Blocks, Bookopen, FolderKanban, GitBranch, ListFilter, PanelRight, Pin } from 'lucide-react';
import { AdhocResultsTable, type ResultsView } from './dag/AdhocResultsTable';
oo import { buildCartesianwikiMarkdown, isCartesianstoryRow  from '../cartesian-expansion';

import { InteractiveGuideButton, InteractiveGuideMount } from '../features/copilot-guide/InteractiveGuideMount';

const POLL_INTERVAL_MS = 5000;
type SidebarMode = 'expanded' | 'minimized'  'closed';
type RegionMode = 'expanded' | 'minimized' | 'maximized' | 'closed';
type MatchesMode = 'normal' | 'minimized'  'maximized';
type RightSectionId = 'toolbox' | 'wiki'  'events';
type RightSectionMode = 'expanded' | 'minimized' | 'closed';
const RIGHT_SECTIONS: { id: RightSectionId; title: string; Icon: typeof Blocks }[] = [
  { id: 'toolbox', title: 'Node Toolbox', Icon: Blocks },
  { id: 'wiki', title: 'wiki Designer', Icon: Bookopen },
  { id: 'events', title: 'Workflow Events', Icon: Activity ,
];

export const App: React.Fc = () => {
  const [summary, setSummary] = useState<RunSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [workflowBusy, setorkflowBusy] = useState(false);
  const [filtersopen, setFiltersopen] = useState(true);
  const [dagSettingsopen, setDagSettingsOpen] = useState(false);
  const [eventsCollapsed, setEventsCollapsed] = useState(false);
  const [leftMode, setLeftMode] = useState<SidebarMode>('expanded');
  const [leftwidth, setLeftwidth] = useState(288);
  const [rightMode, setRightMode] = useState<SidebarMode>('expanded');
  const [rightwidth, setRightwidth] = useState(300);
  const [dagMode, setDagMode] = useState<RegionMode>('expanded');
  const [matchesMode, setMatchesMode] = useState<MatchesMode>('normal');
  const [resultsTab, setResultsTab] = useState('');
  const [views, setViews] = useState<ResultsView[]>([]);
  const [viewsRevision, setViewsRevision] = useState(o);
  const [viewError, setViewError] = useState<string | null>(null);
  const [focusedFigmaUrl, setFocusedFigmaUrl] = useState<string | null>(null);
  const [selectedMatchKeys, setSelectedMatchKeys] = useState<string[]>([]);
  const [dynamicSelectedRows, setDynamicSelectedRows] = useState<Record<string, unknown>[]>([]);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [traceLevels, setTraceLevels] = useState<Record<ProcessTraceLevel, boolean>>({ high: true, medium: true, low: true );
  const [dagHeightPercent, setDagHeightPercent] = useState<number>(58);
const [rightSections, setRightSections] = useState<Record<RightSectionId, RightSectionMode>>( toolbox: 'expanded', wiki: 'minimized', events:'expanded' });
  const [pinnedSections, setPinnedSections] = useState<Record<RightSectionId, boolean>>( toolbox: false, wiki: false, events: false });
  const [rightWeights, setRightweights] = useState<Record<RightSectionId, number>>({ toolbox: 64, wiki: 22, events: 24 });
  const setRightSection = (id: RightSectionId, mode: RightSectionMode) => setRightSections(prev => ({ ...prev, [id]: mode }));
  const togglePinSection = (id: RightSectionId) => {
    setPinnedSections(prev => {
      const nextPinned = !prev[id];
      if (nextPinned){
        setRightSections(s => ({ ...S, [id]: 'expanded' }));
      }
      return { ...prev, [id]: nextPinned };
    });
  };
  const toggleRightSection = (id: RightSectionId) => {
    const reopening = rightSections[id] === 'closed';
    setRightSection(id, reopening ? 'expanded' : 'closed');
    if (reopening) setRightMode('expanded');
  };
  const socket = useworkflowSocket();
  const centerStackRef = useRef<HTMLElement  null>(null);
  const rightSectionsRef = useRef<HTMLDivElement | null>(null);
  const resizestart = useRef<
    | { kind: 'sidebar'; side: 'left' | 'right'; clientX: number; width: number }
    | { kind: 'center'; clientY: number; startPercent: number; totalHeight: number }
| { kind: 'right-section'; upperId: RightSectionId; lowerId: RightSectionId; clientY: number; upperweight: number; lowerweight: number;totalHeight: number
    I null
  >(null);
  useEffect(() => {
    let cancelled = false;
    let busy = false;
    const load = async ()) => {
      if (busy) return;
      busy = true;
      try {
        const result = await request< views: ResultsView[] }>('/api/workflow/results-views');
        if(!cancelled){
          setViews(result.views);
          setViewError(null);
          setResultsTab(current => {
            if (current && result.views.some(v => `view:${v.nodeId}` === current)) return current;
            return result.views.length > 0 ? `view:${result.views[o].nodeId}` : '';
          });
        }
      }
      catch (error) { if (!cancelled) setViewError(error instanceof Error ? error.message : String(error)); }
      finally { busy = false; }
    };
    void load();
    const interval = setInterval(() => void load(), POLL_INTERVAL_MS);
    return () => { cancelled = true; clearInterval(interval); };
  },[viewsRevision]);

  useEffect(() => {
    let cancelled = false;
    request<Record<string, unknown>>('/api/workflows/options')
      .then(opts => {
        if (cancelled) return;
        if (typeof opts.filtersopen === 'boolean') setFiltersOpen(opts.filtersopen);
        if (typeof opts.dagSettingsopen === 'boolean') setDagSettingsOpen(opts.dagSettingsOpen);
        if (typeof opts.resultsTab === 'string' && opts.resultsTab) setResultsTab(opts.resultsTab);
      }]
      .catch(() => undefined);
    const onSwitched = () => {
      setSelectedMatchKeys([]);
      setDynamicSelectedRows([]);
      setViewsRevision(v => v + 1);
      request<Record<string, unknown>>('/api/workflows/options')
         .then(opts => {
          if (cancelled) return;
          if (typeof opts.filtersopen === 'boolean') setFiltersopen(opts.filtersopen);
          if (typeof opts.dagSettingsOpen === 'boolean') setDagSettingsopen(opts.dagSettingsOpen);
          if (typeof opts.resultsTab === 'string') setResultsTab(opts.resultsTab);
          else setResultsTab("');
        }]
        .catch(() => undefined);
    };
    window.addEventListener('matrix:workflow-switched', onSwitched);
    return () => {
      cancelled = true;
      window.removeEventListener('matrix:workflow-switched', onSwitched);
    };
  },[;

  const persistworkflowoption = (patch: Record<string, unknown>) => {
    void request('/api/workflows/options', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(patch),
    }).catch(() => undefined);
  };

  useEffect(() => {
    const move = (event: MouseEvent) => {
      const start = resizestart.current;
      if (!start) return;
      if (start.kind === 'sidebar'){
        const delta = event.clientx - start.clientx;
        // The right panel grows when its handle is dragged towards the left, hence the inverted delta.
        if (start.side === 'left') setLeftwidth(Math.min(520, Math.max(220, start.width + delta)));
        else setRightwidth(Math.min(680, Math.max(240, start.width - delta)));
      } else if (start.kind === 'center') {
        const deltaY = event.clientY - start.clientY;
        const deltaPercent = (deltaY / Math.max(200, start.totalHeight)) * 100;
        const nextPercent = Math.min(84, Math.max(18, Math.round(start.startPercent + deltaPercent)));
        setDagHeightPercent(nextPercent);
      } else if (start.kind === 'right-section') {
        const deltaY = event.clientY - start.clientY;
        const totalPairweight = start.upperweight + start.lowerweight;
        const deltaweight = (deltaY / Math.max(180, start.totalHeight)) * 100;
        const nextUpper = Math.min(totalPairweight - 12, Math.max(12, Math.round(start.upperWeight + deltaweight)));
        const nextLower = Math.max(12, totalPairweight - nextUpper);
        setRightWeights(prev => ({
           ..prev.
          [start.upperId]: nextUpper,
          [start.lowerId]: nextLower,
        }]};
      }
    };
    const stop = () => { resizestart.current = null; };
    window.addEventListener('mousemove', move);
    window.addEventListener('mouseup', stop);
    return () => { window.removeEventListener('mousemove', move); window.removeEventListener('mouseup', stop); };
  },[;

  // when a user expands a Node Toolbox category, automatically collapse unpinned wiki Designer if o rows are selected
  // so wiki Designer never blocks the expanded toolbox nodes.
  useEffect(() => {
    const onToolboxExpanded = () => {
      setRightSections(prev => {
        if (pinnedSections.wiki) return prev;
        return { ...prev, toolbox: 'expanded', wiki: 'minimized' };
      });
    };
    window.addEventListener('matrix:toolbox-region-expanded', onToolboxExpanded);
    return () => window.removeEventListener('matrix:toolbox-region-expanded', onToolboxExpanded);
  },[pinnedSections.wiki]);

  // when the Interactive Guide steps need specific panels/sidebars/sections visible, expand them automatically
  useEffect(() => {
    const onEnsureGuideLayout = (event: Event) => {
      const detail = (event as CustomEvent).detail as { targetId?: string; nodeTypeId?: string } I undefined;
      const targetId = detail?.targetId ?? '';
      const nodeTypeId = detail?.nodeTypeId ?? '';

      // Ensure Left Sidebar ("Workflows") is expanded when targeting workflow toolbar, run controls, or table filter chips
      if(
        targetId.startsWith('WorkflowToolbar:') Il
        targetId.startsWith('DagCanvas:DagCanvas:button:') Il
        targetId.startsWith('AdhocResultsTable:AdhocResultsTable:button:filter-chip') ll
        targetId.startsWith('AdhocResultsTable:AdhocResultsTable:select:')
      ) {
        setLeftMode('expanded')
        if(
          targetId.startsWith('AdhocResultsTable:AdhocResultsTable:button:filter-chip') Il
          targetId.startsWith('AdhocResultsTable:AdhocResultsTable:select:')
        } {
          setFiltersOpen(true);
        }
      }

      // Ensure Right Sidebar ("Workflow Designer") & Node Toolbox section are expanded when adding/dragging nodes
      if (nodeTypeId || targetId.startsWith('DagCanvas:NodeToolbox:')) {
        setRightMode('expanded');
        setRightSections(prev => ({ ...prev, toolbox: 'expanded' ));
      }

      // Ensure Wiki Designer section is expanded when targeting WikiDesignerContent
      if (targetId.startsWith('App:WikiDesigner')){
        setRightMode('expanded');
        setRightSections(prev => ({ ...prev, wiki: 'expanded' }));
      }

      // Ensure Workflow Events section is expanded when targeting EventDrawerContent
      if (targetId.startsWith('App:EventDrawer')) {
        setRightMode('expanded');
        setRightSections(prev => ({ ...prev, events: 'expanded' ));
      }

      // Ensure Center Workflow DAG is visible when interacting with DAG nodes, toolbox drag-and-drop, or run controls
      if(
        nodeTypeId Il
        targetId.startsWith('DagNode:') Il
        targetId.startsWith('DagCanvas:')
      ) {
        setDagMode(prev => (prev === 'closed' | prev === 'minimized' ? 'expanded' : prev));
        setMatchesMode(prev => (prev === 'maximized' ? 'normal' : prev));
      }

      // Ensure Results panel is visible when interacting with Results tables
      if(
        targetId.startsWith('AdhocResultsTable:') ll
        targetId.startsWith('TabDataTableResultGrid:') Il
        targetId.startsWith('WorkItemMatchesGrid:')
      ) {
        setDagMode(prev => (prev === 'maximized' ? 'expanded' : prev));
        setMatchesMode(prev => (prev === 'minimized' ? 'normal' : prev));
      }
    };
    window.addEventListener('matrix:ensure-guide-layout', onEnsureGuideLayout);
    return () => window.removeEventListener('matrix:ensure-guide-layout', onEnsureGuideLayout);
  },[;

  useEffect(() => {
    let cancelled = false;
    let requestSequence = 0;
    let inFlight = false;
    const load =() => {
      if (inFlight) return;
      inFlight = true;
      const sequence = ++requestSequence;
      request<RunSummary>('/api/results/latest')
        .then((data) => { if (!cancelled && sequence === requestSequence) { setSummary(data); setError(null);  )
        .catch((err) => { if (!cancelled && sequence === requestSequence) setError(err.message); )
        .finally(() => { inFlight = false; if (!cancelled && sequence === requestSequence) setLoading(false); );
    };
    load();
    const interval = setInterval(load, POLL_INTERVAL_MS);
    return () => { cancelled = true; clearInterval(interval); };
  },[;

  const matches = summary?.matches ?? [];
  const selectedMatches: RunSummary['matches'] = dynamicSelectedRows.length > 0
    ? dynamicSelectedRows.map((r, idx) => ({
        work_item_id: Number(r.work_item_id ?? r.id ?? idx + 1),
        title: String(r.title ?? r.story_id ?? r.url ?? 'Row $idx + 1}'),
        work_item_type: String(r.work_item_type ?? (isCartesianstoryRow(r) ? 'User Story' : 'Work Item')),
        state: String(r.state ?? 'Active'),
        url: String(r.url ?? ''),
        worksheet_name: String(r.worksheet_name ?? r.source_sheet ?? 'Results'),
        source_row: Number(r.source_row ?? idx + 1),
        source_address: String(r.source_address ?? r.scenario_reference ?? ''),
        source_text: String(r.source_text ?? r.scenario ?? r.title ?? ''),
        matched_phrase: String(r.matched_phrase ?? ''),
        assigned_to: String(r.assigned_to ?? ''),
        updated_by: String(r.updated_by ?? '),
        matched_field: String(r.matched_field ?? '),
        matched_term: String(r.matched_term ?? '),
        matched_value: String(r.matched_value ?? ''),
      }]}
    : matches.filter((match) => selectedMatchKeys.includes(matchKey(match)));
  const dagVisible = (dagMode === 'expanded' || dagMode === 'maximized') && matchesMode !== 'maximized';
  const showCenterResizer = dagMode === 'expanded' && matchesMode === 'normal';

  // Auto-expand Wiki Designer when rows are selected so the user can immediately generate the wiki Matrix
  useEffect(() => {
    if (selectedMatches.length > 0) {
      setRightSections(prev => (prev.wiki === 'minimized' ? { ...prev, wiki: 'expanded' } : prev));
    } else if (!pinnedSections.wiki) {
      setRightSections(prev => (prev.wiki === 'expanded' ? { ...prev, wiki: 'minimized' } : prev));
    }
    ,[selectedMatches.length,pinnedSections.wiki]);

  const visibleRightSections = RIGHT_SECTIONS.filter(({ id }) => rightSections[id] !== 'closed');

  return(
<div className="app app-workbench" style={{ '--left-sidebar-width': `${leftwidth}px`,'--right-sidebar-width': `${rightwidth}px` } asReact.CssProperties}>
      <header className="app-header">
        <h1 className="app-title">The Matrix</h1>

        <InteractiveGuideButton /><AuthBar />
      </header>

      <main className={`workbench-grid left-${leftMode} right-${rightMode} dag-${dagMode} matches-${matchesMode}`}>
        {leftMode === 'closed' ? (
<button className="region-reopen region-reopen-left" title="Reopen left sidebar" onClick={() => setLeftMode('expanded')} data-tour-id='App:App:button:reopen-left-sidebar'>></button>
        ) : (
          <aside className="left-stack">
            <section className="run-sidebar panel-region">
<RegionHeader title="Workflows" icon={<FolderKanban size={16} />} onMinimize={() => setLeftMode(leftMode === 'minimized' ? 'expanded' :'minimized')} onClose={() => setLeftMode('closed')} minimized={leftMode === 'minimized'} controls={<>
<button type="button" className={'sidebar-tool-button ${filtersopen ? 'is-active' : '}' title="Toggle workflow table chip filters"aria-label="Table filters" aria-expanded={filtersOpen} aria-controls="advanced-table-controls" onClick={() => { setFiltersOpen(value => { const next =!value; persistworkflowoption({ filtersopen: next }); return next; }); setLeftMode('expanded'); }} data-tour-id='App:App:button:table-filters'><ListFilter size={15} /></button>
<button type="button" className={'sidebar-tool-button ${dagSettingsopen ? 'is-active' : ''}'} title="workflow configuration" aria-label="workflow configuration" aria-expanded={dagSettingsopen} aria-controls="dag-flow-options" onClick={() => { setDagSettingsOpen(value => { constnext = !value; persistworkflowoption({ dagSettingsopen: next }); return next; }); setDagMode('expanded'); setMatchesMode('normal'); }} data-tour-id='App:App:button:workflow-configuration'><GitBranch size={15} /></button>
              </>}/>
              <div className="workflow-card-content" hidden={leftMode !== 'expanded'}>
                <WorkflowToolbar
                  disabled={workflowBusy}
                  onWorkflowChanged={() => setViewsRevision(v => v + 1)}
                  summary={summary}
                  runError={error}
                  filtersopen={filtersopen}

                {!dagVisible && (
                  <div className="workflow-run-slot">
<button type="button" className="btn-secondary" onClick={() => { setDagMode('expanded'); setMatchesMode('normal'); }} data-tour-id='App:App:button:open-workflow-controls'>Open Workflow Controls</button>
                  </div>
                }}
              </div>
            </section>
          </aside>
        }}
{leftMode === 'expanded' && <div className="sidebar-resizer" title="Drag to resize the left sidebar" onMouseDown={(event) => {resizestart.current = { kind: 'sidebar', side: 'left', clientX: event.clientX, width: leftwidth }; }} data-tour-id='App:App:div:drag-to-resize-the-left-' />}

        <section
          ref={centerStackRef}
          className={'center-stack ${showCenterResizer ? 'has-center-resizer' : ''}'}
          style={{
             '--dag-height-fr':`${dagHeightPercent}fr`,
            '--results-height-fr': `${100 - dagHeightPercent}fr`,
          } as React.cssProperties}
        >
          {dagMode === 'closed' || matchesMode === 'maximized' ? (
matchesMode !== 'maximized' && <button className="region-reopen region-reopen-dag" onClick={() => setDagMode('expanded')} data-tour-id='App:App:button:reopen-workflow-dag'>Reopen Workflow DAG</button>
           ) : dagMode === 'minimized'?(
<RegionHeader title="Workflow DAG" minimized onMinimize={() => setDagMode('expanded')} onMaximize={() => setDagMode('maximized')} onClose={() => setDagMode('closed')} />
          ) : (
            <div className="dag-region">
              <div className="region-floating-actions">
                <IconButton label="Minimize Workflow DAG" symbol="_" onClick={() => setDagMode('minimized')} />
<IconButton label={dagMode === 'maximized' ? 'Restore Workflow DAG' : 'Maximize Workflow DAG'} symbol={dagMode === 'maximized' ? '' :''} onClick={() => setDagMode(dagMode === 'maximized' ? 'expanded' : 'maximized')} />
                <IconButton label="Close Workflow DAG" symbol="x" onClick={() => setDagMode('closed')} />
              </div>
{dagVisible && <DagCanvas summary={summary} socket={socket} selectedNodeId={selectedNodeId} onSelectNode={setSelectedNodeId}onBusyChange={setworkflowBusy} toolboxTargetId="node-toolbox" configurationOpen={dagSettingsOpen} onToggleConfiguration={() =>setDagSettingsOpen(value => !value)} controlsTargetId="workflow-run-controls" onDefinitionChange={setViewsRevision} onResults={tabId => {setResultsTab(tabId); setMatchesMode('normal'); setDagMode('expanded'); }} />}
            </div>
          }}

          {showCenterResizer &&(
            <div
              className="center-resizer"
              role="separator"
              aria-orientation="horizontal"
              aria-label="Drag up or down to resize Workflow DAG and Results"
              title="Drag up or down to resize Workflow DAG and Results"
              onMouseDown={(event) => {
                event.preventDefault();
                const totalHeight = centerStackRef.current?.getBoundingClientRect().height || 640;
                resizestart.current = {
                  kind: 'center',
                  clientY: event.clientY,
                  startPercent: dagHeightPercent,
                  totalHeight,
                };
              }}
              data-tour-id="App:App:div:center-resizer"
            >
              <span className="center-resizer-grip" />
            </div>
          }}

          {dagMode !== 'maximized' && <section className={`matches-panel panel-region matches-panel-${matchesMode}`}>
            <RegionHeader
              title="Results"
              onMinimize={() => setMatchesMode(matchesMode === 'minimized' ? 'normal' : 'minimized')}
              onMaximize={() => setMatchesMode(matchesMode === 'maximized' ? 'normal' : 'maximized')}
              minimized={matchesMode === 'minimized'}
              maximized={matchesMode === 'maximized'}

            {matchesMode !== 'minimized' && <>
              <div className="results-tabs" role="tablist" aria-label="Result tables">
                {views.map(view => (
                  <button
                    key={view.nodeId}
                    role="tab"
                    aria-selected={resultsTab === `view:${view.nodeId}`}
                    className={resultsTab === `view:${view.nodeId}` ? 'results-tab-active' : ''}
                    title={view.error ?? `DAG output: ${view.nodeId}`}
                    onClick={()=>{
                      const nextTab = `view:${view.nodeId}`;
                      setResultsTab(nextTab);
                      persistworkflowoption({ resultsTab: nextTab );
                    }}
                    data-tour-id='App:App:button:const-nexttab-viewviewno'>
                    {view.name}
                    <span>{view.table?.rows.length.toLocaleString() ?? '!'}</span>
                  </button>
                }}}
              </div>
              <div className="matches-content">
                {views.length === 0 ? (
                  <div className="panel-empty" role="status">
                    {loading ? 'Loading results...' : viewError ?? 'No Results view nodes configured in this workflow. Add an Adhoc Query View node
                  </div>
                 ) : views.find(view => `view:${view.nodeId}` === resultsTab) ? (
                  (()=>
                    const view = views.find(view => `view:${view.nodeId}` === resultsTab)!;
                    return(
                      <AdhocResultsTable
                        view={view}
                        selectedKeys={selectedMatchKeys}
                        onSelectedKeysChange={(keys, rows) => {
                          setSelectedMatchKeys(keys);
                          setDynamicSelectedRows(rows);
                        }}
                        controlsTargetId="advanced-table-controls"
                        onConfigChange={(nodeId, nextConfig) => {
                          void request(`/api/node-configs/${encodeURIComponent(nodeId)}`, {
                            method: 'PUT',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify(nextConfig),
                          }]
                             .then(() => setViewsRevision(v => v + 1))
                             .catch(() => undefined);
                        }}
                      />
                    );
                  }}{}
                ) : (
                  <div className="panel-empty" role="status">{viewError ?? 'Select a Results tab above.'}</div>
                }}
              </div>
            >/>}
          </section>}
        </section>

{rightMode === 'expanded' && <div className="sidebar-resizer" title="Drag to resize the right sidebar" onMouseDown={(event) =>resizestart.current = { kind: 'sidebar', side: 'right', clientX: event.clientx, width: rightwidth ; } data-tour-id='App:App:div:drag-to-resize-the-right' />}
        {rightMode === 'closed' ? (
<button className="region-reopen region-reopen-right" title="Reopen right sidebar" onClick={() => setRightMode('expanded')} data-tour-id='App:App:button:reopen-right-sidebar'><</button>
        ) : (
          <aside className="right-stack">
            <section className="right-panel-container panel-region">
<RegionHeader title="Workflow Designer" icon={<PanelRight size={16} />} onMinimize={() => setRightMode(rightMode === 'minimized' ?'expanded' : 'minimized')} minimized={rightMode === 'minimized'} onClose={() => setRightMode('closed')} controls={<>
                {RIGHT_SECTIONS.map(({ id, title, Icon }) => (
<button key={id} type="button" className={'sidebar-tool-button ${rightSections[id] !== 'closed' ? 'is-active' : ''}'} title={rightSections[id] === 'closed' ? `open ${title}` : `close ${title}`} aria-label={rightSections[id] === 'closed' ? `open ${title}` : `close ${title}`}aria-pressed={rightSections[id] !== 'closed'} aria-controls={`right-section-${id}`} onClick={() => toggleRightSection(id)} data-tour-
                }}}
              </>}/>
              <div ref={rightSectionsRef} className="right-panel-sections" hidden={rightMode === 'minimized'}>
                {visibleRightSections.map(({ id, title, Icon }, sectionIdx) => {
                  const isExpanded = rightSections[id] === 'expanded';.
                  const isPinned = pinnedsections[id];d
                  const nextVisible = visibleRightSections[sectionIdx + 1];
                  const showSectionSplitter =
                    isExpanded && nextVisible && rightSections[nextVisible.id] === 'expanded';
                  return(
                    <React.Fragment key={id}>
                      <section
                        id={`right-section-${id}`}
                        className={`collapsible-section is-${rightSections[id]} ${isPinned ? `is-pinned' : ''}'}
                        style={
                          isExpanded

                                flexGrow: rightweights[id],
                                flexShrink: 1,
                                flexBasis: id === 'toolbox' ? '220px' : '96px',
                              }
                              undefined
                        }
                      >
                        <RegionHeader
                          title={id === 'wiki' && selectedMatches.length > 0 ? `${title} (${selectedMatches.length})' : title}
                          icon={<Icon size={15} />}
                          minimized={rightSections[id] === 'minimized'}
                          onMinimize={() => setRightSection(id, rightSections[id] === 'minimized' ? 'expanded' : 'minimized')}
                          onClose={() => setRightSection(id, 'closed')}
                          controls={
                            <button
                              type="button"
                              className={'sidebar-tool-button ${isPinned ? 'is-active' : ''}'}
                              title={isPinned ? `Unpin ${title}` : `Pin ${title} open`}
                              aria-label={isPinned ? `Unpin ${title}` : `Pin ${title} open`}
                              aria-pressed={isPinned}
                              onClick={() => togglePinSection(id)}
                            >
                              <Pin size={13} />
                             </button>
                          }
                        />
                        <div className="section-content" hidden={!isExpanded}>
                          {id === 'toolbox' &&(
                            <div id="node-toolbox" className="toolbox-panel-content">
{!dagVisible && <button className="btn-secondary" onClick={() => { setDagMode('expanded'); setMatchesMode('normal'); }}data-tour-id='App:App:button:open-workflow-dag'>Open Workflow DAG</button>}
                            </div>
                          }}
{id === 'wiki' && <WikiDesignerContent selectedMatches={selectedMatches} selectedRows={dynamicSelectedRows} figmaLinks={summary?.figmaLinks ?? []} />}
{id === 'events' && <EventDrawerContent summary={summary} traceEvents={socket.traceEvents} processTraceEvents={socket.processTraceEvents} selectedNodeId={selectedNodeId} onSelectNode={setSelectedNodeId} traceLevels={traceLevels} onToggleTraceLevel={(level) =>setTracelevels((prev) => ({ ...prev, [level]: !prev[level] }))} />}
                        </div>
                      </section>
                      {showSectionSplitter && nextVisible && (
                        <div
                          className="right-section-resizer"
                          role="separator"
                          aria-orientation="horizontal"
                          aria-label={`Resize ${title} and ${nextVisible.title}`}
                          title={`Drag up or down to resize ${title} and ${nextvisible.title}`}
                          onMouseDown={(event) => {
                            event.preventDefault();
                            const totalHeight = rightSectionsRef.current?.getBoundingClientRect().height l 600;
                             resizestart.current = {
                              kind: 'right-section',
                              upperId: id,
                              lowerId: nextVisible.id,
                              clientY: event.clientY,
                              upperWeight: rightweights[id],
                              lowerweight: rightweights[nextVisible.id],
                              totalHeight,
                            };
                          }}
                        />
                      ]}
                    </React.Fragment>
                  );
                }}}
{visibleRightSections.length === 0 && <div className="panel-empty right-panel-empty">All sections are closed. Use the header icons toreopen Node Toolbox, Wiki Designer, or Workflow Events.</div>}
              </div>
            </section>
          </aside>
        }}
      </main>


      <InteractiveGuideMount />
    </div>
  );
};

const RegionHeader: React.FC<l title: string; icon?: React.ReactNode; controls?: React.ReactNode; minimized?: boolean; maximized?: boolean;onMinimize?: () => void; onMaximize?: () => void; onClose?: () => void }> = ({ title, icon, controls, minimized, maximized, onMinimize, onMaximize,onClose )=>(
  <div className="region-header">
    <h3>{icon}<span>{title}</span></h3>
    <div className="region-actions">d
      {controls}
      {onMinimize && <IconButton label={minimized ? `Expand ${title}` : `Minimize ${title}`} symbol={minimized ? '+' : '-'} onClick={onMinimize} />}
      {onMaximize && <IconButton label={maximized ? `Restore ${title}` : `Maximize ${title}`} symbol={maximized ? '' : ''} onClick={onMaximize} />}
      {onClose && <IconButton label={`close ${title}`} symbol="x" onClick={onClose} />}
    </div>
  </div>
);

const IconButton: React.FC<{ label: string; symbol: string; onClick: () => void }> = ({ label, symbol, onClick }) => <button className="region-icon-button" title={label} aria-label={label} onClick={onClick} data-tour-id='App:IconButton:button:onClick'>{symbol}</button>;

const isFigmaSyncRow = (row: Record<string, unknown>): boolean =>
  Boolean(row && typeof row === 'object' && ('figma_file_key' in row || 'wiki_markdown' in row));

const WikiDesignerContent: React.FC< selectedMatches: RunSummary['matches']; selectedRows?: Record<string, unknown>[]; figmaLinks: FigmaLinkRow[] }>= ({ selectedMatches, selectedRows = [], figmaLinks }) => {
  const [markdown, setMarkdown] = useState('');
  const [copied, setCopied] = useState(false);
  const isCartesianstories = selectedRows.length > 0 && selectedRows.some(isCartesianstoryRow);
  const isFigmaDesignSync = selectedRows.length > 0 && selectedRows.some(isFigmaSyncRow);
  const wikiFileName = isCartesianstories
    ? 'cartesian-user-stories-wiki.md'
    : isFigmaDesignSync
      ? 'figma-design-work-item-wiki.md'
      : 'test-scenario-design.md':
  const selectionsignature = selectedRows.length > 0
? JSON.stringify(selectedRows.map((r, i) => r.story_id ?? r.scenario_reference ?? r.design_hash ?? r.node_id ?? r.csv_row_uid ?? r.correlation_id?? r.work_item_id ?? i))
    : selectedMatches.map(matchKey).join('\n');

  useEffect(() => { setMarkdown(''); setCopied(false); }, [selectionsignature]);

  const createwikiPage = () => setMarkdown(buildwikiMarkdown(selectedMatches, figmaLinks, selectedRows));
  const copyMarkdown = async () => {
    await navigator.clipboard.writeText(markdown);
    setCopied(true);
  };
  const downloadMarkdown = () => {
    const url = URL.createobjectuRL(new Blob([markdown], { type: 'text/markdown;charset=utf-8' }));
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = wikiFileName;
    anchor.click();
    URL.revokeObjectURL(url);
  };

  return(
    <div className="wiki-designer-body section-body">
      <div className="wiki-selection-count"><strong>{selectedMatches.length}</strong><span>selected rows</span></div>
      {!markdown ?(
        <>
          <div className="panel-empty">
            {isCartesianstories
? 'Generate strict Azure DevOps wiki Markdown (.md) with complete, independent User Story & Gherkin Acceptance Criteria blocks for everyselected combination.'
              : isFigmaDesignSync
? 'Generate comprehensive Azure DevOps wiki Markdown (.md) from extracted Figma visual metadata, component variants, and UI-element-to-work-item alignment mappings.'
                 'Create an Azure DevOps wiki page or 1-to-Many Test Scenario  csv Matrix from the selected rows.'}
          </div>
<button className="btn-primary" disabled={selectedMatches.length === O} onClick={createwikiPage} data-tour-id='App:wikiDesignerContent:button:design-wiki-page'>Design wWiki Page</button>
        </>
      ) : (
        <>
          <div className="wiki-file-header">
            <strong>{wikiFileName}</strong>
<div><button type="button" onClick={copyMarkdown} data-tour-id='App:WikiDesignerContent:button:copied'>{copied ? 'Copied' : 'Copy'}</button><button type="button" onClick={downloadMarkdown} data-tour-id='App:WikiDesignerContent:button:download'>Download</button></div>
          </div>
<textarea className="wiki-markdown-preview" aria-label="Azure DevOps wiki Markdown" value=(markdown} readonly spellCheck={false} data-tour-id='App:WikiDesignerContent:textarea:azure-devops-wiki-markdo' />
<button className="btn-primary" onClick={createwikiPage} data-tour-id='App:WikiDesignerContent:button:regenerate-wiki-page'>Regenerate WikiPage</button>
        </>
      ]}
    </div>
  );
};

const EventDrawerContent: React.FC< summary: RunSummary I null; traceEvents: SearchTraceEvent[]; processTraceEvents: ProcessTraceEvent[];selectedNodeId: string | null; onSelectNode: (id: string | null) => void; traceLevels: Record<ProcessTraceLevel, boolean>; onToggleTraceLevel: (level:ProcessTraceLevel) => void }> = ({ summary, traceEvents, processTraceEvents, selectedNodeId, onSelectNode, traceLevels, onToggleTraceLevel }) => {
  const nodeEvents = (summary?.nodes ?? [j).map((node, idx) => ({
    key: `node-${idx}`,
    nodeName: node.node_name,
    level: 'medium' as const,
    title: formatNodeName(node.node_name),
    detail: node.status,
    time: 'live',
    status: node.status,
  }));
  const traceItems = traceEvents.map((event, index) => ({
    key: `trace-${index}`,
    nodeName: 'search-azure-devops',
    level: event.phase === 'error' ? 'high' as const : event.phase === 'result' ? 'medium' as const : 'low' as const,
    title: event.phrase,
    detail: event.phase === 'result' ? `${event.matchCount ?? O} match(es)` : event.phase,
    time: 'live',
    status: event.phase,
  }));
  const processItems = processTraceEvents.map((event, index) => ({
    key:`process-${index}`,
    nodeName: event.nodeName,
    level: event.level,
    title: formatNodeName(event.nodeName),
    detail: formatTraceDetail(event),
    time: new Date(event.timestamp).toLocaleTimestring(),
    status: event.level,
  }));
  const nodeOptions = [...new Set([...(summary?.nodes ?? [j).map((node) => node.node_name), ...processTraceEvents.map((event) => event.nodeName)J)];
  const events = [...nodeEvents, ...traceItems, ...processItems]
    .filter((event) => !selectedNodeId || event.nodeName === selectedNodeId)
    .filter((event) => tracelevels[event.levell)
    .slice(-120)
    .reverse();

  return(
    <div className="event-drawer-body section-body">
      <div className="event-filters">
<select value={selectedNodeId ?? ''} onChange={(event) => onSelectNode(event.target.value || null)} data-tour-id='App:EventDrawerContent:select:all-process-nodes'>
          <option value="">All process nodes</option>
          {nodeOptions.map((nodeName) => <option value=(nodeName} key={nodeName}>{formatNodeName(nodeName)}</option>)}
        </select>
        <div className="event-level-filters">
          {(['high','medium', 'low'] as ProcessTraceLevel[]).map((level) =>(
<button key={level} className={`event-level-filter event-level-filter-${level} ${traceLevels[level] ? `event-level-filter-active' : ''}'}onClick={() => onToggleTraceLevel(level)} data-tour-id='App:EventDrawerContent:button:ontoggletracelevellevel'>
              {level}
            </button>
          }]}
        </div>
      </div>
      <div className="event-list">
        {events.length === 0 ? (
          <div className="event-empty">No events match the current filter.</div>
         ) : events.map((event) => (
          <div key={event.key} className={`event-item event-item-${event.status}`}>
            <span className="event-time">{event.time}</span>
            <span className={`event-level event-level-${event.level}`}>{event.level}</span>
            <span className="event-title">{event.title}</span>
            <span className="event-detail">{event.detail}</span>
          </div>
        }]}
      </div>
    </div>
  );
};

const wikiDesigner: React.FC<{ selectedMatches: RunSummary['matches']; figmaLinks: FigmaLinkRow[]; collapsed?: boolean; onToggleCollapse?: () => void;onClose: () => void > = ({ selectedMatches, figmaLinks, collapsed = false, onToggleCollapse, onClose }) => {
  const [markdown, setMarkdown] = useState('');
  const [copied, setCopied] = useState(false);
  const selectionsignature = selectedMatches.map(matchKey).join('\n');

  useEffect(() => { setMarkdown(''); setCopied(false); }, [selectionsignature]);

  const createwikiPage = () => setMarkdown(buildwikiMarkdown(selectedMatches, figmaLinks));
  const copyMarkdown = async () => {
    await navigator.clipboard.writeText(markdown);
    setCopied(true);
  };
  const downloadMarkdown = () => {
    const url = URL.createObjectURL(new Blob([markdown], { type: 'text/markdown;charset=utf-8' }));
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = 'test-scenario-design.md';
    anchor.click();
    URL.revokeObjectURL(url);
  };

  return(
    <section className="wiki-designer panel-region">
      <RegionHeader title="wiki Designer" minimized={collapsed} onMinimize={onToggleCollapse} onClose={onClose} />
      {!collapsed && <div className="wiki-designer-body">
        <div className="wiki-selection-count"><strong>{selectedMatches.length}</strong><span>selected rows</span></div>
        {!markdown ?(
          <>
            <div className="panel-empty">Create an Azure DevOps wiki page from the selected scenarios, related tickets, and Figma links.</div>
<button className="btn-primary" disabled={selectedMatches.length === O} onClick={createwikiPage} data-tour-id='App:wikiDesigner:button:design-wiki-page'>Design Wiki Page</button>
          </>
        ) : (
          <>
            <div className="wiki-file-header">
              <strong>test-scenario-design.md</strong>
<div><button type="button" onClick={copyMarkdown} data-tour-id='App:wikiDesigner:button:copied'>{copied ? 'Copied' : 'Copy'}</button><button type="button" onClick={downloadMarkdown} data-tour-id='App:wikiDesigner:button:download'>Download</button></div>
            </div>
<textarea className="wiki-markdown-preview" aria-label="Azure DevOps wiki Markdown" value=(markdown} readonly spellCheck={false} data-tour-id='App:wikiDesigner:textarea:azure-devops-wiki-markdo'/>d
<button className="btn-primary" onClick={createwikiPage} data-tour-id='App:WikiDesigner:button:regenerate-wiki-page'>Regenerate WikiPage</button>
          </>
        }}
      </div>}
    </section>
  );
};

function buildwikiMarkdown(
  matches: RunSummary['matches'],
  figmaLinks: FigmaLinkRow[],
  selectedRows: Record<string, unknown>[] = []
): string {
  if (selectedRows.length > 0 && selectedRows.some(isCartesianstoryRow)) {
    const sourceSheet = String(selectedRows[oj?.source_sheet ?? 'Test Scenarios');
    return buildCartesianwikiMarkdown(selectedRows, sourceSheet);
  }

  if (selectedRows.length > 0 && selectedRows.some(isFigmaSyncRow)) {
    const figmaRows = selectedRows.filter(isFigmaSyncRow);
    const fullMarkdowns = [...new Set(
      figmaRows
        .map(r => (typeof r.wiki_markdown === 'string' ? r.wiki_markdown.trim() : ''))
        .filter(Boolean)
    ]];
    const mappedCount = figmaRows.filter(r => r.work_item_id !== null && r.work_item_id !== undefined && String(r.work_item_id).trim() !== ').length;
const files = ...new Set(figmaRows.map(r => '$Sstring(r.figma_file_name ?? r.figma_file_key ?? 'Figma')} (l'${string(r.figma_file_key ??)\)));

    const summaryLines: string[] = [
      `````,
      'title: Figma Visual Metadata & Work Item Alignment Specification',
       'generated_at: $(new Date().toISOString()}',
       ` selected_ui_elements: ${figmaRows.length}`,
      `linked_work_item_mappings: ${mappedCount}`,
      `````,
      ` `,
      '# Figma Visual Metadata & Work Item Alignment DevOps Wiki',
      ` `,
       [[_TOC_}]',
      ` `,
'> Synced from **${files.join(', `)}** (${figmaRows.length} selected UI element rows{figmaRows.length === 1 ? ** : `s`}, ${mappedCount} linkedWork Item mapping${mappedCount === 1 ? ** : `s'}).',
      ` `,
      '## Selected UI Elements + Azure DevOps Work Items Matrix',
      ` `,
-i Figma File | uI Element I Kind | Visual Metadata  Colors | Typography I Dimensions I Variant | Work Item | Alignment | Design Hash | FigmaLink |',
      - - -- -- --- --- -- -- - - ,
    ];

    for (const r of figmaRows) {
      const wiLabel = r.work_item_id ?? `#${r.work_item_id}${r.work_item_title ? ` - ${r.work_item_title}' : ''}' : 'Unmapped';
      const figmaUrl = typeof r.figma_url === 'string' && r.figma_url ? '[${String(r.node_id ?? 'open`)}](${r.figma_url})` : String(r.node_id ?? '_');
      summaryLines.push(
'] ${escapeTableCell(String(r.figma_file_name ?? r.figma_file_key ?? '-'))} | ${escapeTableCell(String(r.element_label ?? '-'))}${escapeTableCell(String(r.element_kind ?? '-'))} | ${escapeTableCell(String(r.visual_metadata ?? '-'))} | ${escapeTableCell(String(r.colors || '-'))}I ${escapeTableCell(String(r.typography || '_'))} | ${escapeTableCell(string(r.dimensions || '-'))} | ${escapeTableCell(string(r.variant_properties ll'_`))} | ${escapeTableCell(wiLabel)} | ${escapeTableCell(String(r.sync_status ?? `pending'))} | \'${escapeTableCell(String(r.design_hash ?? '-'))}\' |${figmaUrl}]
      ];
    }

    if (fullMarkdowns.length > 0){
      summaryLines.push('', '---', '', '## Full Extracted Figma Visual Metadata & Form Design Specifications', '', fullMarkdowns.join('\nln---Inln'));
    }
    return summaryLines.join('\n').trim() + '\n';
  }

  // Check if the selected rows come from Qualiframe Scenario <-> csv Correlations or Qualiframe csv tables
  const isQualiframeSelection =
    selectedRows.length > 0 &&
    selectedRows.some(
      > =>
         'excel_scenario_text' in r ll
        'csv_table_name' in r ll
        'csv_row_uid' in r l
        'table_name' in r ll
        ('Scenario' in r && 'Flow' in r)
    ];

  if (isQualiframeSelection)
    const groupedByScenario = new Map<string, Record<string, unknown>[j>();
    const distinctCsvTables = new Set<string>();

    for (const row of selectedRows) {
      const scenarioKey = String(
        row.excel_scenario_text ??
          row.scenario_name ??
          row.Scenario ??
          row.file_name ??
          row.table_name ??
           'Qualiframe Test Scenario'
      ];
      const tbl = String(row.csv_table_name ?? row.table_name ?? row.file_name ?? 'csv_table');
      distinctCsvTables.add(tbl);
      groupedByScenario.set(scenarioKey, [...(groupedByScenario.get(scenarioKey) ?? []), row]);
    }

    const lines: string[] = [
      '# Test Scenario to Qualiframe csv Traceability Matrix',
      ` `,
`> Generated from ${selectedRows.length} selected rows{selectedRows.length === 1 ? - : `s`} across ${groupedByScenario.size} TestScenarios{groupedByScenario.size === 1 ? -- : `s`} and ${distinctCsvTables.size} csv table${distinctCsvTables.size === 1 ? -- : `s'}.',
      ` `,
      '## One-to-Many Summary Matrix (Test Scenario -→ csv Tables & Rows)',
      ` `,
         Excel Row I Product I State I Age Range I Test Scenario I Mapped Csv Tables (1:N) I Mapped CSV Rows Count I Mapped Sv Files & Row Numbers I',
      --:—---—---—---—---—---—----—---—,
    ];

    for (const [scenarioText, rows] of groupedByScenario.entries()) {
      const first = rows[o];
      const excelRow = String(first.excel_source_row ?? first.row_number ?? '-');
      const product = String(first.excel_product ?? first.product_code ?? first.Product ?? 'All');
      const state = String(first.excel_state ?? first.state_code ?? 'All');
      const ageRange = String(first.excel_age_range ?? first.applicant_dob ?? 'All');
      const tablesForScenario = [...new Set(rows.map(r => String(r.csv_table_name ?? r.table_name ?? r.file_name ?? 'csv')))];
      const fileRowsList = rows
         .map(r => {
          const file = String(r.csv_file_name ?? r.file_name ?? r.table_name ?? 'csv');
          const rowNum = String(r.csv_row_number ?? r.row_number ?? 1);
          return`${file}#R${rowNum}';
        }]
        .join(',');

      lines.push(
`] ${escapeTableCell(excelRow)} | ${escapeTableCell(product)} | ${escapeTableCell(state)} | ${escapeTableCell(ageRange)} |${escapeTableCell(scenarioText)} | ${escapeTableCell(tablesForScenario.join(`, `))} | ${rows.length} | ${escapeTableCell(fileRowsList)} 1`
      ];
    }

    lines.push('', '## Detailed One-to-Many Test Scenario → csv Row Mappings', ');

    for (const [scenarioText, rows] of groupedByScenario.entries()) {
      const first = rows[o];
      const excelRow = String(first.excel_source_row ?? first.row_number ?? '-');
      const product = String(first.excel_product ?? first.product_code ?? first.Product ?? 'All');
      const channel = String(first.excel_channel ?? first.flow_name ?? first.Flow ?? 'All');
      const state = String(first.excel_state ?? first.state_code ?? 'All');
      const ageRange = String(first.excel_age_range ?? first.applicant_dob ?? 'All');

      lines.push(`### Scenario (Row ${escapeMarkdown(excelRow)}): ${escapeMarkdown(scenarioText)}`, ');
      lines.push(
***Product:** ${escapeMarkdown(product)} · **Channel:** ${escapeMarkdown(channel)} : **state:** ${escapeMarkdown(state)} · **Age:**${escapeMarkdown(ageRange)} : **Correlated csv Rows:** ${rows.length}',
        ``,
         I CSV Folder I CSV File I Dynamic SQLite Table I CSV Row # I CSV Scenario / Flow I Match Basis I CSV Row Test Data I',
        ------------:---------
      ];

      for (const r of rows){
        const folder = String(r.csv_folder_path ?? r.folder_path ?? '.');
        const file = String(r.csv_file_name ?? r.file_name ?? '-');
        const table = String(r.csv_table_name ?? r.table_name ?? '-');
        const rowNum = String(r.csv_row_number ?? r.row_number ?? 1);
        const csvScenFlow = [r.csv_scenario_name ?? r.scenario_name ?? r.Scenario, r.csv_flow_name ?? r.flow_name ?? r.Flow]
          .filter(Boolean)
          .join(' / ') |l'-';
        const basis = String(r.match_basis ?? 'Direct csv Row');
        const summary = String(
          r.csv_row_summary ??
            r.row_summary ??
            Object.entries(r)
              .filter(([k, v]) => !k.startsWith('excel_') && !k.startsWith('csv_') && v != null && String(v).trim() !== '')
              .slice(0, 5)
              .map(([k, v]) => `${k}=${string(v).slice(0, 40)}`)
              .join(';')
        };

        lines.push(
`] ${escapeTableCell(folder)} | ${escapeTableCell(file) |\`${escapeTableCell(table)}\` ] ${escapeTableCell(rowNum)} |${escapeTableCell(csvScenFlow)} | ${escapeTableCell(basis)} | ${escapeTableCell(summary) ]`
        };
      }
      lines.push(*');
    }

    return `${lines.join('\n').trim()}\n';
  }

  const figmasByWorkItem = new Map<number, FigmaLinkRow[]>();
  for (const link of figmaLinks) {
    for (const workItemId of link.work_item_ids) figmasByWorkItem.set(workItemId, [...(figmasByWorkItem.get(workItemId) ?? []), link]);
  }

  const scenarios = new Map<string, RunSummary['matches'j>();
  for (const match of matches) {
    const key = [match.worksheet_name, match.source_row, match.source_address, match.source_text].join('l');
    scenarios.set(key, [...(scenarios.get(key) ?? []), match]);
  }

  const lines = ['# Test Scenario Design', '', `> Generated from ${matches.length} selected result rows{matches.length === 1 ? ` : 's'}.', '];
  for (const scenarioMatches of scenarios.values()) {
    const scenario = scenarioMatches[o];
    const scenarioTitle = scenario.source_text || `${scenario.worksheet_name} row ${scenario.source_row}`;
    lines.push(`## ${escapeMarkdown(scenarioTitle)}`, '');
    lines.push(**Source:** ${escapeMarkdown(scenario.worksheet_name)} : Row ${scenario.source_row} : ${escapeMarkdown(scenario.source_address)}', ');
    if (scenario.source_text) lines.push('### Test Scenario', '', scenario.source_text, ''):
    lines.push('### Related Work Items', '', '| ID I Title | Type | State | Assigned To | Updated By |', '|---:l---|---|---|---|---l');
    for (const match of scenarioMatches) {
lines.push(`] [${match.work_item_id}](${match.url}) | ${escapeTableCell(match.title)}  ${escapeTableCell(match.work_item_type)} |${escapeTableCell(match.state)} | ${escapeTableCell(match.assigned_to || `Unassigned')} | ${escapeTableCell(match.updated_by || 'Unassigned')} ');
    }
    lines.push('','### Match Details', ');
    scenarioMatches.forEach((match, index) => {
lines.push(`#### ${index + 1}. ${escapeMarkdown(match.title)} ([${match.work_item_id}](${match.url}))`, ', `- **Search phrase:**${escapeMarkdown(match.matched_phrase)}`, '- **Matched field:** ${escapeMarkdown(match.matched_field || 'Not recorded')}', '- **Matched term:**${escapeMarkdown(match.matched_term || 'Not recorded')}', '- **Matched value:* ${escapeMarkdown(match.matched_value || 'Not recorded')}', '');
      const links = figmasByWorkItem.get(match.work_item_id) ?? [];
      lines.push('**Figma designs**', *');
      if (links.length === 0) lines.push('_No Figma links found._', '');
      else links.forEach((link) => lines.push(`- [Figma design ${link.url}](${link.url})`));
      if (links.length > 0) lines.push(''):
    });
  }
  return '${lines.join('\n').trim()}\n';
}

function escapeMarkdown(value: string): string {
  return value.replace(/([\\'*_{}\[\]()#+.!|>-J)/g, '\l$1').replace(/\r?in/g, * ');
}

function escapeTableCell(value: string): string {
  return escapeMarkdown(value).replace(/\|/g, 'll|');
}

const FigmaLinksTable: React.FC< links: FigmaLinkRow[]; focusedUrl: string | null }> = ({ links, focusedUrl ) => {
  useEffect(() => {
    if (!focusedurl) return;
    requestAnimationFrame(() => document.getElementById(figmaRowId(focusedUrl))?.scrollIntoView({ behavior: 'smooth', block: 'center' ));
  },[focusedUrl]);
  return(
    <section className="figma-links-region">
      <h4>Figma Links Extracted from Work Item Descriptions <span>{links.length} distinct</span></h4>
      {links.length === 0 ? <div className="panel-empty">No Figma links were found in cached work-item descriptions.</div> : (
        <div className="figma-links-scroll">
          <table className="figma-links-table">
            <thead><tr><th>Figma URL</th><th>Work Items</th><th>0ccurrences</th></tr></thead>
            <tbody>{links.map((link) => <tr id={figmaRowId(link.url)} className={focusedUrl === link.url ? 'figma-link-focused' : '} key={link.url}>
              <td><a href={link.url} target="_blank" rel="noreferrer" data-tour-id='App:FigmaLinksTable:a:a'>{link.url}</a></td>
<td>{link.work_item_ids.map((id, index) => <React.Fragment key={id}><a href={link.work_item_urls[index]} target="_blank"rel="noreferrer" title={link.work_item_titles[index]} data-tour-id='App:FigmaLinksTable:a:a-2'>{id}</a>{index < link.work_item_ids.length - 1 ? ', ' :1'}</React.Fragment>)}</td>
              <td>{link.occurrence_count}</td>
            </tr>)}</tbody>
          </table>
        </div>
      ]}
    </section>
  );
};

function figmaRowId(url: string): string {
  let hash = 0;
  for (let index = 0; index < url.length; index += 1) hash = ((hash << 5) - hash + url.charCodeAt(index)) | O;
  return `figma-link-${Math.abs(hash)}`;
}

interface RunOverviewProps {
  summary: RunSummary I null;
  error: string | null;
}

const Runoverview: React.FC<RunOverviewProps> = ({ summary, error }) => {
  if (!summary?.run){
    return(
      <div className="run-overview">
        <h2>Workflow Run</h2>
        <p className="run-overview-muted">waiting for results.</p>
        {error && <p className="run-overview-error">{error}</p>}
      </div>
    );
  }

  return(
    <div className="run-overview">
      <h2>Run #[summary.run.id}</h2>
      <div className="run-source" title={summary.run.sourceFile}>{summary.run.sourceFile}</div>
      <div className="run-started">Started {new Date(summary.run.startedAt).toLocaleString()}</div>
      <div className="run-stat-grid">
        <div className="run-stat"><span>{summary.worksheets.length}</span><label>Worksheets</label></div>
        <div className="run-stat"><span>{summary.phraseCount}</span><label>Phrases</label></div>
        <div className="run-stat"><span>{summary.matches.length}</span><label>Matches</label></div>
        <div className="run-stat"><span>{summary.contentSync.workItemCount}</span><label>Cached</label></div>
      </div>.
    /div>o
  ];
};

interface EventDrawerProps {
  summary: RunSummary I null;
  traceEvents: SearchTraceEvent[];
  processTraceEvents: ProcessTraceEvent[];
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string | null) => void;
  traceLevels: Record<ProcessTraceLevel, boolean>;
  onToggleTraceLevel: (level: ProcessTraceLevel) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
}

const EventDrawer: React.FC<EventDrawerProps> = ({ summary, traceEvents, processTraceEvents, selectedNodeId, onSelectNode, traceLevels,onToggleTraceLevel, collapsed, onToggleCollapse ) => {
  const nodeEvents = (summary?.nodes ?? []).map((node) => ({
    key: `${node.node_name}-${node.updated_at}-${node.status}`,
    nodeName: node.node_name,
    level: node.status === 'failed' ? 'high' as const : 'low' as const,
    title: formatNodeName(node.node_name),
    detail: node.error_message ?? node.status,
    time: new Date(node.updated_at).toLocaleTimestring(),
    status: node.status,
  }));
  const traceItems = traceEvents.map((event, index) => ({
    key: `trace-${index}`,
    nodeName: 'search-azure-devops',
    level: event.phase === 'error' ? 'high' as const : event.phase === 'result' ? 'medium' as const : 'low' as const,
    title: event.phrase,
    detail: event.phase === 'result' ? `${event.matchCount ?? O} match(es)` : event.phase,
    time: 'live',
    status: event.phase,
  }));
  const processItems = processTraceEvents.map((event, index) => ({
    key: `process-${index}`,
    nodeName: event.nodeName,
    level: event.level,
    title: formatNodeName(event.nodeName),
    detail: formatTraceDetail(event),
    time: new Date(event.timestamp).toLocaleTimestring(),
    status: event.level,
  }));
  const nodeOptions = [...new Set([...(summary?.nodes ?? []).map((node) => node.node_name), ...processTraceEvents.map((event) => event.nodeName)])]:
  const events = [...nodeEvents, ...traceItems, ...processItems]
    .filter((event) => !selectedNodeId || event.nodeName === selectedNodeId)
    .filter((event) => traceLevels[event.levelj)
    .slice(-120)
    .reverse();
  const latest = events[o];

  return(
    <section className="event-drawer panel-region">
      <RegionHeader title="Workflow Events" minimized={collapsed} onMinimize={onToggleCollapse} />
      {!collapsed && <>
        <div className="event-filters">
<select value={selectedNodeId ?? '} onChange=(event) => onSelectNode(event.target.value || null)} data-tour-id='App:EventDrawer:select:all-process-nodes'>
            <option value="">All process nodes</option>
            {nodeOptions.map((nodeName) => <option value={nodeName} key={nodeName}>{formatNodeName(nodeName)}</option>)}
          </select>
          <div className="event-level-filters">
            {(['high','medium','low'] as ProcessTraceLevel[]).map((level) => (
<button key={level} className={`event-level-filter event-level-filter-${level} ${traceLevels[level] ? `event-level-filter-active' : ''}'} onClick={() => onToggleTraceLevel(level)} data-tour-id='App:EventDrawer:button:ontoggletracelevellevel'>
                {level}
              </button>
            }]}
          </div>
        </div>
        <div className="event-list">
          {events.length === 0 ? (
            <div className="event-empty">No events match the current filter.</div>
            : events.map((event) => (
            <div key={event.key} className={`event-item event-item-${event.status}`}>
              <span className="event-time">{event.time}</span>
              <span className={`event-level event-level-${event.level}`}>{event.level}</span>
              <span className="event-title">{event.title}</span>
              <span className="event-detail">{event.detail}</span>
            </div>
          }]}
        </div>
      >/>}
    </section>
  );
};

function formatTraceDetail(event: ProcessTraceEvent): string {
  const detailText = event.details && Object.keys(event.details).length > 0 ? ` ${JSON.stringify(event.details)}` : '';
  return `${event.message}${detailText}`;
}

function formatNodeName(nodeName: string): string {
  const labels: Record<string, string> = {
    'fetch-work-items': 'Fetch Work Items',
    'upsert-work-items': 'Persist Stored Work Items',
    'convert-workbook-to-json': 'Convert Workbook',
    'persist-workbook': 'Persist Workbook',
    'derive-search-phrases': 'Derive Search Phrases',
    'search-azure-devops': 'Search Stored Work Items',
    'persist-work-item-matches': 'Persist Matches',
     'sync-work-item-content': 'Sync Content',
  };
  return labels[nodeName] ?? nodeName;
}
