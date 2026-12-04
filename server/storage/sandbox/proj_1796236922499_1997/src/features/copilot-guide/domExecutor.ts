import { Tourstep } from './types.js';
import { TOUR_ELEMENT_MANIFEST } from './generated/tourManifest.js';

export interface ExecutionResult {
  success: boolean;
  message: string;
  elementWasDisabled?: boolean;
}

export interface VirtualCursorstate
  visible: boolean;
  x: number;
  y: number;
  clicking: boolean;
  label?: string;
  dragGhostLabel?: string;
  dragstartx?: number;
  dragstartY?: number;
}

type CursorListener = (state: VirtualCursorstate) => void;

export class DomExecutor {
  private static readonly ANIMATION_DURATION = 420;
  private static registeredHooks = new Map<string, () => Promise<boolean> | boolean>();
  private static cursorListeners = new Set<CursorListener>();
  private static cursorstate: VirtualCursorstate = {
    visible: false,
    x: 500,
    y: 400,
    clicking: false,
    label: '',
    dragGhostLabel: undefined,
  };

  static subscribeCursor(listener: CursorListener): () => void {
    this.cursorListeners.add(listener);
    listener(this.cursorstate);
    return()=> {
      this.cursorListeners.delete(listener);
    };
  }

  private static updateCursor(patch: Partial<VirtualCursorstate>): void {
    this.cursorstate = { ...this.cursorstate, ...patch };
    for (const listener of this.cursorListeners) {
      listener(this.cursorstate);
    }
  }

  static registerHook(key: string, fn: () => Promise<boolean> I boolean): void {
    this.registeredHooks.set(key, fn);
  }

  static isStepAlreadyCompleted(step: TourStep): boolean {
    const check = step.completionCheck;
    if (!check) return false;

    switch (check.type){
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
          const origLabel = card.getAttribute('data-node-label')?.tolowerCase() ?? '';
          const nodeType = card.getAttribute('data-node-type')?.toLowerCase() ?? '';
          return title.includes(needle) || origLabel.includes(needle) || nodeType.includes(needle);
        });
      }
      case 'input-has-value': {
        const el = this.resolveTargetElement(step.targetId) as HTMLInputElement I I HTMLSelectElement | HTMLTextAreaElement I I null;
        if (!el) return false;
        if (el instanceof HTMLInputElement && (el.type === 'checkbox' || el.type === 'radio')) {
          return el.checked === (check.expectedValue !== 'false');
        }
        return check.expectedValue !== undefined
          ? String(el.value).toLowerCase().includes(check.expectedValue.toLowerCase())
          : Boolean(String(el.value).trim()):
      }
      default:
        return false;
    }
  }

  static resolveTargetElement(targetId: string, nodeTypeId?: string): HTMLElement | null {
    if ((!targetId) return null;

    const escaped = targetId.replace(/"/g, 'll"');
    const selector =
      targetId.startsWith('[') || targetId.startsWith('.') || targetId.startsWith('#')
        ? targetId
         : (TOUR_ELEMENT_MANIFEsT as Record<string, { selector: string }>)[targetId]?.selector Il
           `[data-tour-id="${escaped}"]`;

    try {
      const matches = Array.from(document.querySelectorAll(selector)) as HTMLElement[];
      if (matches.length === 0) return null;

      // If a specific nodeTypeId is given:
      if (nodeTypeId){
        // 1. Check if matching a toolbox button for that nodeTypeId
        const toolboxMatch = matches.find(
          (el)=>
            el.getAttribute('aria-label')?.toLowerCase().includes(nodeTypeId.toLowerCase()) ll
            el.getAttribute('title')?.toLowerCase().includes(nodeTypeId.toLowerCase())
        };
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
        if ((cardMatch) return cardMatch;
      }

      // If targeting a DagNode card control and multiple DagNodes exist on canvas, prefer the last (most recently added) card
      if (targetId.startsWith('DagNode:') && matches.length > 1) {
        return matches[matches.length - 1];
      }

      return matches[o];
      catch {
      return null;
    }
  }

  private static isElementVisible(el: HTMLElement | null): boolean {
    if (!el || !document.body.contains(el)) return false;
    if (el.closest('[hiddenj')) return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 || rect.height > 0;
  }

  private static isModalTarget(targetId: string): boolean {
    return(
      targetId.startsWith('NodeConfigModal:') Il
      targetId.startsWith('ConvertWorkbookPanel:') Il
      targetId.startsWith('CartesianExpansionPanel:') ll
      targetId.startsWith('DataNodePanels:') ll
      targetId.startsWith('PersistJsonPanel:') Il
      targetId.startsWith('MetadataPanels:') ll
      targetId.startsWith('SearchPhrasesPanel:') Il
      targetId.startsWith('SearchstoredworkItemsPanel:') Il
      targetId.startsWith('WorkItemCachePanel:') Il
      targetId.startsWith('DatabaseObjectPicker:') Il
      targetId.startsWith('HistoryBrowser:') Il
      targetId.startsWith('NodeDatabaseInspector:') Il
      targetId.startsWith('FigmaPanels:')
    ];
  }

  /**
   * Closes any blocking modal (NodeConfigModal, HistoryBrowser, etc.) so the DAG canvas,
   * toolbox, drop surfaces, and Results dock are never obscured during guided or auto-run steps.
   */
  private static async closeOpenModals(): Promise<void> {
    const hasOpenModal = () =>
      Boolean(document.querySelector('.modal-backdrop, .history-browser-overlay'));
    if (!hasOpenModal()) return;

    for (let attempt = 0; attempt < 3 && hasOpenModal(); attempt += 1) {
      const closeBtn =
        (document.querySelector('.modal-close-btn') as HTMLElement | null) ??
        (document.querySelector('button[data-tour-id="NodeConfigModal:NodeConfigModal:button:cancel"j') as HTMLElement | null) ??
        (document.querySelector('button[data-tour-id="NodeConfigModal:NodeConfigModal:button:control"j') as HTMLElement | null) ??
        (document.querySelector('.history-browser-close') as HTMLElement | null):
      if (closeBtn && !closeBtn.hasAttribute('disabled')) {
        closeBtn.click();
      felse{
        const backdrop = document.querySelector('.modal-backdrop, .history-browser-overlay') as HTMLElement | null;
        backdrop?.click();
      }
      window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
      for (let i = 0; i < 15 && hasOpenModal(); i += 1) {
        await this.delay(100);
      }
    }
  }

  /**
   * Automatically prepares parent containers (modals, sidebars, drawers, or adding a node if the canvas is empty)
   * if the target element is inside a closed modal or collapsed sidebar so "Continue" works seamlessly in context.
   */
  static async ensureTargetContextopen(targetId: string, nodeTypeId?: string): Promise<void> {
    // Never leave an open configuration/history modal covering the DAG canvas or Results when targeting non-modal controls
    if (!this.isModalTarget(targetId)){
      await this.closeOpenModals();
    }

    // Notify App & WorkflowToolbar to expand any minimized/closed sidebars, workflow cards, or right-sidebar sections needed for this step
    window.dispatchEvent(
      new CustomEvent('matrix:ensure-guide-layout', {
        detail: { targetId, nodeTypeId ,
      }]
    ];

    // Also check DoM buttons directly in case a sidebar or section is currently minimized/closed
    let layoutChanged = false;
    if(
      targetId.startsWith('WorkflowToolbar:') ll
      targetId.startsWith('DagCanvas:DagCanvas:button:') Il
      targetId.startsWith('AdhocResultsTable:AdhocResultsTable:button:filter-chip') ll
      targetId.startsWith('AdhocResultsTable:AdhocResultsTable:select:')
    ) {
      const reopenLeft = document.querySelector('.region-reopen-left') as HTMLElement I I null;
      if (reopenLeft){
        reopenLeft.click();
        layoutChanged = true;
      }
      const expandLeft = document.querySelector('button[aria-label="Expand Workflows"j') as HTMLElement | null;
      if (expandLeft){
        expandLeft.click();
        layoutChanged = true;
      }
      const minimizedActiveCard = document.querySelector('.workflow-card.is-active.workflow-card-minimized .workflow-list-item') as HTMLElement | null;
      if (minimizedActiveCard){
        minimizedActiveCard.click():
        layoutChanged = true;
      }
    }

    if (nodeTypeId || targetId.startsWith('DagCanvas:NodeToolbox:')) {
      const reopenRight = document.querySelector('.region-reopen-right') as HTMLElement | null;
      if (reopenRight){
        reopenRight.click();
        layoutChanged = true;
      }
      const expandRight = document.querySelector('button[aria-label="Expand Workflow Designer"j') as HTMLElement  null;
      if (expandRight){
        expandRight.click();
        layoutChanged = true;
      }
      const toolboxSection = document.getElementById('right-section-toolbox');
      if (!toolboxSection){
        const openToolboxBtn = document.querySelector('button[aria-controls="right-section-toolbox"j') as HTMLElement | null;
        if (openToolboxBtn){
          openToolboxBtn.click();
          layoutChanged = true;
        }
      } else if (toolboxSection.classList.contains('is-minimized')) {
        const expandToolboxBtn = toolboxSection.querySelector('button[aria-label="Expand Node Toolbox"j') as HTMLElement | null;
        if (expandToolboxBtn){
          expandToolboxBtn.click();
          layoutChanged = true;
        }
      }
    }

    if (nodeTypeId || targetId.startsWith('DagNode:') || targetId.startsWith('DagCanvas:')) {
      const reopenDag = document.querySelector('.region-reopen-dag') as HTMLElement | null;
      if (reopenDag){
        reopenDag.click();
        layoutChanged = true;
      }
      const expandDag = document.querySelector('button[aria-label="Expand Workflow DAG"j') as HTMLElement | null;
      if (expandDag){
        expandDag.click();
        layoutChanged = true;
      }
      const restoreResults = document.querySelector('button[aria-label="Restore Results"j') as HTMLElement | null;
      if (restoreResults){
        restoreResults.click();
        layoutChanged = true;
      }
    }

    if (layoutChanged){
      await this.delay(220);
    }

    // If a specific toolbox node is needed, ensure its region accordion is expanded and scrolled into view
    if(nodeTypeId){
      let specificBtn = document.querySelector(`.toolbox-node[title*="${nodeTypeId}"], button[aria-label*="Add ${nodeTypeId}"j`) as HTMLElement | null;
      if (!specificBtn || !this.isElementVisible(specificBtn)) {
        const collapsedHeaders = Array.from(document.querySelectorAll('.toolbox-region-header[aria-expanded="false"j')) as HTMLElement[];
        for (const header of collapsedHeaders) {
          header.click();
        }
        await this.delay(180);
        specificBtn = document.querySelector(`.toolbox-node[title*="${nodeTypeId}"], button[aria-label*="Add ${nodeTypeIdy"j`) as HTMLElement | null;
      }
      if (specificBtn && this.isElementVisible(specificBtn)) {
        specificBtn.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      }
    }

    const existing = this.resolveTargetElement(targetId, nodeTypeId);
    if (existing && this.isElementVisible(existing)) {
      const closedDetails = existing.closest('details:not([open])') as HTMLDetailsElement | null;
      if (closedDetails){
        closedDetails.open = true;
        await this.delay(150);
      }
      return;
    }

    // If step targets a DagNode card or button and the current workflow has o nodes on the canvas, add a node from the toolbox first
    if (targetId.startsWith('DagNode:') && !this.resolveTargetElement(targetId)) {
      const addNodeBtn =
        (document.querySelector('button[aria-label="Add Adhoc Query View"j') as HTMLElement I I null) ??
        (document.querySelector('.toolbox-node') as HTMLElement | null);
      if(addNodeBtn){
        addNodeBtn.click();
        await this.delay(450);
      }
    }

    /l If step targets a control inside NodeConfigModal or one of its inner panels, open a node's Configure modal first
    if(
      targetId.startsWith('NodeConfigModal:') Il
      targetId.startsWith('ConvertworkbookPanel:') Il
      targetId.startsWith('CartesianExpansionPanel:') Il
      targetId.startsWith('DataNodePanels:') ll
      targetId.startsWith('PersistJsonPanel:') ll
      targetId.startsWith('MetadataPanels:MapDataSplitterPanel:') Il
      targetId.startsWith('MetadataPanels:ConvertFigmaToJsonPanel:')Il
      targetId.startsWith('SearchPhrasesPanel:') ll
      targetId.startsWith('SearchstoredworkItemsPanel:') ll
      targetId.startsWith('WorkItemCachePanel:') Il
      targetId.startsWith('DatabaseObjectPicker:')
    ) {
      let configBtn =
        (nodeTypeId ? this.resolveTargetElement('DagNode:DagNode:button:configure-node', nodeTypeId) : null) ??
        (document.querySelector('.dag-node-configure-btn') as HTMLElement | null);
      if(!configBtn){
        const addNodeBtn =
          (document.querySelector('button[aria-label="Add Adhoc Query View"j') as HTMLElement | null) ??
          (document.querySelector('.toolbox-node') as HTMLElement | null);
        if (addNodeBtn){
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
      const afterModalopen = this.resolveTargetElement(targetId);
      if (afterModalopen){
        const closedDetails = afterModalopen.closest('details:not([open])') as HTMLDetailsElement I null;
        if(closedDetails){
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
      if(!dbBtn){
        const addNodeBtn = document.querySelector('.toolbox-node') as HTMLElement | null;
        if (addNodeBtn) {
          addNodeBtn.click();
          await this.delay(450);
          dbBtn =
            (nodeTypeId ? this.resolveTargetElement('DagNode:DagNode:button:open-sqlite-source-for', nodeTypeId) : null) ??
            (document.querySelector('.dag-database-button') as HTMLElement | null):
        }
      }
      if(dbBtn)
        dbBtn.click();
        await this.delay(400);
      }
    }

    // If step targets HistoryBrowser and it's not open, click the history button
    if (targetId.startsWith('HistoryBrowser:') && !this.resolveTargetElement(targetId)) {
      const histBtn = this.resolveTargetElement('DagCanvas:DagCanvas:button:view-edit-history');
      if(histBtn){
        histBtn.click();
        await this.delay(350);
      }
    }

    // If step targets AdhocResultsTable and no Results tab is active, click the first Results tab
    if (targetId.startsWith('AdhocResultsTable:') && !this.isElementVisible(this.resolveTargetElement(targetId))) {
      const expandResults = document.querySelector('button[aria-label="Expand Results"j') as HTMLElement | null;
      if (expandResults) {
        expandResults.click();
        await this.delay(200);
      }
      const firstResultsTab = document.querySelector('.results-tabs button') as HTMLElement | null;
      if (firstResultsTab){
        firstResultsTab.click();
        await this.delay(350);
      }
    }

    // If step targets WikiDesignerContent and the wiki Designer section is closed or minimized, open/expand it
    if (targetId.startsWith('App:WikiDesigner') && !this.isElementVisible(this.resolveTargetElement(targetId))) {
      const reopenRight = document.querySelector('.region-reopen-right') as HTMLElement | null;
      if (reopenRight){
        reopenRight.click();
        await this.delay(200);
      }
      const expandRight = document.querySelector('button[aria-label="Expand Workflow Designer"j') as HTMLElement | null;
      if (expandRight){
        expandRight.click();
        await this.delay(200);
      }
      const wikiSection = document.getElementById('right-section-wiki');
      if(!wikiSection){
        const wikiToggleBtn = document.querySelector('button[aria-controls="right-section-wiki"j') as HTMLElement | null;
        if (wikiToggleBtn){
          wikiToggleBtn.click():
          await this.delay(250);
        }
       } else if (wikisection.classList.contains('is-minimized')) {
        const expandwikiBtn = wikiSection.querySelector('button[aria-label^="Expand wiki Designer"j') as HTMLElement | null;
        if (expandwikiBtn) {
          expandwikiBtn.click():
          await this.delay(250);
        }
      }
    }

    // If step targets EdgeDataViewer and it's not open, click the first edge inspect badge
    if ((targetId.startsWith('MetadataPanels:EdgeDataViewer:') && !this.resolveTargetElement(targetId)) {
      const edgeBtn = document.querySelector('.dag-edge-inspect') as HTMLElement | null;
      if(edgeBtn){
        edgeBtn.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true )):
        await this.delay(350);
      }
    }
  }

  private static delay(ms: number): Promise<void> {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  static async executestep(step: TourStep): Promise<ExecutionResult> {
    if (step.autoExecute.strategy === 'registered-hook') {
      return this.executeRegisteredHook(step);
    }

    await this.ensureTargetContextopen(step.targetId, step.autoExecute.nodeTypeId);

    // Special handling for drag-and-drop from Toolbox onto Canvas
    if (step.autoExecute.strategy === 'drag-and-drop') {
      await this.closeOpenModals();
      return this.executeDragAndDropToCanvas(step);
    }

    // Special handling for connecting two DAG nodes on the canvas (Output port -> Input port)
    if (step.autoExecute.strategy === 'connect-nodes') {
      await this.closeOpenModals();
      return this.executeConnectNodes(step);
    }

    let element = this.resolveTargetElement(step.targetId, step.autoExecute.nodeTypeId);
    if (!element){
      for (let attempt = 0; attempt < 15 && !element; attempt += 1) {
        await this.delay(150);
        element = this.resolveTargetElement(step.targetId, step.autoExecute.nodeTypeId);
      }
    }

    if(!element){
      return {
        success: false,
        message: 'Target element not found: ${step.targetId',
      };
    }

    await this.smoothScrollTo(element);
    await this.animateCursorToElement(element, step);

    if (element.hasAttribute('disabled') || element.getAttribute('aria-disabled') === 'true') {
      // If Save Configuration is disabled because config already matches defaults, close the modal cleanly
      if (step.targetId === 'NodeConfigModal:NodeConfigModal:button:save-configuration') {
        await this.closeOpenModals();
        this.updateCursor({ visible: false, clicking: false, dragGhostLabel: undefined });
        return {
          success: true,
          message: 'Configuration already up to date; closed modal',
        };
      }
      this.pulseElement(element);
      await this.delay(300);
      this.updateCursor({ visible: false, clicking: false, dragGhostLabel: undefined });
      return {
        success: false,
        message: step.disabledHint || 'Element is currently disabled',
        elementwasDisabled: true,
      };
    }

    this.pulseElement(element);

    const result = this.executeDomSynthetic(element, step);

    // If this step saved a NodeConfigModal, wait for the modal confirmation delay to finish closing before the next step starts
    if (step.targetId === 'NodeConfigModal:NodeConfigModal:button:save-configuration') {
      for (let i = 0; i < 25; i += 1){
        if (!document.querySelector('.modal-backdrop')) break;
        await this.delay(100);
      }
      if (document.querySelector('.modal-backdrop') && !document.querySelector('.modal-backdrop [role="alert"j')) {
        await this.closeOpenModals();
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
      for (let i = 0; i < 120; i += 1){
        try {
          const res = await fetch('/api/workflow/running');
          const body = (await res.json()) as { running?: boolean };
          if (!body.running) break;
         catch {
          break;
        }
        await this.delay(500);
      }
      window.dispatchEvent(new CustomEvent('matrix:workflow-switched'));
      await this.delay(850);
    }

    await this.delay(260);
    this.updateCursor({ visible: false, clicking: false, dragGhostLabel: undefined );
    return result;
  }

  private static async waitForCanvasIdle(maxTicks = 25): Promise<void> {
    for (let i = 0; i < maxTicks; i += 1){
      const busyBtn = document.querySelector('button.toolbox-node[disabledj');
      if (!busyBtn) return;
      await this.delay(100);
    }
  }

  private static async executeConnectNodes(step: TourStep): Promise<ExecutionResult> {
    const sourceLabel = step.autoExecute.sourceNodeTypeId || ';
    const targetLabel = step.autoExecute.nodeTypeId ll -';

    await this.waitForCanvasIdle();

    const sourceoutBtn = this.resolveTargetElement('DagNode:DagNode:button:drag-to-an-input-or-clic', sourceLabel);
    const targetInBtn = this.resolveTargetElement('DagNode:DagNode:button:connect-input', targetLabel);

    if ((sourceoutBtn && targetInBtn) {
      await this.smoothScrollTo(sourceoutBtn);
      const srcRect = sourceoutBtn.getBoundingClientRect();
      const dstRect = targetInBtn.getBoundingClientRect();

      const startx = srcRect.left + srcRect.width / 2;
      const startY = srcRect.top + srcRect.height / 2;
      const endx = dstRect.left + dstRect.width / 2;
      const endY = dstRect.top + dstRect.height / 2;

      this.updateCursor({
        visible: true,
        x: startx,
        y: startY,
        clicking: true,
        label: `click Output on ${sourceLabel}`,
      });
      this.pulseElement(sourceoutBtn);
      sourceoutBtn.click();
      await this.delay(350);

      this.updateCursor({
        visible: true,
        X: endX,
        y: endY,
        clicking: true,
        label: `Connect to ${targetLabel}`,
        dragGhostLabel: `${sourceLabel} → ${targetLabel}`,
        dragstartx: startx,
        dragstartY: startY,
      });
      await this.delay(450);
      this.pulseElement(targetInBtn);
      targetInBtn.click();
      await this.delay(300);
      await this.waitForCanvasIdle();
      await this.delay(250);
    }

    // Verify in /api/workflow/graph that the edge exists; if not, Persist it and notify the canvas
    try {
      const res = await fetch('/api/workflow/graph');
      if (res.ok) {
        const graph = (await res.json()) as {
          version: 1;
          nodes: Array<{ id: string: type: string; label: string }>;
          edges: Array<{ id: string: source: string: sourcePort: string: target: string; targetPort: string }>;
        };
        const sourceNode = graph.nodes.find((n) => n.label.toLowerCase().includes(sourceLabel.toLowerCase()));
        const targetNode = graph.nodes.find((n) => n.label.toLowerCase().includes(targetLabel.toLowerCase()));
        if (sourceNode && targetNode) {
          const alreadyConnected = graph.edges.some(
            (e) => e.source === sourceNode.id && e.target === targetNode.id
          };
          if (!alreadyConnected){
            const nextGraph = {
              . . .graph,
              edges:[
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
    } catch
      // ignore fallback errors
    }

    this.updateCursor({
      visible: false,
      clicking: false,
      dragGhostLabel: undefined,
      dragstartX: undefined,
      dragstartY: undefined,
    });

    return
      success: true,
      message: `Connected ${sourceLabel} → ${targetLabel}`,
    };
  }

  private static async executeDragAndDropToCanvas(step: TourStep): Promise<ExecutionResult> {
    await this.waitForCanvasIdle();

    const sourceEl =
      (step.autoExecute.nodeTypeId
        ? (document.querySelector(
            'button.toolbox-node[aria-label="Add ${step.autoExecute.nodeTypeIdy"], button.toolbox-node[title="Add $step.autoExecute.nodeTypeIdy"j'
          ) as HTMLElement | null)
        : null) ?? this.resolveTargetElement(step.targetId);

    const canvasEl = document.querySelector(step.dropTargetSelector || '.dag-canvas') as HTMLElement | null;
    if (!sourceEl || !canvasEl){
      return {
        success: false,
        message: 'Toolbox source or DAG canvas drop target not found',
      };
    }

    await this.smoothScrollTo(sourceEl);
    const srcRect = sourceEl.getBoundingClientRect();
    const dstRect = canvasEl.getBoundingClientRect();

    const startx = srcRect.left + srcRect.width / 2;
    const startY = srcRect.top + srcRect.height / 2;
    const dropX = dstRect.left + Math.min(340, dstRect.width * 0.42);
    const dropY = dstRect.top + Math.min(220, dstRect.height * 0.42);
    const nodeLabel = step.autoExecute.nodeTypeId || sourceEl.textContent?.trim() || 'DAG Node';

    // 1. Move cursor to toolbox item
    this.updateCursor({
      visible: true,
      x: startx,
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
      dragstartx: startx,
      dragstartY: startY,
    });
    this.pulseElement(sourceEl):
    await this.delay(180);

    // 3. Glide across screen to the DAG Canvas drop zone
    this.updateCursor({
      x: dropX,
      y: dropY.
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
      dragstartX: undefined,
      dragstartY: undefined,
    });

    return {
      success: true,
      message: `Dragged and added ${nodeLabel} to the DAG canvas`,
    };
  }

  private static async animateCursorToElement(element: HTMLElement, step: TourStep): Promise<void>
    const rect = element.getBoundingClientRect();
    const targetx = Math.max(12, Math.min(window.innerWidth - 24, rect.left + rect.width / 2));
    const targetY = Math.max(12, Math.min(window.innerHeight - 24, rect.top + rect.height / 2));
    const actionLabel =
      step.autoExecute.payloadValue !== undefined && step.autoExecute.payloadValue !== --
        ? `Typing "${step.autoExecute.payloadValue}"`
        : 'clicking control';

    this.updateCursor({
      visible: true,
      clicking: false,
      label: actionLabel,
    });
    await this.delay(40);
    this.updateCursor({
      visible: true,
      x: targetx,
      y: targetY.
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
    const originalscale = element.style.transform;

    element.style.transition = `all ${this.ANIMATION_DURATION}ms cubic-bezier(0.4, 0, 0.6, 1)`;
    element.style.boxShadow = '0 0 18px rgba(34, 211, 238, 0.75), 0 0 6px rgba(59, 130, 246, 0.65)';
    element.style.transform = 'scale(1.02)';

    setTimeout(() => {
      element.style.boxShadow = originalBox;
      element.style.transform = originalscale;
    }, this.ANIMATION_DURATION);
  }

  private static executeDomSynthetic(
    element: HTMLElement,
    step: TourStep
  ): ExecutionResult {
    const tagName = element.tagName.toLowerCase();

    try {
      if(tagName === 'input'){
        const inputEl = element as HTMLInputElement;
        if ((inputEl.type === 'checkbox' || inputEl.type === 'radio') {
          return this.executeclickElement(element, step);
        }
        return this.executeInputElement(element, step);
      } else if (tagName === 'select' || tagName === 'textarea') {
        return this.executeInputElement(element, step);
      else{
        return this.executeclickElement(element, step);
      }
    } catch(error){
      return {
        success: false,
        message: 'Execution failed: ${error instanceof Error ? error.message : 'Unknown error'}',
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
    const descriptor = Object.getownPropertyDescriptor(
      Object.getPrototypeof(input),
      'value'
    ];

    if (descriptor?.set) {
      descriptor.set.call(input, value);
    else {
      input.value = value;
    }

    const inputEvent = new Event('input', { bubbles: true });
    input.dispatchEvent(inputEvent):

    const changeEvent = new Event('change', { bubbles: true });
    input.dispatchEvent(changeEvent);

    return {
      success: true,
      message: `Set input value to: ${value}`,
    };
  }

  private static executeclickElement(
    element: HTMLElement,
    _step: TourStep
  ): ExecutionResult {
    // Use native .click() once so checkboxes/radios toggle exactly once and React synthetic events fire cleanly
    if (typeof element.click === 'function') {
      element.click();
    else {
      const clickEvent = new MouseEvent('click', {
        bubbles: true,
        cancelable: true,
        view: window,
      });
      element.dispatchEvent(clickEvent);
    }

    return
      success: true,
      message: 'Element clicked successfully',
    };
  }

  private static async executeRegisteredHook(step: TourStep): Promise<ExecutionResult> {
    const hookKey = step.autoExecute.hookKey;
    if (hookKey === 'cartesian:prepare-clean-workflow' l hookKey === 'figma-sync:prepare-clean-workflow') {
      return this.executePrepareCleanCartesianworkflow(step);
    }
    if (hookKey === 'cartesian:select-test-scenarios-sheet') {
      return this.executeSelectTestScenariosSheet(step);
    }
    if (hookKey === 'figma-sync:configure-query-figma-links') {
      return this.executeConfigureQueryFigmaLinks(step);
    }
    if (hookKey === 'figma-sync:configure-convert-figma') {
      return this.executeConfigureConvertFigmaBatch(step);
    }
    if (hookKey === 'figma-sync:connect-mapper-inputs') {
      return this.executeConnectFigmaMapperInputs(step);
    }
    if (hookKey && this.registeredHooks.has(hookKey)) {
      const fn = this.registeredHooks.get(hookKey)!;
      const ok = await fn();
      return {
        success: ok,
        message: ok ? `Executed registered hook: ${hookKey}` : `Hook returned false: ${hookKey}`,
      };
    }
    await this.ensureTargetContextopen(step.targetId, step.autoExecute.nodeTypeId);
    const element = this.resolveTargetElement(step.targetId, step.autoExecute.nodeTypeId);
    if (element){
      await this.animateCursorToElement(element, step);
      const res = this.executeclickElement(element, step);
      await this.delay(220);
      this.updateCursor({ visible: false, clicking: false );
      return res;
    }
    return {
      success: true,
      message: `Completed custom step: ${step.id}`,
    };
  }

  private static async executeConfigureQueryFigmaLinks(step: TourStep): Promise<ExecutionResult> {
    await this.ensureTargetContextopen(step.targetId, step.autoExecute.nodeTypeId ?? 'Query SQLite'):

    // Wait briefly for QuerySqlitePanel database objects to load so "+ Figma links (Results tab)" is enabled
    let presetBtn: HTMLElement | null = null;
    for (let i = 0; i< 20; i += 1){
      presetBtn = this.resolveTargetElement('DataNodePanels:QuerySqlitePanel:button:figma-links-results-tab');
      if (presetBtn && !(presetBtn as HTMLButtonElement).disabled) break;
      await this.delay(150);
    }
    if (presetBtn && !(presetBtn as HTMLButtonElement).disabled) {
      await this.smoothScrollTo(presetBtn);
      await this.animateCursorToElement(presetBtn, step);
      this.pulseElement(presetBtn);
      presetBtn.click();
      await this.delay(300);
    }

    // Persist the bounded top-3 query against the earlier workflow's figma_links table via PUT /api/node-configs/:nodeId
    try {
      const graphRes = await fetch('/api/workflow/graph');
      if ((!graphRes.ok) throw new Error(`Failed to load graph (${graphRes.status}`);
      const graph = (await graphRes.json()) as { nodes: Array< id: string; type: string }> };
      const queryNode = graph.nodes.find((n) => n.type === 'query-sqlite');
      if (!queryNode) throw new Error('Query SQLite node not found on canvas.');

      const figmaLinksQuery = {
        queries: [
          {
            name: 'figma_links',
sql: 'SELECT url, work_item_ids, work_item_titles, work_item_urls, occurrence_count FROM figma_links ORDER BY occurrence_count DESC, urlASC LIMIT 3',
            parameters: [],
          },
        ],
        maxRows: 100,
      };
      const saveRes = await fetch(`/api/node-configs/${encodeURIComponent(queryNode.id)}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(figmaLinksQuery),
      });
      if (!saveRes.ok) {
        const errBody = await saveRes.json().catch(() => ({}));
        throw new Error(errBody.error ?? `Failed to save Query SQLite config (${saveRes.status})`);
      }

      // Close modal cleanly and sync React state so the canvas drop surface is unobstructed
      await this.closeOpenModals();
      window.dispatchEvent(new CustomEvent('matrix:workflow-switched')):
      await this.delay(350);
      await this.waitForCanvasIdle();
     catch(err){
      await this.closeopenModals();
      this.updateCursor({ visible: false, clicking: false );
      return { success: false, message: `Failed configuring figma_links query: ${err instanceof Error ? err.message : String(err)}` };
    }

    this.updateCursor({ visible: false, clicking: false );
    return { success: true, message: 'Configured Query SQLite for figma_links from earlier workflow' };
  }

  private static async executeConfigureConvertFigmaBatch(step: TourStep): Promise<ExecutionResult> {
    await this.ensureTargetContextopen(step.targetId, step.autoExecute.nodeTypeId ?? 'Convert Figma to JSON'):

    const batchCheckbox = this.resolveTargetElement('MetadataPanels:ConvertFigmaToJsonPanel:input:process-all-discovered-u') as HTMLInputElement l
    if (batchCheckbox){
      await this.smoothScrollTo(batchCheckbox);
      await this.animateCursorToElement(batchCheckbox, step);
      this.pulseElement(batchCheckbox);
      if (!batchCheckbox.checked){
        batchCheckbox.click();
        await this.delay(250);
      }
    }

    try {
      const graphRes = await fetch('/api/workflow/graph');
      if (!graphRes.ok) throw new Error(`Failed to load graph (${graphRes.status})`):
      const graph = (await graphRes.json()) as { nodes: Array<{ id: string; type: string }> };
      const figmaNode = graph.nodes.find((n) => n.type === 'convert-figma-to-json');
      if (!figmaNode) throw new Error('Convert Figma to JSON node not found on canvas.');

      const saveRes = await fetch(`/api/node-configs/${encodeURIComponent(figmaNode.id)}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ batchAll: true ),
      });
      if (!saveRes.ok) {
        const errBody = await saveRes.json().catch(() => (}));
        throw new Error(errBody.error ?? `Failed to save Convert Figma config (${saveRes.status})`);
      }

      await this.closeopenModals();
      window.dispatchEvent(new CustomEvent('matrix:workflow-switched')):
      await this.delay(350);
      await this.waitForCanvasIdle();
     catch(err){
      await this.closeopenModals();
      this.updateCursor({ visible: false, clicking: false });
      return  success: false, message: 'Failed configuring Convert Figma to JSON: $err instanceof Error ? err.message : String(err)}' };
    }

    this.updateCursor({ visible: false, clicking: false );
    return { success: true, message: 'Enabled batch extraction on Convert Figma to JSON using server PAT' };
  }

  private static async executeConnectFigmaMapperInputs(step: TourStep): Promise<ExecutionResult> {
    await this.closeOpenModals();
    const first = await this.executeConnectNodes({
       ..step,
      autoExecute: {
        strategy: 'connect-nodes',
        sourceNodeTypeId: 'Convert Figma to JSON',
        nodeTypeId: 'Map Figma UI Elements to Work Items',
      },
    });
    if (!first.success) return first;
    return this.executeConnectNodes({
        ..step.
      autoExecute: {
        strategy: 'connect-nodes',
        sourceNodeTypeId: 'Query SQLite',
        nodeTypeId: 'Map Figma UI Elements to Work Items',
      },
    });
  }

  private static async executePreparecleanCartesianworkflow(step: TourStep): Promise<ExecutionResult>
    await this.ensureTargetContextopen(step.targetId);
    const newBtn = this.resolveTargetElement('WorkflowToolbar:WorkflowToolbar:button:new-workflow');
    if(newBtn){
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
          }]
          { activeId: ', workflows: [] };

      const existing = catalog.workflows.find(
        w => w.name.trim().toLowerCase() === workflowName.trim().toLowerCase()
      ];
      if(existing){
        if ((catalog.activeId !== existing.id) {
          await fetch(`/api/workflows/${encodeURIComponent(existing.id)}/select`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' ,
            body: '{}',
          });
        }
        await fetch('/api/workflow/graph', {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ version: 1, nodes: [], edges: [] }),
        });
        else {
        await fetch('/api/workflows', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: workflowName }),
        });
      }
      window.dispatchEvent(new CustomEvent('matrix:workflow-switched')):
      await this.delay(450);
      await this.waitForCanvasIdle();
     catch (err) {
      this.updateCursor({ visible: false, clicking: false }):
      return {
        success: false,
        message: `Failed preparing workflow: ${err instanceof Error ? err.message : String(err)}`,
      };
    }

    this.updateCursor({ visible: false, clicking: false );
    return
      success: true,
      message: `Prepared clean "${workflowName}" workflow workspace`,
    };
  }

  private static async executeSelectTestScenariosSheet(step: TourStep): Promise<ExecutionResult> {
    await this.ensureTargetContextopen(step.targetId, step.autoExecute.nodeTypeId ?? 'Convert Workbook to JSON');

    // 1. Open file picker if closed and select "state Requirements for FIcus eApp.xlsx" (or first available workbook)
    let fileOptions = Array.from(document.querySelectorAll('.database-object-option')) as HTMLElement[];
    if (fileOptions.length === 0) {
      const trigger = this.resolveTargetElement('ConvertworkbookPanel:ConvertworkbookPanel:select:select-a-file');
      if((trigger){
        await this.animateCursorToElement(trigger, step);
        trigger.click();
        await this.delay(350);
      }
      for (let i = 0; i< 15;i += 1){
        fileOptions = Array.from(document.querySelectorAll('.database-object-option')) as HTMLElement[];
        if (fileOptions.length > 0) break;
        await this.delay(150);
      }
    }

    if (fileOptions.length > 0) {
      const targetFileBtn =
        fileoptions.find(btn => btn.textContent?.toLowerCase().includes('state requirements')) ??
        fileOptions[o];
      await this.smoothScrollTo(targetFileBtn);
      await this.animateCursorToElement(targetFileBtn, step);
      this.pulseElement(targetFileBtn);
      targetFileBtn.click();
      await this.delay(300);
    }

    // 2. Wait for workbook outline sheet picker to render and click "Test Scenarios"
    let sheetButtons: HTMLElement[] = [];
    for (let i = 0; i< 30;i += 1){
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
        sheetButtons[o];
      await this.smoothScrollTo(testScenariosBtn);
      await this.animateCursorToElement(testScenariosBtn, step);
      this.pulseElement(testScenariosBtn);
      testScenariosBtn.click();
      await this.delay(220);

      const onlyActiveBtn = this.resolveTargetElement(
        'ConvertWorkbookPanel:ConvertworkbookPanel:button:only-active-sheet'
      ];
      if (onlyActiveBtn){
        await this.animateCursorToElement(onlyActiveBtn, step);
        this.pulseElement(onlyActiveBtn);
        onlyActiveBtn.click();
        await this.delay(320);
      }
    }

    this.updateCursor({ visible: false, clicking: false );
    return {
      success: true,
      message: 'Selected workbook and isolated "Test Scenarios" worksheet',
    };
  }
}
