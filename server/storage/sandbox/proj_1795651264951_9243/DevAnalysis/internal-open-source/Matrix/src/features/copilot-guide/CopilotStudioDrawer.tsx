import React, { useState, useCallback } from 'react';
import { TourWorkflow, TourStep, CopilotUIState } from './types';
import { TOUR_ELEMENT_MANIFEST, type TourElementId } from './generated/tourManifest';
import './CopilotStudioDrawer.css';

interface CopilotStudioDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  onSave: (workflow: TourWorkflow) => void;
}

export const CopilotStudioDrawer: React.FC<CopilotStudioDrawerProps> = ({
  isOpen,
  onClose,
  onSave,
}) => {
  const [workflow, setWorkflow] = useState<TourWorkflow>({
    id: `workflow-${Date.now()}`,
    name: 'New Workflow',
    description: '',
    steps: [],
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
    tags: [],
  });

  const [selectedStep, setSelectedStep] = useState<number | null>(null);
  const [isPickingElement, setIsPickingElement] = useState(false);

  const handleAddStep = useCallback(() => {
    const newStep: TourStep = {
      id: `step-${workflow.steps.length + 1}`,
      targetId: Object.keys(TOUR_ELEMENT_MANIFEST)[0] as TourElementId,
      title: 'New Step',
      helpMarkdown: '# Help Text\nAdd your help text here.',
      advanceTrigger: 'click',
      autoExecute: {
        strategy: 'dom-synthetic',
        payloadValue: '',
      },
    };

    setWorkflow((prev) => ({
      ...prev,
      steps: [...prev.steps, newStep],
      updatedAt: new Date().toISOString(),
    }));
    setSelectedStep(workflow.steps.length);
  }, [workflow.steps.length]);

  const handleRemoveStep = useCallback((index: number) => {
    setWorkflow((prev) => ({
      ...prev,
      steps: prev.steps.filter((_, i) => i !== index),
      updatedAt: new Date().toISOString(),
    }));
    setSelectedStep(null);
  }, []);

  const handleUpdateStep = useCallback(
    (index: number, updates: Partial<TourStep>) => {
      setWorkflow((prev) => ({
        ...prev,
        steps: prev.steps.map((step, i) =>
          i === index ? { ...step, ...updates } : step
        ),
        updatedAt: new Date().toISOString(),
      }));
    },
    []
  );

  const handleMoveStep = useCallback((from: number, to: number) => {
    if (to < 0 || to >= workflow.steps.length) return;

    setWorkflow((prev) => {
      const newSteps = [...prev.steps];
      const [removed] = newSteps.splice(from, 1);
      newSteps.splice(to, 0, removed);
      return {
        ...prev,
        steps: newSteps,
        updatedAt: new Date().toISOString(),
      };
    });
    setSelectedStep(to);
  }, [workflow.steps.length]);

  const handlePickElement = useCallback(() => {
    setIsPickingElement(true);

    const handleClick = (e: MouseEvent) => {
      e.preventDefault();
      e.stopPropagation();

      const element = e.target as HTMLElement;
      const tourId = element.getAttribute('data-tour-id');

      if (tourId && selectedStep !== null) {
        handleUpdateStep(selectedStep, { targetId: tourId as TourElementId });
      }

      document.removeEventListener('click', handleClick, true);
      setIsPickingElement(false);
    };

    document.addEventListener('click', handleClick, true);
  }, [selectedStep, handleUpdateStep]);

  const handleExportWorkflow = useCallback(() => {
    const json = JSON.stringify(workflow, null, 2);
    const blob = new Blob([json], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${workflow.id}.json`;
    link.click();
    URL.revokeObjectURL(url);
  }, [workflow]);

  const handleSaveWorkflow = useCallback(() => {
    onSave(workflow);
    onClose();
  }, [workflow, onSave, onClose]);

  if (!isOpen) return null;

  const currentStep = selectedStep !== null ? workflow.steps[selectedStep] : null;

  return (
    <div className={`copilot-studio-drawer ${isOpen ? 'open' : ''}`}>
      <div className="copilot-studio-header">
        <h2>Copilot Workflow Studio</h2>
        <button className="copilot-studio-close" onClick={onClose}>
          ✕
        </button>
      </div>

      <div className="copilot-studio-container">
        <div className="copilot-studio-panel copilot-studio-workflow-panel">
          <div className="copilot-studio-section">
            <h3>Workflow Info</h3>
            <input
              type="text"
              placeholder="Workflow Name"
              value={workflow.name}
              onChange={(e) =>
                setWorkflow((prev) => ({
                  ...prev,
                  name: e.target.value,
                }))
              }
              className="copilot-studio-input"
            />
            <textarea
              placeholder="Description"
              value={workflow.description}
              onChange={(e) =>
                setWorkflow((prev) => ({
                  ...prev,
                  description: e.target.value,
                }))
              }
              className="copilot-studio-textarea"
            />
          </div>

          <div className="copilot-studio-section">
            <h3>Steps ({workflow.steps.length})</h3>
            <button
              className="copilot-studio-button copilot-studio-button-primary"
              onClick={handleAddStep}
            >
              + Add Step
            </button>

            <div className="copilot-studio-steps-list">
              {workflow.steps.map((step, index) => (
                <div
                  key={step.id}
                  className={`copilot-studio-step-item ${
                    selectedStep === index ? 'active' : ''
                  }`}
                  onClick={() => setSelectedStep(index)}
                >
                  <div className="copilot-studio-step-number">{index + 1}</div>
                  <div className="copilot-studio-step-title">{step.title}</div>
                  <button
                    className="copilot-studio-step-delete"
                    onClick={(e) => {
                      e.stopPropagation();
                      handleRemoveStep(index);
                    }}
                  >
                    🗑️
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="copilot-studio-actions">
            <button
              className="copilot-studio-button copilot-studio-button-secondary"
              onClick={handleExportWorkflow}
            >
              Export JSON
            </button>
            <button
              className="copilot-studio-button copilot-studio-button-accent"
              onClick={handleSaveWorkflow}
            >
              Save & Close
            </button>
          </div>
        </div>

        {currentStep && (
          <div className="copilot-studio-panel copilot-studio-editor-panel">
            <div className="copilot-studio-section">
              <h3>Edit Step</h3>

              <label className="copilot-studio-label">
                Title
                <input
                  type="text"
                  value={currentStep.title}
                  onChange={(e) =>
                    handleUpdateStep(selectedStep!, {
                      title: e.target.value,
                    })
                  }
                  className="copilot-studio-input"
                />
              </label>

              <label className="copilot-studio-label">
                Target Element
                <div className="copilot-studio-element-picker">
                  <select
                    value={currentStep.targetId}
                    onChange={(e) =>
                      handleUpdateStep(selectedStep!, {
                        targetId: e.target.value as TourElementId,
                      })
                    }
                    className="copilot-studio-select"
                  >
                    {Object.entries(TOUR_ELEMENT_MANIFEST).map(([id, meta]) => (
                      <option key={id} value={id}>
                        {meta.label} ({meta.elementType})
                      </option>
                    ))}
                  </select>
                  <button
                    className={`copilot-studio-button copilot-studio-button-secondary ${
                      isPickingElement ? 'picking' : ''
                    }`}
                    onClick={handlePickElement}
                  >
                    {isPickingElement ? 'Click on element...' : 'Pick Element'}
                  </button>
                </div>
              </label>

              <label className="copilot-studio-label">
                Help Markdown
                <textarea
                  value={currentStep.helpMarkdown}
                  onChange={(e) =>
                    handleUpdateStep(selectedStep!, {
                      helpMarkdown: e.target.value,
                    })
                  }
                  className="copilot-studio-textarea"
                  rows={8}
                />
              </label>

              <label className="copilot-studio-label">
                Disabled Hint
                <input
                  type="text"
                  placeholder="Message shown if element is disabled"
                  value={currentStep.disabledHint || ''}
                  onChange={(e) =>
                    handleUpdateStep(selectedStep!, {
                      disabledHint: e.target.value,
                    })
                  }
                  className="copilot-studio-input"
                />
              </label>

              <label className="copilot-studio-label">
                Advance Trigger
                <select
                  value={currentStep.advanceTrigger}
                  onChange={(e) =>
                    handleUpdateStep(selectedStep!, {
                      advanceTrigger: e.target.value as any,
                    })
                  }
                  className="copilot-studio-select"
                >
                  <option value="click">Click</option>
                  <option value="input">Input</option>
                  <option value="change">Change</option>
                  <option value="custom-state">Custom State</option>
                </select>
              </label>

              <label className="copilot-studio-label">
                Auto-Execute Strategy
                <select
                  value={currentStep.autoExecute.strategy}
                  onChange={(e) =>
                    handleUpdateStep(selectedStep!, {
                      autoExecute: {
                        ...currentStep.autoExecute,
                        strategy: e.target.value as any,
                      },
                    })
                  }
                  className="copilot-studio-select"
                >
                  <option value="dom-synthetic">DOM Synthetic</option>
                  <option value="registered-hook">Registered Hook</option>
                </select>
              </label>

              <label className="copilot-studio-label">
                Payload Value
                <input
                  type="text"
                  placeholder="Value to input/select"
                  value={currentStep.autoExecute.payloadValue || ''}
                  onChange={(e) =>
                    handleUpdateStep(selectedStep!, {
                      autoExecute: {
                        ...currentStep.autoExecute,
                        payloadValue: e.target.value,
                      },
                    })
                  }
                  className="copilot-studio-input"
                />
              </label>

              {selectedStep !== null && selectedStep > 0 && (
                <button
                  className="copilot-studio-button copilot-studio-button-secondary"
                  onClick={() => handleMoveStep(selectedStep, selectedStep - 1)}
                >
                  ↑ Move Up
                </button>
              )}
              {selectedStep !== null && selectedStep < workflow.steps.length - 1 && (
                <button
                  className="copilot-studio-button copilot-studio-button-secondary"
                  onClick={() => handleMoveStep(selectedStep, selectedStep + 1)}
                >
                  ↓ Move Down
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
