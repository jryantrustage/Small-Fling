import { useReducer, useCallback, useEffect, useRef } from 'react';
import { TourWorkflow, TourStep, CopilotTourState } from './types.js';
import { DomExecutor } from './domExecutor.js';

const TOUR_STORAGE_KEY = 'matrix-interactive-guide-state';

type TutorialAction =
  | { type: 'START_WORKFLOW'; workflow: TourWorkflow; stepIndex: number }
  | { type: 'SET_EXECUTING'; executing: boolean }
  | { type: 'SYNC_HIGHLIGHT_AND_STATUS'; highlight: HTMLElement | null; dropTarget: HTMLElement | null; manualComplete: boolean }
  | { type: 'ADVANCE_STEP' }
  | { type: 'PREV_STEP' }
  | { type: 'END_WORKFLOW' };

interface TutorialMachineState extends CopilotTourState {
  workflow: TourWorkflow | null;
}

const INITIAL_MACHINE_STATE: TutorialMachineState = {
  workflow: null,
  workflowId: null,
  stepIndex: 0,
  isAutoComplete: false,
  isExecutingStep: false,
  isStepCompletedManually: false,
  highlightElement: null,
  dropTargetElement: null,
  isVisible: false,
  completedStepIds: [],
};

function tutorialReducer(state: TutorialMachineState, action: TutorialAction): TutorialMachineState {
  switch (action.type) {
    case 'START_WORKFLOW':
      return {
        workflow: action.workflow,
        workflowId: action.workflow.id,
        stepIndex: action.stepIndex,
        isAutoComplete: false,
        isExecutingStep: false,
        isStepCompletedManually: false,
        highlightElement: null,
        dropTargetElement: null,
        isVisible: true,
        completedStepIds: [],
      };
    case 'SET_EXECUTING':
      return {
        ...state,
        isAutoComplete: action.executing,
        isExecutingStep: action.executing,
      };
    case 'SYNC_HIGHLIGHT_AND_STATUS':
      if (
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
    case 'ADVANCE_STEP': {
      if (!state.workflow) return state;
      const currentStep = state.workflow.steps[state.stepIndex];
      if (!currentStep) return state;
      const nextIndex = state.stepIndex + 1;
      return {
        ...state,
        stepIndex: nextIndex,
        completedStepIds: [...state.completedStepIds, currentStep.id],
        isAutoComplete: false,
        isExecutingStep: false,
        isStepCompletedManually: false,
      };
    }
    case 'PREV_STEP': {
      if (!state.workflow || state.stepIndex <= 0) return state;
      return {
        ...state,
        stepIndex: state.stepIndex - 1,
        isAutoComplete: false,
        isExecutingStep: false,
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
 * injects/executes the required UI task when the user clicks "Continue".
 */
export function useInteractiveTutorial() {
  const [machine, dispatch] = useReducer(tutorialReducer, INITIAL_MACHINE_STATE);
  const eventListenersRef = useRef<Map<string, { element: Element; type: string; listener: EventListener }>>(new Map());
  const isExecutingRef = useRef(false);

  const removeStepListener = useCallback(() => {
    eventListenersRef.current.forEach(({ element, type, listener }) => {
      element.removeEventListener(type, listener, true);
    });
    eventListenersRef.current.clear();
  }, []);

  const startWorkflow = useCallback((workflow: TourWorkflow, initialStepIndex = 0) => {
    removeStepListener();
    dispatch({ type: 'START_WORKFLOW', workflow, stepIndex: initialStepIndex });
    try {
      sessionStorage.setItem(
        TOUR_STORAGE_KEY,
        JSON.stringify({ workflow, stepIndex: initialStepIndex })
      );
    } catch {
      // Ignore storage quota errors
    }
  }, [removeStepListener]);

  const getCurrentStep = useCallback((): TourStep | null => {
    if (!machine.workflow || machine.stepIndex >= machine.workflow.steps.length) {
      return null;
    }
    return machine.workflow.steps[machine.stepIndex];
  }, [machine.workflow, machine.stepIndex]);

  const persistStepIndex = useCallback((workflow: TourWorkflow | null, nextIndex: number) => {
    try {
      if (workflow && nextIndex < workflow.steps.length) {
        sessionStorage.setItem(
          TOUR_STORAGE_KEY,
          JSON.stringify({ workflow, stepIndex: nextIndex })
        );
      } else {
        sessionStorage.removeItem(TOUR_STORAGE_KEY);
      }
    } catch {
      // Ignore storage errors
    }
  }, []);

  const advanceToNextStep = useCallback(() => {
    if (!machine.workflow) return;
    const nextIndex = machine.stepIndex + 1;
    persistStepIndex(machine.workflow, nextIndex);
    dispatch({ type: 'ADVANCE_STEP' });
  }, [machine.workflow, machine.stepIndex, persistStepIndex]);

  const goToPreviousStep = useCallback(() => {
    if (!machine.workflow || machine.stepIndex <= 0) return;
    const nextIndex = machine.stepIndex - 1;
    persistStepIndex(machine.workflow, nextIndex);
    dispatch({ type: 'PREV_STEP' });
  }, [machine.workflow, machine.stepIndex, persistStepIndex]);

  /**
   * Core "Continue" handler:
   * - If `autoCompleteIfPending` is true (default when clicking Continue), checks whether the user
   *   already completed the step manually (`machine.isStepCompletedManually` or `DomExecutor.isStepAlreadyCompleted`).
   * - If not yet completed, automatically executes the UI task (drags node onto canvas, opens modal,
   *   selects table, checks columns, adds query, saves, etc.) and synchronizes the workspace state before advancing.
   */
  const advanceStep = useCallback(
    async (autoCompleteIfPending = true) => {
      const step = getCurrentStep();
      if (!step || machine.isExecutingStep) return;

      const alreadyDone = machine.isStepCompletedManually || DomExecutor.isStepAlreadyCompleted(step);

      if (autoCompleteIfPending && !alreadyDone) {
        isExecutingRef.current = true;
        dispatch({ type: 'SET_EXECUTING', executing: true });
        try {
          const result = await DomExecutor.executeStep(step);
          if (!result.success && !result.elementWasDisabled) {
            console.warn('Interactive Tutorial auto-completion note:', result.message);
          }
        } finally {
          setTimeout(() => {
            isExecutingRef.current = false;
          }, 150);
        }
        advanceToNextStep();
      } else {
        advanceToNextStep();
      }
    },
    [getCurrentStep, machine.isExecutingStep, machine.isStepCompletedManually, advanceToNextStep]
  );

  const endWorkflow = useCallback(() => {
    removeStepListener();
    dispatch({ type: 'END_WORKFLOW' });
    try {
      sessionStorage.removeItem(TOUR_STORAGE_KEY);
    } catch {
      // Ignore storage errors
    }
  }, [removeStepListener]);

  // Restore active tour across page reloads
  useEffect(() => {
    try {
      const saved = sessionStorage.getItem(TOUR_STORAGE_KEY);
      if (saved) {
        const parsed = JSON.parse(saved) as { workflow?: TourWorkflow; stepIndex?: number };
        if (parsed.workflow && Array.isArray(parsed.workflow.steps)) {
          startWorkflow(parsed.workflow, parsed.stepIndex ?? 0);
        }
      }
    } catch {
      sessionStorage.removeItem(TOUR_STORAGE_KEY);
    }
  }, [startWorkflow]);

  // State & Event Monitoring: continuously syncs target element, drop zone, and manual completion status
  useEffect(() => {
    removeStepListener();
    const step = getCurrentStep();
    if (!step) {
      if (machine.isVisible && machine.workflow && machine.stepIndex >= machine.workflow.steps.length) {
        endWorkflow();
      }
      return;
    }

    // Proactively prepare context (e.g. expand toolbox region) so the target is visible immediately
    void DomExecutor.ensureTargetContextOpen(step.targetId, step.autoExecute.nodeTypeId);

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
          removeStepListener();
          setTimeout(() => advanceToNextStep(), 150);
        };
        element.addEventListener(eventType, listener, true);
        eventListenersRef.current.set(step.id, { element, type: eventType, listener });
      }
    };

    updateHighlightAndBind();
    const poll = setInterval(updateHighlightAndBind, 320);
    return () => {
      clearInterval(poll);
      removeStepListener();
    };
  }, [
    machine.stepIndex,
    machine.workflow,
    machine.isVisible,
    machine.isStepCompletedManually,
    getCurrentStep,
    endWorkflow,
    removeStepListener,
    advanceToNextStep,
  ]);

  return {
    state: machine,
    currentWorkflow: machine.workflow,
    currentStep: getCurrentStep(),
    startWorkflow,
    advanceStep,
    goToPreviousStep,
    endWorkflow,
  };
}

export const useCopiloTour = useInteractiveTutorial;
