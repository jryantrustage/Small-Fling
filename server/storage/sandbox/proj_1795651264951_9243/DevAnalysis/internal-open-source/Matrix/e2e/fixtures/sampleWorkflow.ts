import { TourWorkflow } from '../../src/features/copilot-guide/types';

export const SAMPLE_WORKFLOW: TourWorkflow = {
  id: 'sample-workflow',
  name: 'Getting Started: Matrix Workbench & DAG Tour',
  description:
    'This guide walks you through the core workbench controls, searching the 23 DAG nodes in the toolbox, and running your workflow.',
  steps: [
    {
      id: 'step-1',
      targetId: 'App:App:button:table-filters',
      title: '1. Toggle Table Filters & Options',
      helpMarkdown: `# Welcome to Matrix!

Let's get started by toggling the **Table Filters** control in the left Workflows header.

## What happens next?
- You'll inspect the left Workflows and Table Options stack
- You'll search the 23 DAG node types in the right Node Toolbox
- You'll switch result tabs in the lower Results panel`,
      advanceTrigger: 'click',
      autoExecute: {
        strategy: 'dom-synthetic',
      },
    },
    {
      id: 'step-2',
      targetId: 'DagCanvas:NodeToolbox:input:search-nodes',
      title: '2. Search the 23 DAG Node Types',
      helpMarkdown: `# Understanding Your Node Toolbox

The Node Toolbox contains all 23 DAG node types across Fetch, Search, Persist, Transform, and Display.

### Interactions:
- Type a node keyword to filter the toolbox
- Click or drag a node onto the DAG canvas`,
      advanceTrigger: 'input',
      autoExecute: {
        strategy: 'dom-synthetic',
        payloadValue: 'Query',
      },
    },
    {
      id: 'step-3',
      targetId: 'App:App:button:work-item-matches',
      title: '3. Inspect the Work Item Matches Tab',
      helpMarkdown: `# Viewing Workflow Results

Click the **"Work Item Matches"** tab in the Results panel to inspect matched Azure DevOps work items and generate wiki specifications.`,
      advanceTrigger: 'click',
      autoExecute: {
        strategy: 'dom-synthetic',
      },
    },
  ],
  createdAt: new Date().toISOString(),
  updatedAt: new Date().toISOString(),
  tags: ['onboarding', 'getting-started', 'beginner'],
};
