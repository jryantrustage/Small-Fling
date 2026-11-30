import { TourStep } from './types.js';
import { TOUR_ELEMENT_MANIFEST } from './generated/tourManifest.js';

export interface ExecutionResult {
  success: boolean;
  message: string;
  elementWasDisabled?: boolean;
}

export interface VirtualCursorState {
  visible: boolean;
  x: number;
  y: number;
  clicking: boolean;
  label?: string;
  dragGhostLabel?: string;
  dragStartX?: number;
  dragStartY?: number;
}

type CursorListener = (state: VirtualCursorState) => void;

export class DomExecutor {
  private static readonly ANIMATION_DURATION = 420;
  private static registeredHooks = new Map<string, () => Promise<boolean> | boolean>();
  private static cursorListeners = new Set<CursorListener>();
  private static cursorState: VirtualCursorState = {
    visible: false,
    x: 500,
    y: 400,
    clicking: false,
    label: '',
    dragGhostLabel: undefined,
  };

  static subscribeCursor(listener: CursorListener): () => void {
    this.cursorListeners.add(listener);
    listener(this.cursorState);
    return () => {
      this.cursorListeners.delete(listener);
    };
  }

  private static updateCursor(patch: Partial<VirtualCursorState>): void {
    this.cursorState = { ...this.cursorState, ...patch };
    for (const listener of this.cursorListeners) {
      listener(this.cursorState);
    }
  }

  static registerHook(key: string, fn: () => Promise<boolean> | boolean): void {
    this.registeredHooks.set(key, fn);
  }

  static isStepAlreadyCompleted(step: TourStep): boolean {
    const check = step.completionCheck;
    if (!check) return false;

    switch (check.type) {
      case 'element-exists':
        return Boolean(check.selector && document.querySelector(check.selector));
      case 'element-not-exists':
        return Boolean(check.selector && !document.querySelector(check.selector));
      case 'modal-open':
        return Boolean(document.querySelector(check.selector || '.modal-backdrop, .history-browser-overlay'));
      case 'node-on-canvas': {
        if (!check.expectedValue) return Boolean(document.querySelector('.dag-node'));
        const needle = check.expectedValue.toLowerCase();
        const cards = Array.from(document.querySelectorAll('.dag-node')) as HTMLElement[];
        return cards.some((card) => {
          const title = card.querySelector('.dag-node-title')?.textContent?.toLowerCase() ?? '';
          const origLabel = card.getAttribute('data-node-label')?.toLowerCase() ?? '';
          const nodeType = card.getAttribute('data-node-type')?.toLowerCase() ?? '';
          return title.includes(needle) || origLabel.includes(needle) || nodeType.includes(needle);
        });
      }
      case 'input-has-value': {
        const el = this.resolveTargetElement(step.targetId) as HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement | null;
        if (!el) return false;
        if (el instanceof HTMLInputElement && (el.type === 'checkbox' || el.type === 'radio')) {
          return el.checked === (check.expectedValue !== 'false');
        }
        return check.expectedValue !== undefined
          ? String(el.value).toLowerCase().includes(check.expectedValue.toLowerCase())
          : Boolean(String(el.value).trim());
      }
      default:
        return false;
    }
  }

  static resolveTargetElement(targetId: string, nodeTypeId?: string): HTMLElement | null {
    if (!targetId) return null;

    const escaped = targetId.replace(/"/g, '\\"');
    const selector =
      targetId.startsWith('[') || targetId.startsWith('.') || targetId.startsWith('#')
        ? targetId
        : (TOUR_ELEMENT_MANIFEST as Record<string, { selector: string }>)[targetId]?.selector ||
          `[data-tour-id="${escaped}"]`;

    try {
      const matches = Array.from(document.querySelectorAll(selector)) as HTMLElement[];
      if (matches.length === 0) return null;

      // If a specific nodeTypeId is given:
      if (nodeTypeId) {
        // 1. Check if matching a toolbox button for that nodeTypeId
        const toolboxMatch = matches.find(
          (el) =>
            el.getAttribute('aria-label')?.toLowerCase().includes(nodeTypeId.toLowerCase()) ||
            el.getAttribute('title')?.toLowerCase().includes(nodeTypeId.toLowerCase())
        );
        if (toolboxMatch) return toolboxMatch;

        // 2. Check if matching a control inside a .dag-node card whose .dag-node-title or data-node-label matches nodeTypeId
        const needle = nodeTypeId.toLowerCase();
        const cardMatch = matches.find((el) => {
          const card = el.closest('.dag-node') as HTMLElement | null;
          const title = card?.querySelector('.dag-node-title')?.textContent?.toLowerCase() ?? '';
          const origLabel = card?.getAttribute('data-node-label')?.toLowerCase() ?? '';
          const nodeType = card?.getAttribute('data-node-type')?.toLowerCase() ?? '';
          return title.includes(needle) || origLabel.includes(needle) || nodeType.includes(needle);
        });
        if (cardMatch) return cardMatch;
      }

      // If targeting a DagNode card control and multiple DagNodes exist on canvas, prefer the last (most recently added) card
      if (targetId.startsWith('DagNode:') && matches.length > 1) {
        return matches[matches.length - 1];
      }

      return matches[0];
    } catch {
      return null;
    }
  }

  private static isElementVisible(el: HTMLElement | null): boolean {
    if (!el || !document.body.contains(el)) return false;
    if (el.closest('[hidden]')) return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 || rect.height > 0;
  }

  /**
   * Automatically prepares parent containers (modals, sidebars, drawers, or adding a node if the canvas is empty)
   * if the target element is inside a closed modal or collapsed sidebar so "Continue" works seamlessly in context.
   */
  static async ensureTargetContextOpen(targetId: string, nodeTypeId?: string): Promise<void> {
    // Notify App & WorkflowToolbar to expand any minimized/closed sidebars, workflow cards, or right-sidebar sections needed for this step
    window.dispatchEvent(
      new CustomEvent('matrix:ensure-guide-layout', {
        detail: { targetId, nodeTypeId },
      })
    );

    // Also check DOM buttons directly in case a sidebar or section is currently minimized/closed
    let layoutChanged = false;
    if (
      targetId.startsWith('WorkflowToolbar:') ||
      targetId.startsWith('DagCanvas:DagCanvas:button:') ||
      targetId.startsWith('AdhocResultsTable:AdhocResultsTable:button:filter-chip') ||
      targetId.startsWith('AdhocResultsTable:AdhocResultsTable:select:')
    ) {
      const reopenLeft = document.querySelector('.region-reopen-left') as HTMLElement | null;
      if (reopenLeft) {
        reopenLeft.click();
        layoutChanged = true;
      }
      const expandLeft = document.querySelector('button[aria-label="Expand Workflows"]') as HTMLElement | null;
      if (expandLeft) {
        expandLeft.click();
        layoutChanged = true;
      }
      const minimizedActiveCard = document.querySelector('.workflow-card.is-active.workflow-card-minimized .workflow-list-item') as HTMLElement | null;
      if (minimizedActiveCard) {
        minimizedActiveCard.click();
        layoutChanged = true;
      }
    }

    if (nodeTypeId || targetId.startsWith('DagCanvas:NodeToolbox:')) {
      const reopenRight = document.querySelector('.region-reopen-right') as HTMLElement | null;
      if (reopenRight) {
        reopenRight.click();
        layoutChanged = true;
      }
      const expandRight = document.querySelector('button[aria-label="Expand Workflow Designer"]') as HTMLElement | null;
      if (expandRight) {
        expandRight.click();
        layoutChanged = true;
      }
      const toolboxSection = document.getElementById('right-section-toolbox');
      if (!toolboxSection) {
        const openToolboxBtn = document.querySelector('button[aria-controls="right-section-toolbox"]') as HTMLElement | null;
        if (openToolboxBtn) {
          openToolboxBtn.click();
          layoutChanged = true;
        }
      } else if (toolboxSection.classList.contains('is-minimized')) {
        const expandToolboxBtn = toolboxSection.querySelector('button[aria-label="Expand Node Toolbox"]') as HTMLElement | null;
        if (expandToolboxBtn) {
          expandToolboxBtn.click();
          layoutChanged = true;
        }
      }
    }

    if (nodeTypeId || targetId.startsWith('DagNode:') || targetId.startsWith('DagCanvas:')) {
      const reopenDag = document.querySelector('.region-reopen-dag') as HTMLElement | null;
      if (reopenDag) {
        reopenDag.click();
        layoutChanged = true;
      }
      const expandDag = document.querySelector('button[aria-label="Expand Workflow DAG"]') as HTMLElement | null;
      if (expandDag) {
        expandDag.click();
        layoutChanged = true;
      }
      const restoreResults = document.querySelector('button[aria-label="Restore Results"]') as HTMLElement | null;
      if (restoreResults) {
        restoreResults.click();
        layoutChanged = true;
      }
    }

    if (layoutChanged) {
      await this.delay(220);
    }

    // If a specific toolbox node is needed, ensure its region accordion is expanded and scrolled into view
    if (nodeTypeId) {
      let specificBtn = document.querySelector(`.toolbox-node[title*="${nodeTypeId}"], button[aria-label*="Add ${nodeTypeId}"]`) as HTMLElement | null;
      if (!specificBtn || !this.isElementVisible(specificBtn)) {
        const collapsedHeaders = Array.from(document.querySelectorAll('.toolbox-region-header[aria-expanded="false"]')) as HTMLElement[];
        for (const header of collapsedHeaders) {
          header.click();
        }
        await this.delay(180);
        specificBtn = document.querySelector(`.toolbox-node[title*="${nodeTypeId}"], button[aria-label*="Add ${nodeTypeId}"]`) as HTMLElement | null;
      }
      if (specificBtn && this.isElementVisible(specificBtn)) {
        specificBtn.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
    }

    const existing = this.resolveTargetElement(targetId, nodeTypeId);
    if (existing && this.isElementVisible(existing)) {
      const closedDetails = existing.closest('details:not([open])') as HTMLDetailsElement | null;
      if (closedDetails) {
        closedDetails.open = true;
        await this.delay(150);
      }
      return;
    }

    // If step targets a DagNode card or button and the current workflow has 0 nodes on the canvas, add a node from the toolbox first
    if (targetId.startsWith('DagNode:') && !this.resolveTargetElement(targetId)) {
      const addNodeBtn =
        (document.querySelector('button[aria-label="Add Adhoc Query View"]') as HTMLElement | null) ??
        (document.querySelector('.toolbox-node') as HTMLElement | null);
      if (addNodeBtn) {
        addNodeBtn.click();
        await this.delay(450);
      }
    }

    // If step targets a control inside NodeConfigModal or one of its inner panels, open a node's Configure modal first
    if (
      targetId.startsWith('NodeConfigModal:') ||
      targetId.startsWith('ConvertWorkbookPanel:') ||
      targetId.startsWith('CartesianExpansionPanel:') ||
      targetId.startsWith('DataNodePanels:') ||
      targetId.startsWith('PersistJsonPanel:') ||
      targetId.startsWith('MetadataPanels:MapDataSplitterPanel:') ||
      targetId.startsWith('MetadataPanels:ConvertFigmaToJsonPanel:') ||
      targetId.startsWith('SearchPhrasesPanel:') ||
      targetId.startsWith('SearchStoredWorkItemsPanel:') ||
      targetId.startsWith('WorkItemCachePanel:') ||
      targetId.startsWith('DatabaseObjectPicker:')
    ) {
      let configBtn =
        (nodeTypeId ? this.resolveTargetElement('DagNode:DagNode:button:configure-node', nodeTypeId) : null) ??
        (document.querySelector('.dag-node-configure-btn') as HTMLElement | null);
      if (!configBtn) {
        const addNodeBtn =
          (document.querySelector('button[aria-label="Add Adhoc Query View"]') as HTMLElement | null) ??
          (document.querySelector('.toolbox-node') as HTMLElement | null);
        if (addNodeBtn) {
          addNodeBtn.click();
          await this.delay(450);
          configBtn =
            (nodeTypeId ? this.resolveTargetElement('DagNode:DagNode:button:configure-node', nodeTypeId) : null) ??
            (document.querySelector('.dag-node-configure-btn') as HTMLElement | null);
        }
      }
      if (configBtn && !document.querySelector('.modal-backdrop')) {
        configBtn.click();
        await this.delay(400);
      }
      const afterModalOpen = this.resolveTargetElement(targetId);
      if (afterModalOpen) {
        const closedDetails = afterModalOpen.closest('details:not([open])') as HTMLDetailsElement | null;
        if (closedDetails) {
          closedDetails.open = true;
          await this.delay(150);
        }
      }
    }

    // If step targets NodeDatabaseInspector and it's not open, click a node's SQLite button
    if (targetId.startsWith('NodeDatabaseInspector:') && !this.resolveTargetElement(targetId)) {
      let dbBtn =
        (nodeTypeId ? this.resolveTargetElement('DagNode:DagNode:button:open-sqlite-source-for', nodeTypeId) : null) ??
        (document.querySelector('.dag-database-button') as HTMLElement | null);
      if (!dbBtn) {
        const addNodeBtn = document.querySelector('.toolbox-node') as HTMLElement | null;
        if (addNodeBtn) {
          addNodeBtn.click();
          await this.delay(450);
          dbBtn =
            (nodeTypeId ? this.resolveTargetElement('DagNode:DagNode:button:open-sqlite-source-for', nodeTypeId) : null) ??
            (document.querySelector('.dag-database-button') as HTMLElement | null);
        }
      }
      if (dbBtn) {
        dbBtn.click();
        await this.delay(400);
      }
    }

    // If step targets HistoryBrowser and it's not open, click the history button
    if (targetId.startsWith('HistoryBrowser:') && !this.resolveTargetElement(targetId)) {
      const histBtn = this.resolveTargetElement('DagCanvas:DagCanvas:button:view-edit-history');
      if (histBtn) {
        histBtn.click();
        await this.delay(350);
      }
    }

    // If step targets AdhocResultsTable and no Results tab is active, click the first Results tab
    if (targetId.startsWith('AdhocResultsTable:') && !this.isElementVisible(this.resolveTargetElement(targetId))) {
      const expandResults = document.querySelector('button[aria-label="Expand Results"]') as HTMLElement | null;
      if (expandResults) {
        expandResults.click();
        await this.delay(200);
      }
      const firstResultsTab = document.querySelector('.results-tabs button') as HTMLElement | null;
      if (firstResultsTab) {
        firstResultsTab.click();
        await this.delay(350);
      }
    }

    // If step targets WikiDesignerContent and the Wiki Designer section is closed or minimized, open/expand it
    if (targetId.startsWith('App:WikiDesigner') && !this.isElementVisible(this.resolveTargetElement(targetId))) {
      const reopenRight = document.querySelector('.region-reopen-right') as HTMLElement | null;
      if (reopenRight) {
        reopenRight.click();
        await this.delay(200);
      }
      const expandRight = document.querySelector('button[aria-label="Expand Workflow Designer"]') as HTMLElement | null;
      if (expandRight) {
        expandRight.click();
        await this.delay(200);
      }
      const wikiSection = document.getElementById('right-section-wiki');
      if (!wikiSection) {
        const wikiToggleBtn = document.querySelector('button[aria-controls="right-section-wiki"]') as HTMLElement | null;
        if (wikiToggleBtn) {
          wikiToggleBtn.click();
          await this.delay(250);
        }
      } else if (wikiSection.classList.contains('is-minimized')) {
        const expandWikiBtn = wikiSection.querySelector('button[aria-label^="Expand Wiki Designer"]') as HTMLElement | null;
        if (expandWikiBtn) {
          expandWikiBtn.click();
          await this.delay(250);
        }
      }
    }

    // If step targets EdgeDataViewer and it's not open, click the first edge inspect badge
    if (targetId.startsWith('MetadataPanels:EdgeDataViewer:') && !this.resolveTargetElement(targetId)) {
      const edgeBtn = document.querySelector('.dag-edge-inspect') as HTMLElement | null;
      if (edgeBtn) {
        edgeBtn.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
        await this.delay(350);
      }
    }
  }

  private static delay(ms: number): Promise<void> {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  static async executeStep(step: TourStep): Promise<ExecutionResult> {
    if (step.autoExecute.strategy === 'registered-hook') {
      return this.executeRegisteredHook(step);
    }

    await this.ensureTargetContextOpen(step.targetId, step.autoExecute.nodeTypeId);

    // Special handling for drag-and-drop from Toolbox onto Canvas
    if (step.autoExecute.strategy === 'drag-and-drop') {
      return this.executeDragAndDropToCanvas(step);
    }

    // Special handling for connecting two DAG nodes on the canvas (Output port -> Input port)
    if (step.autoExecute.strategy === 'connect-nodes') {
      return this.executeConnectNodes(step);
    }

    let element = this.resolveTargetElement(step.targetId, step.autoExecute.nodeTypeId);
    if (!element) {
      for (let attempt = 0; attempt < 15 && !element; attempt += 1) {
        await this.delay(150);
        element = this.resolveTargetElement(step.targetId, step.autoExecute.nodeTypeId);
      }
    }

    if (!element) {
      return {
        success: false,
        message: `Target element not found: ${step.targetId}`,
      };
    }

    await this.smoothScrollTo(element);
    await this.animateCursorToElement(element, step);

    if (element.hasAttribute('disabled') || element.getAttribute('aria-disabled') === 'true') {
      // If Save Configuration is disabled because config already matches defaults, click Close/Cancel so the modal closes cleanly
      if (step.targetId === 'NodeConfigModal:NodeConfigModal:button:save-configuration') {
        const closeBtn = this.resolveTargetElement('NodeConfigModal:NodeConfigModal:button:cancel');
        if (closeBtn) {
          this.pulseElement(closeBtn);
          closeBtn.click();
          await this.delay(300);
          this.updateCursor({ visible: false, clicking: false, dragGhostLabel: undefined });
          return {
            success: true,
            message: 'Configuration already up to date; closed modal',
          };
        }
      }
      this.pulseElement(element);
      await this.delay(300);
      this.updateCursor({ visible: false, clicking: false, dragGhostLabel: undefined });
      return {
        success: false,
        message: step.disabledHint || 'Element is currently disabled',
        elementWasDisabled: true,
      };
    }

    this.pulseElement(element);

    const result = this.executeDomSynthetic(element, step);

    // If this step saved a NodeConfigModal, wait for the modal confirmation delay to finish closing before the next step starts
    if (step.targetId === 'NodeConfigModal:NodeConfigModal:button:save-configuration') {
      for (let i = 0; i < 25; i += 1) {
        if (!document.querySelector('.modal-backdrop')) break;
        await this.delay(100);
      }
    }

    // If this step opened a Results sink tab, allow React a brief settle frame for the table toolbar
    if (step.targetId === 'DagCanvas:DagCanvas:button:open-results') {
      await this.delay(350);
    }

    // If this step triggered "Run Workflow", wait until the backend workflow run completes and refresh Results
    if (step.targetId === 'DagCanvas:DagCanvas:button:run-workflow') {
      this.updateCursor({
        visible: true,
        clicking: false,
        label: 'Running workflow & persisting tables...',
      });
      await this.delay(500);
      for (let i = 0; i < 45; i += 1) {
        try {
          const res = await fetch('/api/workflow/running');
          const body = (await res.json()) as { running?: boolean };
          if (!body.running) break;
        } catch {
          break;
        }
        await this.delay(400);
      }
      window.dispatchEvent(new CustomEvent('matrix:workflow-switched'));
      await this.delay(850);
    }

    await this.delay(260);
    this.updateCursor({ visible: false, clicking: false, dragGhostLabel: undefined });
    return result;
  }

  private static async waitForCanvasIdle(maxTicks = 25): Promise<void> {
    for (let i = 0; i < maxTicks; i += 1) {
      const busyBtn = document.querySelector('button.toolbox-node[disabled]');
      if (!busyBtn) return;
      await this.delay(100);
    }
  }

  private static async executeConnectNodes(step: TourStep): Promise<ExecutionResult> {
    const sourceLabel = step.autoExecute.sourceNodeTypeId || '';
    const targetLabel = step.autoExecute.nodeTypeId || '';

    await this.waitForCanvasIdle();

    const sourceOutBtn = this.resolveTargetElement('DagNode:DagNode:button:drag-to-an-input-or-clic', sourceLabel);
    const targetInBtn = this.resolveTargetElement('DagNode:DagNode:button:connect-input', targetLabel);

    if (sourceOutBtn && targetInBtn) {
      await this.smoothScrollTo(sourceOutBtn);
      const srcRect = sourceOutBtn.getBoundingClientRect();
      const dstRect = targetInBtn.getBoundingClientRect();

      const startX = srcRect.left + srcRect.width / 2;
      const startY = srcRect.top + srcRect.height / 2;
      const endX = dstRect.left + dstRect.width / 2;
      const endY = dstRect.top + dstRect.height / 2;

      this.updateCursor({
        visible: true,
        x: startX,
        y: startY,
        clicking: true,
        label: `Click Output on ${sourceLabel}`,
      });
      this.pulseElement(sourceOutBtn);
      sourceOutBtn.click();
      await this.delay(350);

      this.updateCursor({
        visible: true,
        x: endX,
        y: endY,
        clicking: true,
        label: `Connect to ${targetLabel}`,
        dragGhostLabel: `${sourceLabel} → ${targetLabel}`,
        dragStartX: startX,
        dragStartY: startY,
      });
      await this.delay(450);
      this.pulseElement(targetInBtn);
      targetInBtn.click();
      await this.delay(300);
      await this.waitForCanvasIdle();
      await this.delay(250);
    }

    // Verify in /api/workflow/graph that the edge exists; if not, persist it and notify the canvas
    try {
      const res = await fetch('/api/workflow/graph');
      if (res.ok) {
        const graph = (await res.json()) as {
          version: 1;
          nodes: Array<{ id: string; type: string; label: string }>;
          edges: Array<{ id: string; source: string; sourcePort: string; target: string; targetPort: string }>;
        };
        const sourceNode = graph.nodes.find((n) => n.label.toLowerCase().includes(sourceLabel.toLowerCase()));
        const targetNode = graph.nodes.find((n) => n.label.toLowerCase().includes(targetLabel.toLowerCase()));
        if (sourceNode && targetNode) {
          const alreadyConnected = graph.edges.some(
            (e) => e.source === sourceNode.id && e.target === targetNode.id
          );
          if (!alreadyConnected) {
            const nextGraph = {
              ...graph,
              edges: [
                ...graph.edges,
                {
                  id: `${sourceNode.id}--${targetNode.id}`,
                  source: sourceNode.id,
                  sourcePort: 'output',
                  target: targetNode.id,
                  targetPort: 'data',
                },
              ],
            };
            await fetch('/api/workflow/graph', {
              method: 'PUT',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify(nextGraph),
            });
            window.dispatchEvent(new CustomEvent('matrix:workflow-switched'));
            await this.delay(350);
            await this.waitForCanvasIdle();
            await this.delay(250);
          }
        }
      }
    } catch {
      // ignore fallback errors
    }

    this.updateCursor({
      visible: false,
      clicking: false,
      dragGhostLabel: undefined,
      dragStartX: undefined,
      dragStartY: undefined,
    });

    return {
      success: true,
      message: `Connected ${sourceLabel} → ${targetLabel}`,
    };
  }

  private static async executeDragAndDropToCanvas(step: TourStep): Promise<ExecutionResult> {
    await this.waitForCanvasIdle();

    const sourceEl =
      (step.autoExecute.nodeTypeId
        ? (document.querySelector(
            `button.toolbox-node[aria-label="Add ${step.autoExecute.nodeTypeId}"], button.toolbox-node[title="Add ${step.autoExecute.nodeTypeId}"]`
          ) as HTMLElement | null)
        : null) ?? this.resolveTargetElement(step.targetId);

    const canvasEl = document.querySelector(step.dropTargetSelector || '.dag-canvas') as HTMLElement | null;
    if (!sourceEl || !canvasEl) {
      return {
        success: false,
        message: 'Toolbox source or DAG canvas drop target not found',
      };
    }

    await this.smoothScrollTo(sourceEl);
    const srcRect = sourceEl.getBoundingClientRect();
    const dstRect = canvasEl.getBoundingClientRect();

    const startX = srcRect.left + srcRect.width / 2;
    const startY = srcRect.top + srcRect.height / 2;
    const dropX = dstRect.left + Math.min(340, dstRect.width * 0.42);
    const dropY = dstRect.top + Math.min(220, dstRect.height * 0.42);
    const nodeLabel = step.autoExecute.nodeTypeId || sourceEl.textContent?.trim() || 'DAG Node';

    // 1. Move cursor to toolbox item
    this.updateCursor({
      visible: true,
      x: startX,
      y: startY,
      clicking: false,
      label: `Grabbing ${nodeLabel}`,
      dragGhostLabel: undefined,
    });
    await this.delay(420);

    // 2. Press down & show floating ghost node card
    this.updateCursor({
      clicking: true,
      label: `Dragging ${nodeLabel} to Canvas`,
      dragGhostLabel: nodeLabel,
      dragStartX: startX,
      dragStartY: startY,
    });
    this.pulseElement(sourceEl);
    await this.delay(180);

    // 3. Glide across screen to the DAG Canvas drop zone
    this.updateCursor({
      x: dropX,
      y: dropY,
    });
    await this.delay(620);

    // 4. Trigger real node addition in the React state (clicking the toolbox button invokes onAdd(type.id) -> saveGraph)
    await this.waitForCanvasIdle();
    sourceEl.click();
    this.pulseElement(canvasEl);
    await this.delay(250);
    await this.waitForCanvasIdle();
    await this.delay(200);

    this.updateCursor({
      visible: false,
      clicking: false,
      dragGhostLabel: undefined,
      dragStartX: undefined,
      dragStartY: undefined,
    });

    return {
      success: true,
      message: `Dragged and added ${nodeLabel} to the DAG canvas`,
    };
  }

  private static async animateCursorToElement(element: HTMLElement, step: TourStep): Promise<void> {
    const rect = element.getBoundingClientRect();
    const targetX = Math.max(12, Math.min(window.innerWidth - 24, rect.left + rect.width / 2));
    const targetY = Math.max(12, Math.min(window.innerHeight - 24, rect.top + rect.height / 2));
    const actionLabel =
      step.autoExecute.payloadValue !== undefined && step.autoExecute.payloadValue !== ''
        ? `Typing "${step.autoExecute.payloadValue}"`
        : 'Clicking control';

    this.updateCursor({
      visible: true,
      clicking: false,
      label: actionLabel,
    });
    await this.delay(40);
    this.updateCursor({
      visible: true,
      x: targetX,
      y: targetY,
      clicking: false,
      label: actionLabel,
    });
    await this.delay(520);
    this.updateCursor({
      clicking: true,
    });
    await this.delay(140);
    this.updateCursor({
      clicking: false,
    });
  }

  private static async smoothScrollTo(element: HTMLElement): Promise<void> {
    return new Promise((resolve) => {
      element.scrollIntoView({ behavior: 'smooth', block: 'center' });
      setTimeout(resolve, 220);
    });
  }

  private static pulseElement(element: HTMLElement): void {
    const originalBox = element.style.boxShadow;
    const originalScale = element.style.transform;

    element.style.transition = `all ${this.ANIMATION_DURATION}ms cubic-bezier(0.4, 0, 0.6, 1)`;
    element.style.boxShadow = '0 0 18px rgba(34, 211, 238, 0.75), 0 0 6px rgba(59, 130, 246, 0.65)';
    element.style.transform = 'scale(1.02)';

    setTimeout(() => {
      element.style.boxShadow = originalBox;
      element.style.transform = originalScale;
    }, this.ANIMATION_DURATION);
  }

  private static executeDomSynthetic(
    element: HTMLElement,
    step: TourStep
  ): ExecutionResult {
    const tagName = element.tagName.toLowerCase();

    try {
      if (tagName === 'input') {
        const inputEl = element as HTMLInputElement;
        if (inputEl.type === 'checkbox' || inputEl.type === 'radio') {
          return this.executeClickElement(element, step);
        }
        return this.executeInputElement(element, step);
      } else if (tagName === 'select' || tagName === 'textarea') {
        return this.executeInputElement(element, step);
      } else {
        return this.executeClickElement(element, step);
      }
    } catch (error) {
      return {
        success: false,
        message: `Execution failed: ${error instanceof Error ? error.message : 'Unknown error'}`,
      };
    }
  }

  private static executeInputElement(
    element: HTMLElement,
    step: TourStep
  ): ExecutionResult {
    const input = element as HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;
    const value = step.autoExecute.payloadValue ?? '';

    input.focus();
    const descriptor = Object.getOwnPropertyDescriptor(
      Object.getPrototypeOf(input),
      'value'
    );

    if (descriptor?.set) {
      descriptor.set.call(input, value);
    } else {
      input.value = value;
    }

    const inputEvent = new Event('input', { bubbles: true });
    input.dispatchEvent(inputEvent);

    const changeEvent = new Event('change', { bubbles: true });
    input.dispatchEvent(changeEvent);

    return {
      success: true,
      message: `Set input value to: ${value}`,
    };
  }

  private static executeClickElement(
    element: HTMLElement,
    _step: TourStep
  ): ExecutionResult {
    // Use native .click() once so checkboxes/radios toggle exactly once and React synthetic events fire cleanly
    if (typeof element.click === 'function') {
      element.click();
    } else {
      const clickEvent = new MouseEvent('click', {
        bubbles: true,
        cancelable: true,
        view: window,
      });
      element.dispatchEvent(clickEvent);
    }

    return {
      success: true,
      message: 'Element clicked successfully',
    };
  }

  private static async executeRegisteredHook(step: TourStep): Promise<ExecutionResult> {
    const hookKey = step.autoExecute.hookKey;
    if (hookKey === 'cartesian:prepare-clean-workflow') {
      return this.executePrepareCleanCartesianWorkflow(step);
    }
    if (hookKey === 'cartesian:select-test-scenarios-sheet') {
      return this.executeSelectTestScenariosSheet(step);
    }
    if (hookKey && this.registeredHooks.has(hookKey)) {
      const fn = this.registeredHooks.get(hookKey)!;
      const ok = await fn();
      return {
        success: ok,
        message: ok ? `Executed registered hook: ${hookKey}` : `Hook returned false: ${hookKey}`,
      };
    }
    await this.ensureTargetContextOpen(step.targetId, step.autoExecute.nodeTypeId);
    const element = this.resolveTargetElement(step.targetId, step.autoExecute.nodeTypeId);
    if (element) {
      await this.animateCursorToElement(element, step);
      const res = this.executeClickElement(element, step);
      await this.delay(220);
      this.updateCursor({ visible: false, clicking: false });
      return res;
    }
    return {
      success: true,
      message: `Completed custom step: ${step.id}`,
    };
  }

  private static async executePrepareCleanCartesianWorkflow(step: TourStep): Promise<ExecutionResult> {
    await this.ensureTargetContextOpen(step.targetId);
    const newBtn = this.resolveTargetElement('WorkflowToolbar:WorkflowToolbar:button:new-workflow');
    if (newBtn) {
      await this.smoothScrollTo(newBtn);
      await this.animateCursorToElement(newBtn, step);
      this.pulseElement(newBtn);
    }

    const workflowName = step.autoExecute.payloadValue || 'Cartesian User Stories';
    try {
      const listRes = await fetch('/api/workflows');
      const catalog = listRes.ok
        ? ((await listRes.json()) as {
            activeId: string;
            workflows: Array<{ id: string; name: string }>;
          })
        : { activeId: '', workflows: [] };

      const existing = catalog.workflows.find(
        w => w.name.trim().toLowerCase() === workflowName.trim().toLowerCase()
      );
      if (existing) {
        if (catalog.activeId !== existing.id) {
          await fetch(`/api/workflows/${encodeURIComponent(existing.id)}/select`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: '{}',
          });
        }
        await fetch('/api/workflow/graph', {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ version: 1, nodes: [], edges: [] }),
        });
      } else {
        await fetch('/api/workflows', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: workflowName }),
        });
      }
      window.dispatchEvent(new CustomEvent('matrix:workflow-switched'));
      await this.delay(450);
      await this.waitForCanvasIdle();
    } catch (err) {
      this.updateCursor({ visible: false, clicking: false });
      return {
        success: false,
        message: `Failed preparing workflow: ${err instanceof Error ? err.message : String(err)}`,
      };
    }

    this.updateCursor({ visible: false, clicking: false });
    return {
      success: true,
      message: `Prepared clean "${workflowName}" workflow workspace`,
    };
  }

  private static async executeSelectTestScenariosSheet(step: TourStep): Promise<ExecutionResult> {
    await this.ensureTargetContextOpen(step.targetId, step.autoExecute.nodeTypeId ?? 'Convert Workbook to JSON');

    // 1. Open file picker if closed and select "State Requirements for Ficus eApp.xlsx" (or first available workbook)
    let fileOptions = Array.from(document.querySelectorAll('.database-object-option')) as HTMLElement[];
    if (fileOptions.length === 0) {
      const trigger = this.resolveTargetElement('ConvertWorkbookPanel:ConvertWorkbookPanel:select:select-a-file');
      if (trigger) {
        await this.animateCursorToElement(trigger, step);
        trigger.click();
        await this.delay(350);
      }
      for (let i = 0; i < 15; i += 1) {
        fileOptions = Array.from(document.querySelectorAll('.database-object-option')) as HTMLElement[];
        if (fileOptions.length > 0) break;
        await this.delay(150);
      }
    }

    if (fileOptions.length > 0) {
      const targetFileBtn =
        fileOptions.find(btn => btn.textContent?.toLowerCase().includes('state requirements')) ??
        fileOptions[0];
      await this.smoothScrollTo(targetFileBtn);
      await this.animateCursorToElement(targetFileBtn, step);
      this.pulseElement(targetFileBtn);
      targetFileBtn.click();
      await this.delay(300);
    }

    // 2. Wait for workbook outline sheet picker to render and click "Test Scenarios"
    let sheetButtons: HTMLElement[] = [];
    for (let i = 0; i < 30; i += 1) {
      sheetButtons = Array.from(
        document.querySelectorAll('.convert-sheet-picker button')
      ) as HTMLElement[];
      if (sheetButtons.length > 0) break;
      await this.delay(150);
    }

    if (sheetButtons.length > 0) {
      const testScenariosBtn =
        sheetButtons.find(btn => btn.textContent?.trim().toLowerCase() === 'test scenarios') ??
        sheetButtons.find(btn => btn.textContent?.toLowerCase().includes('scenario')) ??
        sheetButtons[0];
      await this.smoothScrollTo(testScenariosBtn);
      await this.animateCursorToElement(testScenariosBtn, step);
      this.pulseElement(testScenariosBtn);
      testScenariosBtn.click();
      await this.delay(220);

      const onlyActiveBtn = this.resolveTargetElement(
        'ConvertWorkbookPanel:ConvertWorkbookPanel:button:only-active-sheet'
      );
      if (onlyActiveBtn) {
        await this.animateCursorToElement(onlyActiveBtn, step);
        this.pulseElement(onlyActiveBtn);
        onlyActiveBtn.click();
        await this.delay(320);
      }
    }

    this.updateCursor({ visible: false, clicking: false });
    return {
      success: true,
      message: 'Selected workbook and isolated "Test Scenarios" worksheet',
    };
  }
}
