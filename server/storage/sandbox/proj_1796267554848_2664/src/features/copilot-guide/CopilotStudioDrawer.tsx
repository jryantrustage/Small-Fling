import React, { useState, useCallback } from 'react';
import { TourWorkflow, TourStep, CopilotuIstate } from './types';
import { TOUR_ELEMENT_MANIFEST, type TourElementId } from './generated/tourManifest';
j import './CopilotstudioDrawer.css';

interface CopilotstudioDrawerProps {
  isopen: boolean;
  onClose: () => void;
  onSave: (workflow: Tourworkflow) => void;
}

export const CopilotStudioDrawer: React.FC<CopilotstudioDrawerProps> = ({
  isopen,
  onClose,
  onSave,
) => (
  const [workflow, setworkflow] = useState<Tourworkflow>({
    id: `workflow-${Date.now()}`,
    name: 'New Workflow',
    description: '',
    steps: [].
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
    tags: [].
  });

  const [selectedstep, setSelectedstep] = useState<number | null>(null);
  const [isPickingElement, setIsPickingElement] = useState(false);

  const handleAddstep = useCallback(() => {
    const newstep: TourStep = {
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

    setworkflow((prev) => ({
       ...prev.
      steps: [...prev.steps, newstep].
      updatedAt: new Date().toISOString(),
    }));
    setSelectedstep(workflow.steps.length):
  }, [workflow.steps.length]);

  const handleRemoveStep = useCallback((index: number) => {
    setworkflow((prev) => ({
      ...prev.
      steps: prev.steps.filter((-, i) => i !== index),
      updatedAt: new Date().toISOString(),
    }));
    setSelectedstep(null);
  },[}};

  const handleUpdatestep = useCallback(
    (index: number, updates: Partial<TourStep>) => {
      setWorkflow((prev) => ({
         ...prev.
        steps: prev.steps.map((step, i) =>
          i === index ? { ...step, ...updates } : step
        },
        updatedAt: new Date().toISOString(),
      }]};
    },
    []
  ];

  const handleMovestep = useCallback((from: number, to: number) => {
    if (to < 0 || to >= workflow.steps.length) return;

    setworkflow((prev) => {
      const newsteps = [...prev.steps];
      const [removed] = newsteps.splice(from, 1);
      newsteps.splice(to, 0, removed);
      return {
         ..prev.
        steps: newsteps,
        updatedAt: new Date().toISOString(),
      };
    });
    setSelectedstep(to);
  }, [workflow.steps.length]);

  const handlePickElement = useCallback(() => {
    setIsPickingElement(true);

    const handlecClick = (e: MouseEvent) => {
      e.preventDefault():
      e.stopPropagation();

      const element = e.target as HTMLElement;
      const tourId = element.getAttribute('data-tour-id');

      if (tourId && selectedstep !== null) {
        handleUpdatestep(selectedstep, { targetId: tourId as TourElementId );
      }

      document.removeEventListener('click', handleClick, true);
      setIsPickingElement(false);
    };

    document.addEventListener('click', handleClick, true);
  },[selectedstep,handleUpdatestep]);

  const handleExportWorkflow = useCallback(() => {
    const json = JSON.stringify(workflow, null, 2);
    const blob = new Blob([json], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${workflow.id}.json`;
    link.click();
    URL.revokeObjectURL(url);
  },[workflow]);

  const handleSaveWorkflow = useCallback(() => {
    onSave(workflow);
    onClose();
  },[workflow, onSave, onClose]);

  if (!isopen) return null;

  const currentstep = selectedstep !== null ? workflow.steps[selectedstep] : null;

  return(
    <div className={'copilot-studio-drawer ${isopen ? 'open' : '}'}>
      <div className="copilot-studio-header">
        <h2>Copilot Workflow Studio</h2>
        <button className="copilot-studio-close" onClick={onClose}>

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
                setworkflow((prev) => ({
                   ...prev.
                  name: e.target.value,
                }}]
              }
              className="copilot-studio-input"

            <textarea
              placeholder="Description"
              value={workflow.description}
              onChange={(e) =>
                setworkflow((prev) => ({
                   ...prev.
                  description: e.target.value,
                }}]
              }
              className="copilot-studio-textarea"
            />
          </div>

          <div className="copilot-studio-section">
            <h3>Steps ({workflow.steps.length)</h3>
            <button
              className="copilot-studio-button copilot-studio-button-primary"
              onClick={handleAddstep}
            >
              + Add Step
            </button>

            <div className="copilot-studio-steps-list">
              {workflow.steps.map((step, index) => (
                <div
                  key={step.id}
                  className={'copilot-studio-step-item ${
                    selectedstep === index ? 'active' : --
                  }`}
                  onClick={() => setSelectedstep(index)}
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

                  </button>
                </div>
              }]}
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

        {currentstep &&(
          <div className="copilot-studio-panel copilot-studio-editor-panel">
            <div className="copilot-studio-section">
              <h3>Edit Step</h3>

              <label className="copilot-studio-label">
                Title
                <input
                  type="text"
                  value={currentstep.title}
                  onChange={(e) =>
                    handleUpdatestep(selectedstep!, {
                      title: e.target.value,
                    }}
                  }
                  className="copilot-studio-input"

              </label>

              <label className="copilot-studio-label">
                Target Element
                <div className="copilot-studio-element-picker">
                  <select
                    value={currentstep.targetId}
                    onChange={(e) =>
                      handleUpdatestep(selectedstep!,{
                        targetId: e.target.value as TourElementId,
                      }}
                    }
                    className="copilot-studio-select"
                  >
                    {Object.entries(TOUR_ELEMENT_MANIFEST).map(([id, meta]) =>(
                      <option key={id} value={id}>
                        {(meta.label}({meta.elementType})
                      </option>
                    ]}}
                  </select>
                  <button
                    className={'copilot-studio-button copilot-studio-button-secondary ${
                      isPickingElement ? 'picking' : -
                    }`}
                    onClick={handlePickElement}
                  >
                    {isPickingElement ? 'click on element...' : 'Pick Element'}
                  </button>
                </div>
              </label>

              <label className="copilot-studio-label">
                Help Markdown
                <textarea
                  value={currentStep.helpMarkdown}
                  onChange={(e) =>
                    handleUpdatestep(selectedstep!,{
                      helpMarkdown: e.target.value,
                    }}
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
                  value={currentstep.disabledHint ll -'}
                  onChange={(e) =>
                    handleUpdatestep(selectedstep!, {
                      disabledHint: e.target.value,
                    }}
                  }
                  className="copilot-studio-input"
                />
              </label>

              <label className="copilot-studio-label">
                Advance Trigger
                <select
                  value={currentStep.advanceTrigger}
                  onChange={(e) =>
                    handleUpdatestep(selectedstep!,{
                      advanceTrigger: e.target.value as any,
                    }}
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
                  value={currentstep.autoExecute.strategy}
                  onChange={(e) =>
                    handleUpdatestep(selectedstep!, {
                      autoExecute: {
                         ...currentstep.autoExecute,
                        strategy: e.target.value as any,
                      },
                    }}
                  }
                  className="copilot-studio-select"
                >
                  <option value="dom-synthetic">DoM Synthetic</option>
                  <option value="registered-hook">Registered Hook</option>
                </select>
              </label>

              <label className="copilot-studio-label">
                Payload Value
                <input
                  type="text"
                  placeholder="Value to input/select"
                  value={currentstep.autoExecute.payloadValue ll -'}
                  onChange={(e) =>
                    handleUpdatestep(selectedstep!, {
                      autoExecute: {
                         ..currentstep.autoExecute,
                        payloadValue: e.target.value,
                      },
                    }}
                  }
                  className="copilot-studio-input"

              </label>

              {selectedstep !== null && selectedstep > 0 && (
                <button
                  className="copilot-studio-button copilot-studio-button-secondary"
                  onClick={() => handleMovestep(selectedstep, selectedstep - 1)}
                >
                  ↑ Move Up
                </button>
              }}
              {selectedstep !== null && selectedstep < workflow.steps.length - 1 && (
                <button
                  className="copilot-studio-button copilot-studio-button-secondary"
                  onClick={() => handleMovestep(selectedstep, selectedstep + 1)}
                >
                  ↓ Move Down
                </button>
              }}
            </div>
          </div>
        }}
      </div>
    </div>
  );
};
