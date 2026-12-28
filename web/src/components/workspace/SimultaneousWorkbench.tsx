import React, { useRef } from 'react';
import { Maximize2, Minimize2, X } from 'lucide-react';
import type { WorkbenchPaneId, WorkspaceLayoutController } from '../../hooks/useWorkspaceLayout';

export interface WorkbenchTileSpec {
  id: WorkbenchPaneId;
  row: 'top' | 'bottom' | 'right';
  title: string;
  accent: string;
  icon: React.ReactNode;
  badge?: string;
  headerActions?: React.ReactNode;
  content: React.ReactNode;
}

export interface SimultaneousWorkbenchProps {
  layout: WorkspaceLayoutController;
  explorerContent: React.ReactNode;
  tiles: WorkbenchTileSpec[];
  leftSlideoutDrawer?: React.ReactNode;
}

interface TileFrameProps {
  tile: WorkbenchTileSpec;
  isSolo: boolean;
  canClose: boolean;
  style?: React.CSSProperties;
  onToggleSolo: () => void;
  onClose: () => void;
}

const WorkbenchTileFrame: React.FC<TileFrameProps> = ({
  tile,
  isSolo,
  canClose,
  style,
  onToggleSolo,
  onClose,
}) => (
  <section
    className={`sw-tile ${isSolo ? 'is-solo' : ''}`}
    data-testid={`workbench-tile-${tile.id}`}
    data-pane-id={tile.id}
    style={{ ...style, ['--tile-accent' as any]: tile.accent }}
  >
    <header
      className="sw-tile-header"
      onDoubleClick={onToggleSolo}
      title="Double-click header to expand or restore simultaneous view"
    >
      <div className="sw-tile-title-group">
        <span className="sw-tile-dot" style={{ background: tile.accent }} />
        <span className="sw-tile-icon" style={{ color: tile.accent }}>{tile.icon}</span>
        <span className="sw-tile-title">{tile.title}</span>
        {tile.badge && (
          <span
            className="sw-tile-badge"
            style={{ color: tile.accent, borderColor: `${tile.accent}40`, background: `${tile.accent}14` }}
          >
            {tile.badge}
          </span>
        )}
      </div>
      <div className="sw-tile-controls" onDoubleClick={(e) => e.stopPropagation()}>
        {tile.headerActions}
        <button
          type="button"
          className={`sw-tile-btn ${isSolo ? 'active' : ''}`}
          data-testid={`workbench-tile-${tile.id}-solo-btn`}
          onClick={onToggleSolo}
          title={isSolo ? 'Restore simultaneous multi-pane grid (Esc)' : `Expand ${tile.title} across workbench`}
          aria-label={isSolo ? 'Restore multi-pane grid' : `Expand ${tile.title}`}
        >
          {isSolo ? <Minimize2 size={11} /> : <Maximize2 size={11} />}
        </button>
        {canClose && (
          <button
            type="button"
            className="sw-tile-btn close"
            data-testid={`workbench-tile-${tile.id}-close-btn`}
            onClick={onClose}
            title={`Hide ${tile.title} tile (re-enable anytime in top bar)`}
            aria-label={`Hide ${tile.title}`}
          >
            <X size={11} />
          </button>
        )}
      </div>
    </header>
    <div className="sw-tile-body">
      {tile.content}
    </div>
  </section>
);

export const SimultaneousWorkbench: React.FC<SimultaneousWorkbenchProps> = ({
  layout,
  explorerContent,
  tiles,
  leftSlideoutDrawer,
}) => {
  const workbenchRef = useRef<HTMLDivElement | null>(null);
  const gridRef = useRef<HTMLDivElement | null>(null);
  const topRowRef = useRef<HTMLDivElement | null>(null);
  const bottomRowRef = useRef<HTMLDivElement | null>(null);

  const {
    visiblePanes,
    soloPaneId,
    toggleSoloPane,
    closePane,
    framesPanelWidth,
    setFramesPanelWidth,
    isDraggingFrames,
    armedSplitter,
    handleSplitterMouseEnter,
    handleSplitterMouseLeave,
    handleFramesResizer,
    topRowHeightPct,
    setTopRowHeightPct,
    topPrimaryColPct,
    setTopPrimaryColPct,
    bottomPrimaryColPct,
    setBottomPrimaryColPct,
    rightSidebarWidthPct,
    setRightSidebarWidthPct,
    isDraggingRowSplit,
    isDraggingTopColSplit,
    isDraggingBottomColSplit,
    isDraggingRightSidebar,
    handleRowResizer,
    handleTopColResizer,
    handleBottomColResizer,
    handleRightSidebarResizer,
  } = layout;

  const isExplorerVisible = visiblePanes.explorer;

  const activeTopTiles = tiles.filter((t) => t.row === 'top' && visiblePanes[t.id]);
  const activeBottomTiles = tiles.filter((t) => t.row === 'bottom' && visiblePanes[t.id]);
  const activeRightTiles = tiles.filter((t) => t.row === 'right' && visiblePanes[t.id]);
  const totalGridTiles = activeTopTiles.length + activeBottomTiles.length;
  const totalOpenTiles = totalGridTiles + activeRightTiles.length;

  const soloTile = soloPaneId ? tiles.find((t) => t.id === soloPaneId && visiblePanes[t.id]) || null : null;
  const isRightSolo = Boolean(soloTile && soloTile.row === 'right');
  const hasVisibleTop = activeTopTiles.length > 0 && (!soloTile || soloTile.row === 'top');
  const hasVisibleBottom = activeBottomTiles.length > 0 && (!soloTile || soloTile.row === 'bottom');
  const hasVisibleRight = activeRightTiles.length > 0 && (!soloTile || soloTile.row === 'right');

  const renderRow = (
    rowTiles: WorkbenchTileSpec[],
    rowKind: 'top' | 'bottom',
    rowRef: React.RefObject<HTMLDivElement | null>,
    primaryPct: number,
    isDraggingCol: boolean,
    onColResize: (e: React.MouseEvent, w: number) => void,
    onResetColPct: () => void,
    rowStyle?: React.CSSProperties
  ) => {
    if (rowTiles.length === 0) return null;
    const rowHiddenBySolo = Boolean(soloTile && soloTile.row !== rowKind);

    return (
      <div
        ref={rowRef}
        className={`sw-row sw-row-${rowKind}`}
        data-testid={`workbench-row-${rowKind}`}
        style={rowHiddenBySolo ? { display: 'none' } : rowStyle}
      >
        {rowTiles.map((tile, idx) => {
          const isThisSolo = soloTile?.id === tile.id;
          const hiddenBySolo = Boolean(soloTile && !isThisSolo);
          const isTwoPaneSplit = !soloTile && rowTiles.length === 2;
          const tileStyle: React.CSSProperties = hiddenBySolo
            ? { display: 'none' }
            : isThisSolo
              ? { flex: '1 1 100%', minWidth: 0, minHeight: 0 }
              : isTwoPaneSplit
                ? idx === 0
                  ? { flex: `0 0 calc(${primaryPct}% - 4px)`, minWidth: 0 }
                  : { flex: '1 1 0', minWidth: 0 }
                : { flex: '1 1 0', minWidth: 0 };

          return (
            <React.Fragment key={tile.id}>
              {!soloTile && idx > 0 && isTwoPaneSplit && (
                <div
                  className={`sw-splitter-v ${isDraggingCol ? 'dragging' : ''}`}
                  data-testid={`workbench-vsplit-${rowKind}`}
                  onMouseDown={(e) => onColResize(e, rowRef.current?.clientWidth || window.innerWidth)}
                  onDoubleClick={onResetColPct}
                  role="separator"
                  aria-orientation="vertical"
                  title="Drag to resize columns · Double-click to reset"
                >
                  <div className="sw-splitter-grip-v" />
                </div>
              )}
              {!soloTile && idx > 0 && !isTwoPaneSplit && <div className="sw-tile-divider-v" />}
              <WorkbenchTileFrame
                tile={tile}
                isSolo={isThisSolo}
                canClose={totalOpenTiles > 1}
                style={tileStyle}
                onToggleSolo={() => toggleSoloPane(tile.id)}
                onClose={() => closePane(tile.id)}
              />
            </React.Fragment>
          );
        })}
      </div>
    );
  };

  return (
    <div
      ref={workbenchRef}
      className={`simultaneous-workbench ${(isDraggingFrames || isDraggingRowSplit || isDraggingTopColSplit || isDraggingBottomColSplit || isDraggingRightSidebar) ? 'is-resizing' : ''}`}
      data-testid="simultaneous-workbench"
    >
      {/* Left Permanent Resizable Explorer Column */}
      {isExplorerVisible && (
        <>
          <aside
            className="sw-explorer-column"
            data-testid="capture-pane-1-explorer"
            style={{ width: `${framesPanelWidth}px`, flexShrink: 0 }}
          >
            {explorerContent}
          </aside>
          <div
            className={`panel-resizer ${isDraggingFrames ? 'dragging' : ''} ${armedSplitter === 'frames' ? 'hover-armed' : ''}`}
            data-testid="workbench-explorer-resizer"
            onMouseEnter={() => handleSplitterMouseEnter('frames')}
            onMouseLeave={handleSplitterMouseLeave}
            onMouseDown={handleFramesResizer}
            onDoubleClick={() => setFramesPanelWidth(286)}
            role="separator"
            aria-orientation="vertical"
            title="Drag to resize Explorer · Double-click to reset"
          >
            <div className="panel-resizer-line" />
            <div className="panel-resizer-pill" onMouseDown={handleFramesResizer} />
          </div>
        </>
      )}

      {/* Left Sidebar Contextual Slide-Out Drawer (e.g. Map Selected Image + Stitched OCR _map.md) */}
      {leftSlideoutDrawer}

      {/* Main Simultaneous Tiled Grid (ZERO covering overlays, ZERO view switching, keep-alive on Solo) */}
      <div
        ref={gridRef}
        className="sw-grid-stage"
        data-testid="workbench-grid-stage"
        style={isRightSolo ? { display: 'none' } : undefined}
      >
        {totalOpenTiles === 0 ? (
          <div className="sw-empty-workbench">
            <p>All workspace panes are hidden. Click any pane chip in the top bar (or Reset) to display them simultaneously.</p>
          </div>
        ) : totalGridTiles === 0 ? null : (
          <>
            {renderRow(
              activeTopTiles,
              'top',
              topRowRef,
              topPrimaryColPct,
              isDraggingTopColSplit,
              handleTopColResizer,
              () => setTopPrimaryColPct(58),
              soloTile
                ? { flex: '1 1 100%', minHeight: 0 }
                : hasVisibleBottom
                  ? { flex: `0 0 calc(${topRowHeightPct}% - 4px)`, minHeight: 0 }
                  : { flex: '1 1 100%', minHeight: 0 }
            )}

            {!soloTile && hasVisibleTop && hasVisibleBottom && (
              <div
                className={`sw-splitter-h ${isDraggingRowSplit ? 'dragging' : ''}`}
                data-testid="workbench-hsplit"
                onMouseDown={(e) => handleRowResizer(e, gridRef.current?.clientHeight || window.innerHeight)}
                onDoubleClick={() => setTopRowHeightPct(46)}
                role="separator"
                aria-orientation="horizontal"
                title="Drag to resize Top / Bottom rows · Double-click to reset"
              >
                <div className="sw-splitter-grip-h" />
              </div>
            )}

            {renderRow(
              activeBottomTiles,
              'bottom',
              bottomRowRef,
              bottomPrimaryColPct,
              isDraggingBottomColSplit,
              handleBottomColResizer,
              () => setBottomPrimaryColPct(46),
              soloTile
                ? { flex: '1 1 100%', minHeight: 0 }
                : { flex: '1 1 0', minHeight: 0 }
            )}
          </>
        )}
      </div>

      {/* Full-Vertical-Height Right Sidebar Column (e.g., DAG Node & Connector Inspector mimicking Map) */}
      {hasVisibleRight && (
        <>
          {!isRightSolo && totalGridTiles > 0 && (
            <div
              className={`sw-splitter-v sw-right-sidebar-resizer ${isDraggingRightSidebar ? 'dragging' : ''}`}
              data-testid="workbench-right-sidebar-resizer"
              onMouseDown={(e) => {
                const totalW = (workbenchRef.current?.clientWidth || window.innerWidth) - (isExplorerVisible ? framesPanelWidth : 0);
                handleRightSidebarResizer(e, totalW);
              }}
              onDoubleClick={() => setRightSidebarWidthPct(54)}
              role="separator"
              aria-orientation="vertical"
              title="Drag to resize Right Inspector Sidebar · Double-click to reset"
            >
              <div className="sw-splitter-grip-v" />
            </div>
          )}
          <aside
            className={`sw-right-sidebar-column ${isRightSolo ? 'is-solo' : ''}`}
            data-testid="workbench-right-sidebar-column"
            style={
              isRightSolo || totalGridTiles === 0
                ? { flex: '1 1 100%', minWidth: 0, minHeight: 0 }
                : { flex: `0 0 calc(${rightSidebarWidthPct}% - 4px)`, minWidth: '380px', minHeight: 0 }
            }
          >
            {activeRightTiles.map((tile) => {
              const isThisSolo = soloTile?.id === tile.id;
              return (
                <WorkbenchTileFrame
                  key={tile.id}
                  tile={tile}
                  isSolo={isThisSolo}
                  canClose={totalOpenTiles > 1}
                  style={{ flex: '1 1 0', minWidth: 0, minHeight: 0 }}
                  onToggleSolo={() => toggleSoloPane(tile.id)}
                  onClose={() => closePane(tile.id)}
                />
              );
            })}
          </aside>
        </>
      )}
    </div>
  );
};
