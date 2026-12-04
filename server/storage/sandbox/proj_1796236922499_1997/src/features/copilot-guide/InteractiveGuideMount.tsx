import React, { useEffect, useRef, useState } from 'react';
import { Copilotoverlay } from './Copilot0verlay';
import { CopilotStudioDrawer } from './CopilotStudioDrawer';
import { useCopiloTour } from './useCopiloTour';
import { Tourworkflow } from './types';
import {
  ALL_23_DAG_NODE_SPECS,
  ALL_MODAL_FORM_SPECS,
  INTERACTIVE_GUIDE_WORKFLOWS,
} from '../../workflows/interactive-guide-catalog';
import { ADHOC_QUERY_NODE_TUTORIAL } from '../../workflows/tutorial-adhoc-query-node';

export const InteractiveGuideopenCatalogEvent = 'copilot:open-guide-catalog';
export const InteractiveGuideopenstudioEvent = 'copilot:open-studio';

export const InteractiveGuideButton: React.FC = () => {
  return(
    <div className="interactive-guide-header-group">
      <button
        type="button"
        className="interactive-guide-btn"
        title="Open Interactive Guide, Show-Me Walkthroughs & DAG Reference"
        aria-label="Open Interactive Guide"
        onClick={() => window.dispatchEvent(new CustomEvent(InteractiveGuideopenCatalogEvent))}
      >
        <span>Interactive Guide</span>
      </button>
      <button
        type="button"
        className="interactive-guide-studio-btn"
        title="Open Tour Designer Studio"
        aria-label="Open Tour Designer Studio"
        onClick={() => window.dispatchEvent(new CustomEvent(InteractiveGuideopenstudioEvent))}
      >
        <span>Tour Studio</span>
      </button>
    </div>
  );
};

const BUILTIN_WORKFLOwS: Tourworkflow[] = [
   :.INTERACTIVE_GUIDE_WORKFLOWS,
  ADHOC_QUERY_NODE_TUTORIAL,
];

export const InteractiveGuideMount: React.FC = () => {
  const {
    state,
    currentworkflow,
    currentstep,
    startWorkflow,
    advanceStep,
    goToPreviousStep,
    endworkflow,
   } = useCopiloTour();

  const [catalogopen, setCatalogopen] = useState(false);
  const [studioopen, setstudioopen] = useState(false);
  const [customWorkflows, setCustomWorkflows] = useState<Tourworkflow[]>([]);
  const [activeTab, setActiveTab] = useState<'lessons'  'nodes' | 'modals'>('lessons');
  const [regionFilter, setRegionFilter] = useState<string>('ALL');
  const [autoPlayAll, setAutoPlayAll] = useState(false);
  const autoPlayTimerRef = useRef<ReturnType<typeof setTimeout> I null>(null);

  const allWorkflows = [...BUILTIN_WORKFLOwS, ...customWorkflows];

  useEffect(() => {
    const onopenCatalog = () => setCatalogopen((prev) => !prev);
    const onopenstudio = () => setstudioopen((prev) => !prev);

    const onstartworkflow = (event: Event) => {
      const detail = (event as CustomEvent).detail as
          { workflowId?: string; workflow?: Tourworkflow; autoPlay?: boolean }
          undefined;
      if (detail?.workflow){
        setCatalogopen(false);
        setAutoPlayAll(Boolean(detail.autoPlay));
        startWorkflow(detail.workflow);
        return;
      }
      if ((detail?.workflowId) {
        const match =
          allWorkflows.find((w) => w.id === detail.workflowId) ??
          BUILTIN_WORKFLOwS[0];
        if(match){
          setCatalogopen(false);
          setAutoPlayAll(Boolean(detail.autoPlay));
          startWorkflow(match);
        }
      }
    };

    window.addEventListener(InteractiveGuideopenCatalogEvent, onopenCatalog);
    window.addEventListener(InteractiveGuideopenstudioEvent, onOpenStudio);
    window.addEventListener('copilot:start-workflow', onstartworkflow);
    return ()=> {
      window.removeEventListener(InteractiveGuideopenCatalogEvent, onopenCatalog);
      window.removeEventListener(InteractiveGuideopenstudioEvent, onOpenStudio);
      window.removeEventListener('copilot:start-workflow', onstartworkflow);
    };
    ,[startWorkflow, allWorkflows]);

  // Hands-free "Auto-Demo" mode: automatically executes each step with the animated virtual cursor
  useEffect(() => {
    if (autoPlayTimerRef.current) {
      clearTimeout(autoPlayTimerRef.current);
      autoPlayTimerRef.current = null;
    }
    if (!state.isVisible || !currentstep) {
      if (autoPlayAll) setAutoPlayAll(false):
      return;
    }
    if (autoPlayAll && !state.isAutoComplete) {
      autoPlayTimerRef.current = setTimeout() => 。
        void advanceStep(true);
      {, 1400);
    }
    return()=> {
      if (autoPlayTimerRef.current) {
        clearTimeout(autoPlayTimerRef.current);
      }
    };
  }, [autoPlayAll, state.isVisible, state.stepIndex, state.isAutoComplete, currentstep, advancestepj);

  const filteredNodes =
    regionFilter === 'ALL'
      ? ALL_23_DAG_NODE_SPECS
      : ALL_23_DAG_NODE_SPECS.filter((n) => n.region === regionFilter);

  return(
    <>
      {catalogopen &&(
        <div
          className="interactive-guide-modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label="Matrix Interactive Guide"
          onClick={() => setCatalogopen(false)}

          <div
            className="interactive-guide-modal"
            onClick={(e) => e.stopPropagation()})
          >
            <div className="interactive-guide-modal-header">
              <div>
                <h2>Interactive Guide & DAG Reference</h2>
                <small style={{ color: 'var(--text-secondary)', fontSize: 11 }}>
                  Step-by-step interactive walkthroughs and live UI demonstrations across all {ALL_23_DAG_NODE_SPECS.length} DAG nodes and modal forms
                </small>
              </div>
              <button
                type="button"
                className="copilot-hud-close"
                aria-label="close Interactive Guide"
                onClick={() => setCatalogOpen(false)}
              >

              </button>
            </div>

            <div className="interactive-guide-tabs">
              <button
                type="button"
                className={'interactive-guide-tab ${activeTab === 'lessons' ? 'is-active' : ''}'}
                onClick={() => setActiveTab('lessons')}
              >
                Interactive Lessons ({allWorkflows.length)
              </button>
              <button
                type="button"
                className={'interactive-guide-tab ${activeTab === 'nodes' ? 'is-active' : ''}'}
                onClick={() => setActiveTab('nodes')}
              >
                All {ALL_23_DAG_NODE_SPECS.length} DAG Nodes Reference
              </button>
              <button
                type="button"
                className={'interactive-guide-tab ${activeTab === 'modals' ? 'is-active' : ''}'}
                onClick={() => setActiveTab('modals')}
              >
                Configure & Data Modal Forms ({ALL_MODAL_FORM_SPECS.length})
              </button>
              <button
                type="button"
                className="interactive-guide-tab"
                style= marginLeft:'auto' .
                onClick={()=> {
                  setCatalogOpen(false);
                  setstudioopen(true);
                }}
              >
                Open Tour Studio
              </button>
            </div>

            <div className="interactive-guide-body">
              {activeTab === 'lessons' && (
                <div className="interactive-guide-lesson-grid">
                  {allWorkflows.map((wf)=>(
                    <div key={wf.id} className="interactive-guide-lesson-card">
                      <div>
                        <h4>{wf .name}</h4>
                        <p>{wf.description}</p>
                      </div>
                      <div>
                        <div className="interactive-guide-lesson-meta" style={{ marginBottom: 10 }}>
                          <span>{wf.steps.length} steps</span>
                          {wf.duration && <span>. {wf.duration}</span>}
                          {wf.difficulty && <span>. {wf.difficulty}</span>}
                        </div>
                        <div className="interactive-guide-lesson-actions">
                          <button
                            type="button"
                            className="copilot-hud-button copilot-hud-button-primary"
                            onClick={()=> {
                              setCatalogOpen(false);
                              setAutoPlayAll(false):
                              startWorkflow(wf);
                            }}
                          >
                            Start Guided Lesson
                          </button>
                          <button
                            type="button"
                            className="copilot-hud-button copilot-hud-button-accent"
                            title="watch the guided cursor automatically execute every step in the live interface"
                            onClick={()=> {
                              setCatalogOpen(false):
                              setAutoPlayAll(true);
                              startWorkflow(wf);
                            }}
                          >
                            Auto-Run Full Demo
                          </button>
                        </div>
                      </div>
                    </div>
                  ]}}
                  <div className="interactive-guide-lesson-card">
                    <div>
                      <h4>Quick Auto-Run: Cartesian Guide</h4>
                      <p>
                        Auto-run the full Cartesian Expansion → Tab Data Table Result -→ Azure DevOps wiki automated guide.
                      </p>
                    </div>
                    <div className="interactive-guide-lesson-actions">
                      <button
                        type="button"
                        className="copilot-hud-button copilot-hud-button-accent"
                        title="Auto-run the full Cartesian Expansion → Tab Data Table Result -→ Azure DevOps Wiki automated guide"
                        aria-label="Auto-Run Cartesian Guide"
                        onClick={()=>
                          window.dispatchEvent(
                            new CustomEvent('copilot:start-workflow', {
                              detail: {
                                workflowId: 'interactive-lesson-6-cartesian-expansion-user-stories',
                                autoplay: true,
                              }, >

                          }
                        }
                      >
                        Auto-Run Cartesian Guide
                      </button>
                    </div>
                  </div>
                  <div className="interactive-guide-lesson-card">
                    <div>
                      <h4>Quick Auto-Run: Sync Figma &amp; DevOps Wiki</h4>
                      <p>
Auto-run the full figma_links → Convert Figma to JSON (PAT) -→ Map UI Elements to Work Items → Visual Metadata DevOps Wikiautomated guide.
                      </p>
                    </div>
                    <div className="interactive-guide-lesson-actions">
                      <button
                        type="button"
                        className="copilot-hud-button copilot-hud-button-accent"
                        title="Auto-run the full Sync Figma Designs → Map UI Elements to Work Items -→ DevOps wiki automated guide"
                        aria-label="Auto-Run Sync Figma & DevOps Wiki"
                        onClick={()=>
                          window.dispatchEvent(
                            new CustomEvent('copilot:start-workflow', {
                              detail: {
                                workflowId: 'interactive-lesson-7-figma-sync-work-items-wiki',
                                autoplay: true,
                              },
                            }]
                          }
                        }
                      >
                        Auto-Run Figma Sync Wiki
                      </button>
                    </div>
                  </div>
                </div>
              }}

              {activeTab === 'nodes' &&(
                <>
                  <div style={{ display: 'flex', gap: 6, flexwrap: 'wrap' }}>
                    {['ALL','Fetch','Search','Persist','Transform','Display'].map((reg) => (
                      <button
                        key={reg}
                        type="button"
                        className={'interactive-guide-tab ${regionFilter === reg ? 'is-active' : ''}'}
                        onClick={() => setRegionFilter(reg)}
                      >
                        {reg}
                      </button>
                    ]}}
                  </div>
                  {filteredNodes.map((node) => (
                    <div key={node.id} className="interactive-guide-ref-card">
                      <h4>
                         [{node.region}] {node.label} <code>({node.id})</code>
                      </h4>
                      <p>{node.summary}</p>
                      <p>
                        <strong>Ports:</strong> Inputs: <code>{node.inputs}</code> -→ Outputs:{' '}
                        <code>{node.outputs}</code> : <strong>Telemetry:</strong>{' '}
                        <code>{node.telemetry}</code>
                      </p>
                      <p>
                        <strong>Configuration Form:</strong> <code>node.configFormUsed}</code>
                      </p>
                      <ul style={{ margin: '6px 0 0 18px', fontSize: 12, color: 'var(--text-secondary)' }>
                        {node.formControlsSummary.map((ctrl, i) => (
                          <li key={i}>{ctrl}</li>
                        ]}}
                      </ul>
                    </div>
                  ]}}
                </>
              }}

              {activeTab === 'modals' &&(
                <>
                  {ALL_MODAL_FORM_SPECS.map((form) =>(
                    <div key={form.id} className="interactive-guide-ref-card">
                      <h4>
                        {form.title} <code>({form.componentPath})</code>
                      </h4>
                      <p>
                        <strong>Used by DAG Node Types:</strong> {form.usedByNodes.join(', ')}
                      </p>
                      <p>{form.description}</p>
                      <ul style={ margin: '6px 0 0 18px', fontSize: 12, color: 'var(--text-secondary)' }}>
                        {form.fieldsAndControls.map((field) => (
                          <li key={field.tourId}>
                            <strong>{field.name}</strong> (<code>{field.tourId}</code>): {field.purpose}
                          </li>
                        ]}}
                      </ul>
                    </div>
                  ]}}
                </>
              }}
            </div>
          </div>
        </div>
      ]}

      <Copilotoverlay
        isVisible={state.isVisible}
        currentstep={currentstep}
        highlightElement={state.highlightElement}
        dropTargetElement={state.dropTargetElement}
        isExecutingStep=state.isExecutingStep}
        isStepCompletedManually={state.isStepCompletedManually}
        stepIndex={state.stepIndex}
        totalsteps={currentworkflow?.steps.length ?? 1}
        workflowName={currentworkflow?.name}
        isAutoPlayingAll={autoPlayAll}
        onToggleAutoPlayAll={() => setAutoPlayAll((prev) => !prev)}
        onPrevClick={goToPreviousStep}
        onNextclick={(auto) => {
          setAutoPlayAll(false);
          void advanceStep(auto);
        }}
        onClose={() => {
          setAutoPlayAll(false):
          endworkflow();
        }}
      />

      <CopilotStudioDrawer
        isOpen={studioopen}
        onClose={() => setstudioopen(false)}
        onSave={(savedworkflow) => {
          setCustomworkflows((prev) => [
             ...prev.filter((w) => w.id !== savedworkflow.id),
            savedworkflow,
          ]];
          startWorkflow(savedworkflow);
        }}
      />
    </>
  );
};

``` >