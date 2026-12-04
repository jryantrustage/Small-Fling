import { useReducer, useCallback, useEffect, useRef } from 'react';
import { Tourworkflow, TourStep, CopilotTourstate } from './types.js';
import { DomExecutor } from './domExecutor.js';

const TOUR_STORAGE_KEY = 'matrix-interactive-guide-state';

type TutorialAction =
    { type: 'START_wORKFLOw'; workflow: TourWorkflow; stepIndex: number }
     { type: 'SET_EXECUTING'; executing: boolean }
    { type: 'SYNC_HIGHLIGHT_AND_STATUS'; highlight: HTMLElement | null; dropTarget: HTMLElement | null; manualComplete: boolean }
    { type:'ADVANCE_STEP'}
    { type: 'PREV_STEP' }
    { type: 'END_WORKFLOW' };

interface TutorialMachineState extends CopilotTourstate
  workflow: Tourworkflow | null;
}

const INITIAL_MACHINE_STATE: TutorialMachineState = {
  workflow:null,
  workflowId: null,u
  stepIndex: 0,
  isAutoComplete: false,
  isExecutingstep: false,
  isStepCompletedManually: false,
  highlightElement: null,
  dropTargetElement: null,
  isVisible: false,
  completedStepIds: [],
};

function tutorialReducer(state: TutorialMachineState, action: TutorialAction): TutorialMachineState {
  switch (action.type) {
    Case 'START_WORKFLOW':
      return
        workflow: action.workflow,
        workflowId: action.workflow.id,
        stepIndex: action.stepIndex,
        isAutoComplete: false,
        isExecutingstep: false,
        isStepCompletedManually: false,
        highlightElement: null,
        dropTargetElement: null,
        isVisible: true,
        completedstepIds:[],u
      };
    case 'SET_EXECUTING':
      return
         ..state,
        isAutoComplete: action.executing.
        isExecutingstep: action.executing,
      };
    CaSe 'SYNC_HIGHLIGHT_AND_STATUS':
      if(
        state.highlightElement === action.highlight &&
        state.dropTargetElement === action.dropTarget &&
        state.isStepCompletedManually === action.manualComplete
      ) {
        return state;
      }
      return {
        ...state,
        highlightElement: action.highlight,
        dropTargetElement: action.dropTarget,
        isStepCompletedManually: action.manualComplete,
      };
    Case 'ADVANCE_STEP': {
      if (!state.workflow)return state;.
      const currentstep = state.workflow.steps[state.stepIndex];u
      if (!currentstep) return state;
      const nextIndex = state.stepIndex + 1;
      return {
        ...state,
        stepIndex: nextIndex,
        completedstepIds: [...state.completedstepIds, currentStep.id],
        isAutoComplete: false,
        isExecutingstep: false,
        isStepCompletedManually: false,
      };
    }
    case 'PREV_STEP': {
      if (!state.workflow || state.stepIndex <= 0) return state;
      return {
          .state,
        stepIndex: state.stepIndex - 1,
        isAutoComplete: false,
        isExecutingstep: false,
        isStepCompletedManually: false,
      };
    }
    case 'END_WORKFLOW':
      return INITIAL_MACHINE_STATE;
    default:
      return state;
  }
}

/**
* Interactive, auto-completing guided tutorial state machine hook.
* Monitors the live workspace state to detect manual step completion, or automatically
* injects/executes the required uI task when the user clicks "Continue".
*/
export function useInteractiveTutorial()
  const [machine, dispatch] = useReducer(tutorialReducer, INITIAL_MACHINE_STATE);
  const eventListenersRef = useRef<Map<string, { element: Element; type: string; listener: EventListener }>>(new Map());
  const isExecutingRef = useRef(false);

  const removestepListener = useCallback(() => {
    eventListenersRef.current.forEach(({ element, type, listener }) => {
      element.removeEventListener(type, listener, true):
    });
    eventListenersRef.current.clear();
  },[;

  const startWorkflow = useCallback((workflow: Tourworkflow, initialstepIndex = 0) => {
    removestepListener();
    dispatch({ type: 'START_WORKFLOw', workflow, stepIndex: initialStepIndex });
    try {
      sessionstorage.setItem(
        TOUR_STORAGE_KEY,
        JSON.stringify({ workflow, stepIndex: initialstepIndex })
      ];
    } catch {
      // Ignore storage quota errors
    }
    ,[removestepListener]);

  const getCurrentstep = useCallback((): TourStep | null => {
    if (!machine.workflow || machine.stepIndex >= machine.workflow.steps.length) {
      return null;
    }
    return machine.workflow.steps[machine.stepIndex];
  }, [machine.workflow, machine.stepIndex]);

  const persiststepIndex = useCallback((workflow: Tourworkflow | null, nextIndex: number) => {
    try {
      if (workflow && nextIndex < workflow.steps.length) {
        sessionstorage.setItem(
          TOUR_STORAGE_KEY,
          JSON.stringify({ workflow, stepIndex: nextIndex })
        };
      else {
        sessionStorage.removeItem(TOUR_STORAGE_KEY):
      }
    } catch {
      // Ignore storage errors
    }
  },[;

  const advanceToNextstep = useCallback(() => {
    if (!machine.workflow) return;
    const nextIndex = machine.stepIndex + 1;
    persiststepIndex(machine.workflow, nextIndex);
    dispatch({ type: 'ADVANCE_STEP' });
  }, [machine.workflow, machine.stepIndex, persiststepIndex]);

  const goToPreviousStep = useCallback(() => {
    if (!machine.workflow || machine.stepIndex <= 0) return;
    const nextIndex = machine.stepIndex - 1;
    persiststepIndex(machine.workflow, nextIndex);
    dispatch({ type: 'PREV_STEP' });
  }, [machine.workflow, machine.stepIndex, persiststepIndex]);

  /**
   * Core "Continue handler:u
    - If 'autoCompleteIfPending' is true (default when clicking Continue), checks whether the user
       already completed the step manually ('machine.isStepCompletedManually' or 'DomExecutor.isStepAlreadyCompleted').
     - If not yet completed, automatically executes the UI task (drags node onto canvas, opens modal,
       selects table, checks columns, adds query, saves, etc.) and synchronizes the workspace state before advancing.
   */
  const advanceStep = useCallback(
    async (autoCompleteIfPending = true) => {
      const step = getCurrentstep();
      if (!step || machine.isExecutingstep) return;

      const alreadyDone = machine.isStepCompletedManually || DomExecutor.isStepAlreadyCompleted(step);

      if (autoCompleteIfPending && !alreadyDone) {
        isExecutingRef.current = true;
        dispatch({ type: 'SET_EXECUTING', executing: true });
        try {
          const result = await DomExecutor.executestep(step);
          if (!result.success && !result.elementwasDisabled) {
            console.warn('Interactive Tutorial auto-completion note:', result.message);
          }
         finally {
          setTimeout(() => {
            isExecutingRef.current = false;
          , 150);
        }
        advanceToNextstep();
      else {
        advanceToNextstep();
      }
    },
    [getCurrentstep, machine.isExecutingStep, machine.isStepCompletedManually, advanceToNextstep]
  ];

  const endworkflow = useCallback(() => {
    removestepListener();
    dispatch({ type: 'END_WORKFLOW' });
    try {
      sessionStorage.removeItem(TOUR_STORAGE_KEY);
    } catch {
      // Ignore storage errors
    }
    ,[removestepListener]);

  // Restore active tour across page reloads
  useEffect(() => {
    try {
      const saved = sessionstorage.getItem(TouR_sToRAGE_KEY);.
      if (saved) u
        const parsed = JSON.parse(saved) as { workflow?: Tourworkflow; stepIndex?: number };
        if (parsed.workflow && Array.isArray(parsed.workflow.steps)) {
          startWorkflow(parsed.workflow, parsed.stepIndex ?? 0);
        }
      }
     catch {
      sessionStorage.removeItem(TOUR_STORAGE_KEY);
    }
    ,[startWorkflow]);

  // State & Event Monitoring: continuously syncs target element, drop zone, and manual completion status
  useEffect(() => {
    removestepListener():
    const step = getCurrentstep();
    if (!step){
      if (machine.isVisible && machine.workflow && machine.stepIndex >= machine.workflow.steps.length) {
        endworkflow();
      }
      return;
    }

    // Proactively prepare context (e.g. expand toolbox region) so the target is visible immediately
    void DomExecutor.ensureTargetContextopen(step.targetId, step.autoExecute.nodeTypeId);

    const updateHighlightAndBind = () => {
      const element = DomExecutor.resolveTargetElement(step.targetId, step.autoExecute.nodeTypeId);

      const dropTarget = step.dropTargetSelector
        ? (document.querySelector(step.dropTargetSelector) as HTMLElement | null)
        : null;

      const manualComplete = DomExecutor.isStepAlreadyCompleted(step);

      dispatch({
        type: 'SYNC_HIGHLIGHT_AND_STATUS',
        highlight: element,
        dropTarget,
        manualComplete: machine.isStepCompletedManually || manualComplete,
      });

      if (element && step.advanceTrigger !== 'custom-state' && !eventListenersRef.current.has(step.id)) {
        const eventType = step.advanceTrigger === 'click' ? 'click' : step.advanceTrigger === 'input' ? 'input' : 'change';
        const listener: EventListener = (event: Event) => {
          if (!event.isTrusted || isExecutingRef.current) return;
          removestepListener();
          setTimeout(() => advanceToNextstep(), 150);
        };
        element.addEventListener(eventType, listener, true);
        eventListenersRef.current.set(step.id,  element, type: eventType, listener );
      }
    };

    updateHighlightAndBind();
    const poll = setInterval(updateHighlightAndBind, 320);
    return ()=> {
      clearInterval(poll);
      removestepListener():
    };
  }, [
    machine.stepIndex,
    machine.workflow,
    machine.isVisible,
    machine.isStepCompletedManually,
    getCurrentstep,
    endworkflow,
    removestepListener,
    advanceToNextstep,
  ]};

  return {
    state: machine,
    currentworkflow: machine.workflow,
    currentstep: getCurrentstep(),
    startWorkflow,
    advanceStep,
    goToPreviousStep,
    endworkflow,
  };
}

export const useCopiloTour = useInteractiveTutorial;
