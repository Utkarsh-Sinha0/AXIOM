import React from 'react';

export type VehicleType = 'car' | 'bus' | 'bike' | 'tram' | 'truck';

interface VehicleWireframeProps {
  type: VehicleType;
  className?: string;
}

const strokeProps = {
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.6,
  strokeLinecap: 'round' as const,
  strokeLinejoin: 'round' as const,
};

export const VehicleWireframe: React.FC<VehicleWireframeProps> = ({ type, className }) => {
  switch (type) {
    case 'bus':
      return (
        <svg viewBox="0 0 120 60" className={className}>
          <rect x="8" y="14" width="104" height="28" rx="6" {...strokeProps} />
          <rect x="18" y="20" width="26" height="12" rx="2" {...strokeProps} />
          <rect x="48" y="20" width="26" height="12" rx="2" {...strokeProps} />
          <rect x="78" y="20" width="26" height="12" rx="2" {...strokeProps} />
          <circle cx="30" cy="46" r="6" {...strokeProps} />
          <circle cx="90" cy="46" r="6" {...strokeProps} />
        </svg>
      );
    case 'bike':
      return (
        <svg viewBox="0 0 120 60" className={className}>
          <circle cx="30" cy="40" r="12" {...strokeProps} />
          <circle cx="90" cy="40" r="12" {...strokeProps} />
          <path d="M30 40 L50 24 L68 40" {...strokeProps} />
          <path d="M50 24 L60 18 L72 18" {...strokeProps} />
          <path d="M68 40 L78 24 L90 40" {...strokeProps} />
        </svg>
      );
    case 'tram':
      return (
        <svg viewBox="0 0 120 60" className={className}>
          <rect x="14" y="16" width="92" height="26" rx="6" {...strokeProps} />
          <path d="M30 16 L40 8 L80 8 L90 16" {...strokeProps} />
          <circle cx="34" cy="46" r="5" {...strokeProps} />
          <circle cx="86" cy="46" r="5" {...strokeProps} />
        </svg>
      );
    case 'truck':
      return (
        <svg viewBox="0 0 120 60" className={className}>
          <rect x="10" y="22" width="64" height="20" rx="4" {...strokeProps} />
          <rect x="74" y="26" width="30" height="16" rx="3" {...strokeProps} />
          <circle cx="30" cy="46" r="6" {...strokeProps} />
          <circle cx="74" cy="46" r="6" {...strokeProps} />
          <circle cx="98" cy="46" r="6" {...strokeProps} />
        </svg>
      );
    default:
      return (
        <svg viewBox="0 0 120 60" className={className}>
          <rect x="12" y="22" width="96" height="18" rx="6" {...strokeProps} />
          <path d="M28 22 L44 14 L76 14 L92 22" {...strokeProps} />
          <circle cx="36" cy="44" r="6" {...strokeProps} />
          <circle cx="84" cy="44" r="6" {...strokeProps} />
        </svg>
      );
  }
};
