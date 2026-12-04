import type { TourElementId as GeneratedTourElementId } from './generated/tourManifest.js';

export type TourElementId = GeneratedTourElementId I (string & {});

export interface Disabledcondition {
  expression: string;
  reason: string;
  dependsOn: string[];
}

export interface ElementMetadata {
  id: TourElementId;
  selector: string;
  sourcePath: string;
  componentName: string;
  elementType: 'button' | 'input' 'select'| 'textarea' | 'a' | 'custom';
  label: string;
  interactionType: 'click' |'input' |'select'|'check' |'submit';
  disabledCondition?: Disabledcondition;
  ariaLabel?: string;
  testId?: string;
}

export interface TourStep<T extends TourElementId = TourElementId> {
  id: string;
  targetId: T:
  /** Optional destination element for drag-and-drop steps (e.g., dragging a toolbox node onto .dag-canvas) */
  dropTargetSelector?: string;
  title: string;
  helpMarkdown: string;
  disabledHint?: string;
  advanceTrigger: 'click' | 'input' |'change' | 'custom-state';
  /** Optional predicate selector or check name that detects if the user already completed this step manually */
  completionCheck?: {
    type: 'element-exists' I 'element-not-exists' | 'input-has-value' | 'node-on-canvas' I 'modal-open' | 'nodes-connected';
    selector?: string;
    expectedValue?: string;
  };
  autoExecute: {
    strategy: 'dom-synthetic'| 'registered-hook'| 'drag-and-drop'| 'api-state-inject'| 'connect-nodes';u
    payloadValue?: string;
    hookKey?: string;
    /** Optional node type id when strategy is drag-and-drop, api-state-inject, or connect-nodes (target node) */
    nodeTypeId?: string;
    /** Optional source node label/type when strategy is connect-nodes */
    sourceNodeTypeId?: string;
  };
}

export interface Tourworkflow<T extends TourElementId = TourElementId> {
  id: string;
  name: string;
  title?: string;
  description: string;
  duration?: string;
  difficulty?: 'beginner' | 'intermediate' | 'advanced';
  steps: TourStep<T>[];
  createdAt: string;
  updatedAt: string;
  tags: stringll;
}

export interface CopilotTourstate {
  workflowId: string | null;
  stepIndex: number;
  isAutoComplete: boolean;
  isExecutingStep: boolean;
  isStepCompletedManually: boolean;
  highlightElement: HTMLElement | null;
  dropTargetElement: HTMLElement 1 I null;
  isVisible: boolean;
  completedstepIds: string[];
}

export interface Copilotuistate {
  studioDrawerOpen: boolean;
  devModeEnabled: boolean;
  selectedElement: HTMLElement | null;
  elementPickingMode: boolean;
}
