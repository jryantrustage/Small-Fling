import type { TourElementId as GeneratedTourElementId } from './generated/tourManifest.js';

export type TourElementId = GeneratedTourElementId | (string & {});

export interface DisabledCondition {
  expression: string;
  reason: string;
  dependsOn: string[];
}

export interface ElementMetadata {
  id: TourElementId;
  selector: string;
  sourcePath: string;
  componentName: string;
  elementType: 'button' | 'input' | 'select' | 'textarea' | 'a' | 'custom';
  label: string;
  interactionType: 'click' | 'input' | 'select' | 'check' | 'submit';
  disabledCondition?: DisabledCondition;
  ariaLabel?: string;
  testId?: string;
}

export interface TourStep<T extends TourElementId = TourElementId> {
  id: string;
  targetId: T;
  /** Optional destination element for drag-and-drop steps (e.g., dragging a toolbox node onto .dag-canvas) */
  dropTargetSelector?: string;
  title: string;
  helpMarkdown: string;
  disabledHint?: string;
  advanceTrigger: 'click' | 'input' | 'change' | 'custom-state';
  /** Optional predicate selector or check name that detects if the user already completed this step manually */
  completionCheck?: {
    type: 'element-exists' | 'element-not-exists' | 'input-has-value' | 'node-on-canvas' | 'modal-open' | 'nodes-connected';
    selector?: string;
    expectedValue?: string;
  };
  autoExecute: {
    strategy: 'dom-synthetic' | 'registered-hook' | 'drag-and-drop' | 'api-state-inject' | 'connect-nodes';
    payloadValue?: string;
    hookKey?: string;
    /** Optional node type id when strategy is drag-and-drop, api-state-inject, or connect-nodes (target node) */
    nodeTypeId?: string;
    /** Optional source node label/type when strategy is connect-nodes */
    sourceNodeTypeId?: string;
  };
}

export interface TourWorkflow<T extends TourElementId = TourElementId> {
  id: string;
  name: string;
  title?: string;
  description: string;
  duration?: string;
  difficulty?: 'beginner' | 'intermediate' | 'advanced';
  steps: TourStep<T>[];
  createdAt: string;
  updatedAt: string;
  tags: string[];
}

export interface CopilotTourState {
  workflowId: string | null;
  stepIndex: number;
  isAutoComplete: boolean;
  isExecutingStep: boolean;
  isStepCompletedManually: boolean;
  highlightElement: HTMLElement | null;
  dropTargetElement: HTMLElement | null;
  isVisible: boolean;
  completedStepIds: string[];
}

export interface CopilotUIState {
  studioDrawerOpen: boolean;
  devModeEnabled: boolean;
  selectedElement: HTMLElement | null;
  elementPickingMode: boolean;
}
