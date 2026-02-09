import React from 'react';

interface AxiomIconProps {
  className?: string;
}

export const AxiomIcon: React.FC<AxiomIconProps> = ({ className = 'w-20 h-20' }) => {
  const uid = React.useId().replace(/:/g, '');
  const gradientId = `axiom-gradient-${uid}`;
  const glowId = `axiom-glow-${uid}`;

  return (
    <svg
      className={className}
      viewBox="0 0 200 200"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={gradientId} x1="100" y1="0" x2="100" y2="200" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#A5F3FC" />
          <stop offset="100%" stopColor="#0891B2" />
        </linearGradient>

        <filter id={glowId} x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="2" result="blur" />
          <feComposite in="SourceGraphic" in2="blur" operator="over" />
        </filter>
      </defs>

      <g filter={`url(#${glowId})`}>
        <g>
          <path d="M91.34 95L100 90L108.66 95" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
          <path d="M82.68 90L100 80L117.32 90" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
          <path d="M74.02 85L100 70L125.98 85" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
          <path d="M65.36 80L100 60L134.64 80" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
          <path d="M56.7 75L100 50L143.3 75" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
          <path d="M48.04 70L100 40L151.96 70" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
        </g>

        <g transform="rotate(120 100 100)">
          <path d="M91.34 95L100 90L108.66 95" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
          <path d="M82.68 90L100 80L117.32 90" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
          <path d="M74.02 85L100 70L125.98 85" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
          <path d="M65.36 80L100 60L134.64 80" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
          <path d="M56.7 75L100 50L143.3 75" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
          <path d="M48.04 70L100 40L151.96 70" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
        </g>

        <g transform="rotate(240 100 100)">
          <path d="M91.34 95L100 90L108.66 95" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
          <path d="M82.68 90L100 80L117.32 90" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
          <path d="M74.02 85L100 70L125.98 85" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
          <path d="M65.36 80L100 60L134.64 80" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
          <path d="M56.7 75L100 50L143.3 75" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
          <path d="M48.04 70L100 40L151.96 70" stroke={`url(#${gradientId})`} strokeWidth="3" strokeLinecap="square" strokeLinejoin="miter" />
        </g>
      </g>
    </svg>
  );
};

