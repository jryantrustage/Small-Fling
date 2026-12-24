import React from 'react';
import type { WrapTelemetry } from '../../types';

export function formatWrapCharShort(estChars?: number, declaredChars?: number): string {
  const est = Number(estChars || 0);
  if (!Number.isFinite(est) || est <= 0) return '';
  const fmt = (n: number) =>
    n >= 1_000_000
      ? `${(n / 1_000_000).toFixed(2)}M`
      : n >= 1_000
      ? `${Math.round(n / 1_000)}K`
      : `${n}`;
  const decl = Number(declaredChars || 0);
  if (decl > 0) {
    const pct = Math.min(100, Math.round((est / decl) * 100));
    return `~${fmt(est)}/${fmt(decl)} (${pct}%)`;
  }
  return `~${fmt(est)} ch`;
}

export interface ZeroGutterTelemetryOverlayProps {
  wrapTelemetry?: WrapTelemetry | null;
  compact?: boolean;
  /** True when the underlying image already has the visual gutter place-stamp baked into its pixels. */
  imageHasBakedStamp?: boolean;
}

/**
 * Zero-gutter place-stamp overlay for captured and live frames without visible gutter line numbers.
 * When the server already baked the visual place-stamp directly into the image's empty left gutter
 * (`imageHasBakedStamp` or `wrapTelemetry.baked_in_image`), renders a transparent hover tooltip
 * hit-zone over the baked gutter strip instead of duplicating opaque markup over the pixels.
 */
export const ZeroGutterTelemetryOverlay: React.FC<ZeroGutterTelemetryOverlayProps> = ({
  wrapTelemetry,
  compact = false,
  imageHasBakedStamp = false,
}) => {
  if (!wrapTelemetry || !wrapTelemetry.is_zero_gutter) return null;

  const topPdBadge = wrapTelemetry.top_pd_badge || `PD${wrapTelemetry.pd_from_top}`;
  const parentBadge = `L${wrapTelemetry.parent_line}`;
  const offsetBadge = `+PD${wrapTelemetry.pd_from_parent}`;
  const subpageBadge = `W${wrapTelemetry.wrap_subpage}`;
  const denomChars = wrapTelemetry.line_expected_chars || wrapTelemetry.declared_part_chars;
  const charEnd = wrapTelemetry.est_char_end || wrapTelemetry.est_chars_offset;
  const charHint = formatWrapCharShort(charEnd, denomChars);
  const isBaked = Boolean(imageHasBakedStamp || wrapTelemetry.baked_in_image);
  const hoverDetails = [
    `Zero-gutter place stamp: ${wrapTelemetry.gutter_badge} (Top ${topPdBadge}, ${subpageBadge})`,
    charHint ? `Position: ${charHint}` : '',
    wrapTelemetry.file_name ? `File: ${wrapTelemetry.file_name}` : '',
    wrapTelemetry.stitch_overlap_rows != null ? `Row overlap stitched: ${wrapTelemetry.stitch_overlap_rows}r` : '',
    wrapTelemetry.top_text_anchor ? `TOP R0: "${wrapTelemetry.top_text_anchor}"` : '',
    wrapTelemetry.bottom_text_anchor ? `BTM R21 → NXT +1: "${wrapTelemetry.bottom_text_anchor}"` : '',
  ]
    .filter(Boolean)
    .join('\n');

  if (!compact && isBaked) {
    return (
      <div
        data-testid="zero-gutter-canvas-overlay"
        data-baked-in-image="true"
        style={{
          position: 'absolute',
          left: '0.3%',
          top: '27.5%',
          bottom: '13.5%',
          width: '6.8%',
          minWidth: '50px',
          maxWidth: '86px',
          background: 'transparent',
          pointerEvents: 'auto',
          cursor: 'help',
          zIndex: 14,
        }}
        title={hoverDetails}
      />
    );
  }

  if (compact) {
    return (
      <div
        data-testid="zero-gutter-thumb-overlay"
        style={{
          position: 'absolute',
          left: '3px',
          top: '24px',
          bottom: '22px',
          width: '44px',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '3px 2px',
          borderRadius: '4px',
          background: 'rgba(15, 23, 42, 0.84)',
          border: '1px solid rgba(244, 114, 182, 0.55)',
          backdropFilter: 'blur(3px)',
          fontFamily: 'var(--font-mono)',
          pointerEvents: 'none',
          zIndex: 4,
        }}
      >
        <span style={{ fontSize: '8.5px', fontWeight: 800, color: '#22d3ee', lineHeight: 1.05 }}>
          {topPdBadge}
        </span>
        <span style={{ fontSize: '8px', fontWeight: 700, color: '#f472b6', lineHeight: 1.05 }}>
          {parentBadge}
        </span>
        <span style={{ fontSize: '8px', fontWeight: 800, color: '#fde68a', lineHeight: 1.05 }}>
          {offsetBadge}
        </span>
      </div>
    );
  }

  return (
    <div
      data-testid="zero-gutter-canvas-overlay"
      style={{
        position: 'absolute',
        left: '0.4%',
        top: '27.5%',
        bottom: '9.5%',
        width: '6.6%',
        minWidth: '52px',
        maxWidth: '82px',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '6px 3px',
        borderRadius: '6px',
        background: 'linear-gradient(180deg, rgba(15, 23, 42, 0.90) 0%, rgba(17, 24, 39, 0.82) 50%, rgba(15, 23, 42, 0.90) 100%)',
        border: '1px solid rgba(244, 114, 182, 0.6)',
        boxShadow: '0 0 12px rgba(244, 114, 182, 0.22)',
        fontFamily: 'var(--font-mono)',
        pointerEvents: 'none',
        zIndex: 14,
      }}
      title={`Zero-gutter wrapped continuation of Line ${wrapTelemetry.parent_line} (${wrapTelemetry.gutter_badge} · Top ${topPdBadge})`}
    >
      {/* Top: Cumulative PageDown from Line 1 */}
      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '2px' }}>
        <span
          style={{
            fontSize: '8px',
            fontWeight: 700,
            color: '#94a3b8',
            letterSpacing: '0.3px',
            textTransform: 'uppercase',
          }}
        >
          TOP
        </span>
        <span
          style={{
            fontSize: '10.5px',
            fontWeight: 800,
            color: '#22d3ee',
            background: 'rgba(34, 211, 238, 0.14)',
            border: '1px solid rgba(34, 211, 238, 0.45)',
            borderRadius: '4px',
            padding: '1px 4px',
            lineHeight: 1.1,
          }}
        >
          {topPdBadge}
        </span>
      </div>

      {/* Middle: Anchor-Relative Gutter Line + PageDown offset + ruler ticks */}
      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '4px', width: '100%' }}>
        <div
          style={{
            width: '75%',
            height: '1px',
            background: 'rgba(244, 114, 182, 0.35)',
          }}
        />
        <span style={{ fontSize: '10px', fontWeight: 800, color: '#f472b6', lineHeight: 1.1 }}>
          {parentBadge}
        </span>
        <span
          style={{
            fontSize: '10px',
            fontWeight: 800,
            color: '#fde68a',
            background: 'rgba(245, 158, 11, 0.16)',
            border: '1px solid rgba(251, 191, 36, 0.45)',
            borderRadius: '4px',
            padding: '1px 4px',
            lineHeight: 1.1,
          }}
        >
          {offsetBadge}
        </span>
        <span style={{ fontSize: '8.5px', fontWeight: 700, color: '#cbd5e1', lineHeight: 1.1 }}>
          {subpageBadge}
        </span>
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '3px', opacity: 0.72, marginTop: '2px' }}>
          <span style={{ fontSize: '8px', color: '#94a3b8' }}>+0r</span>
          <span style={{ fontSize: '8px', color: '#64748b' }}>+10r</span>
          <span style={{ fontSize: '8px', color: '#94a3b8' }}>+20r</span>
        </div>
        <div
          style={{
            width: '75%',
            height: '1px',
            background: 'rgba(244, 114, 182, 0.35)',
          }}
        />
      </div>

      {/* Bottom: Step Unit + Approx Char Progress */}
      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '2px', textAlign: 'center' }}>
        <span style={{ fontSize: '8px', fontWeight: 700, color: '#34d399', lineHeight: 1.05 }}>
          {wrapTelemetry.step_unit === 'PD'
            ? `1PD-${wrapTelemetry.overlap_up_arrows ?? 2}↑`
            : 'WRAP'}
        </span>
        {charHint && (
          <span style={{ fontSize: '7.5px', color: '#94a3b8', lineHeight: 1.05, wordBreak: 'break-word' }}>
            {charHint.split(' ')[0]}
          </span>
        )}
      </div>
    </div>
  );
};

export default ZeroGutterTelemetryOverlay;
