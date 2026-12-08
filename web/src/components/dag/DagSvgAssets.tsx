import React from 'react';

export const DagSvgAssets: React.FC = () => (
  <svg width="0" height="0" aria-hidden="true" style={{ position: 'absolute', pointerEvents: 'none' }}>
    <defs>
      <linearGradient id="dag-flow-emerald" x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stopColor="#60a5fa" />
        <stop offset="100%" stopColor="#34d399" />
      </linearGradient>
      <linearGradient id="dag-flow-blue" x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stopColor="#3b82f6" />
        <stop offset="100%" stopColor="#60a5fa" />
      </linearGradient>
      <linearGradient id="dag-flow-purple" x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stopColor="#34d399" />
        <stop offset="100%" stopColor="#a78bfa" />
      </linearGradient>
      <linearGradient id="dag-flow-amber" x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stopColor="#8b5cf6" />
        <stop offset="100%" stopColor="#eab308" />
      </linearGradient>
      <linearGradient id="dag-flow-heat" x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stopColor="#f59e0b" />
        <stop offset="100%" stopColor="#f87171" />
      </linearGradient>
      <filter id="dag-wire-glow" x="-20%" y="-20%" width="140%" height="140%">
        <feGaussianBlur stdDeviation="0.8" result="blur" />
        <feComposite in="SourceGraphic" in2="blur" operator="over" />
      </filter>
      <marker id="dag-arrowhead-green" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
        <polygon points="1 1, 5.5 3, 1 5" fill="#34d399" />
      </marker>
      <marker id="dag-arrowhead-blue" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
        <polygon points="1 1, 5.5 3, 1 5" fill="#60a5fa" />
      </marker>
      <marker id="dag-arrowhead-purple" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
        <polygon points="1 1, 5.5 3, 1 5" fill="#a78bfa" />
      </marker>
      <marker id="dag-arrowhead-amber" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
        <polygon points="1 1, 5.5 3, 1 5" fill="#eab308" />
      </marker>
      <marker id="dag-arrowhead-heat" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
        <polygon points="1 1, 5.5 3, 1 5" fill="#f59e0b" />
      </marker>
    </defs>
  </svg>
);
