import { useState, useCallback, useEffect } from 'react';
import type { RefObject } from 'react';
import { useLatestRef } from './useLatestRef';

export function centerElementInScroll(
  container: HTMLElement | null,
  child: Element | null,
  ratio = 0.42
): number | null {
  if (!container || !child) return null;
  const cRect = container.getBoundingClientRect();
  const elRect = child.getBoundingClientRect();
  if (elRect.height <= 0) return null;
  const nextTop = Math.max(0, container.scrollTop + elRect.top - cRect.top - (cRect.height - elRect.height) * ratio);
  container.scrollTop = nextTop;
  return nextTop;
}

export interface BeamCoords {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  width: number;
  height: number;
  label?: string;
  isError?: boolean;
}

export interface ConnectorBeamEndpoints {
  leftEl: Element | null;
  rightEl: Element | null;
  clipRight?: boolean;
  label?: string;
  isError?: boolean;
}

export interface UseConnectorBeamOptions {
  isActive: boolean;
  stageRef: RefObject<HTMLElement | null>;
  leftScrollRef: RefObject<HTMLElement | null>;
  rightScrollRef: RefObject<HTMLElement | null>;
  resolveEndpoints: (stage: HTMLElement) => ConnectorBeamEndpoints | null;
  /** Changing scalar key (e.g. active line / zoom / layout key) that triggers a fresh measurement. */
  recomputeKey?: string | number | boolean;
}

/**
 * Measures left/right DOM rows inside a shared stage container and maintains
 * cubic-bezier connector coordinates, clipped to visible pane scroll bounds.
 */
export function useConnectorBeam({
  isActive,
  stageRef,
  leftScrollRef,
  rightScrollRef,
  resolveEndpoints,
  recomputeKey,
}: UseConnectorBeamOptions): {
  beamCoords: BeamCoords | null;
  recomputeBeam: () => void;
  scheduleRecomputeBeam: () => void;
} {
  const [beamCoords, setBeamCoords] = useState<BeamCoords | null>(null);
  const resolveRef = useLatestRef(resolveEndpoints);

  const recomputeBeam = useCallback(() => {
    if (!isActive) return;
    const stage = stageRef.current;
    if (!stage) {
      setBeamCoords(null);
      return;
    }
    const endpoints = resolveRef.current(stage);
    if (!endpoints || !endpoints.leftEl || !endpoints.rightEl) {
      setBeamCoords(null);
      return;
    }
    const sRect = stage.getBoundingClientRect();
    const lRect = endpoints.leftEl.getBoundingClientRect();
    const rRect = endpoints.rightEl.getBoundingClientRect();
    if (sRect.width <= 0 || sRect.height <= 0 || lRect.height <= 0 || rRect.height <= 0) {
      setBeamCoords(null);
      return;
    }

    const lPane = leftScrollRef.current?.getBoundingClientRect();
    const rPane = rightScrollRef.current?.getBoundingClientRect();
    if (lPane && (lRect.bottom < lPane.top || lRect.top > lPane.bottom)) {
      setBeamCoords(null);
      return;
    }
    if (endpoints.clipRight !== false && rPane && (rRect.bottom < rPane.top || rRect.top > rPane.bottom)) {
      setBeamCoords(null);
      return;
    }

    setBeamCoords({
      x1: lRect.right - sRect.left - 2,
      y1: lRect.top + lRect.height * 0.5 - sRect.top,
      x2: rRect.left - sRect.left + 2,
      y2: rRect.top + rRect.height * 0.5 - sRect.top,
      width: sRect.width,
      height: sRect.height,
      label: endpoints.label,
      isError: endpoints.isError,
    });
  }, [isActive, stageRef, leftScrollRef, rightScrollRef, resolveRef]);

  const scheduleRecomputeBeam = useCallback(() => {
    window.requestAnimationFrame(recomputeBeam);
  }, [recomputeBeam]);

  useEffect(() => {
    if (!isActive) return;
    const raf = window.requestAnimationFrame(recomputeBeam);
    const onResize = () => window.requestAnimationFrame(recomputeBeam);
    window.addEventListener('resize', onResize);
    return () => {
      window.cancelAnimationFrame(raf);
      window.removeEventListener('resize', onResize);
    };
  }, [isActive, recomputeBeam, recomputeKey]);

  return { beamCoords, recomputeBeam, scheduleRecomputeBeam };
}
