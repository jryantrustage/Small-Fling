import React from 'react';
import type { BeamCoords } from '../../hooks/useConnectorBeam';

export interface ConnectorBeamSvgProps {
  beam: BeamCoords | null;
  testId?: string;
  curveOffset?: number;
  dotRadius?: number;
  strokeColor?: string;
  errorColor?: string;
}

export const ConnectorBeamSvg: React.FC<ConnectorBeamSvgProps> = ({
  beam,
  testId,
  curveOffset = 24,
  dotRadius = 3.5,
  strokeColor = '#34d399',
  errorColor = '#f87171',
}) => {
  if (!beam || beam.width <= 0 || beam.height <= 0) return null;
  const stroke = beam.isError ? errorColor : strokeColor;

  return (
    <svg
      className="ocr-overlay-beam-svg"
      data-testid={testId}
      width={beam.width}
      height={beam.height}
      viewBox={`0 0 ${beam.width} ${beam.height}`}
    >
      <path
        d={`M ${beam.x1} ${beam.y1} C ${beam.x1 + curveOffset} ${beam.y1}, ${beam.x2 - curveOffset} ${beam.y2}, ${beam.x2} ${beam.y2}`}
        fill="none"
        stroke={stroke}
        strokeWidth="1.75"
        strokeOpacity="0.85"
      />
      <circle cx={beam.x1} cy={beam.y1} r={dotRadius} fill="#0b0e14" stroke={stroke} strokeWidth="1.75" />
      <circle cx={beam.x2} cy={beam.y2} r={dotRadius} fill={stroke} stroke="#0b0e14" strokeWidth="1.25" />
    </svg>
  );
};
