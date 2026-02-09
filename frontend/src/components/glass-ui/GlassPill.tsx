/**
 * GlassPill - Status / tag pill with glass effect.
 */

import React from 'react';

type Variant = 'default' | 'success' | 'warning' | 'danger' | 'info';

interface GlassPillProps {
  variant?: Variant;
  children: React.ReactNode;
  icon?: React.ReactNode;
  className?: string;
}

const variantClasses: Record<Variant, string> = {
  default: 'bg-white/[0.08] text-slate-600 border-white/[0.12]',
  success: 'bg-emerald-500/10 text-emerald-700 border-emerald-400/20',
  warning: 'bg-amber-500/10 text-amber-700 border-amber-400/20',
  danger: 'bg-red-500/10 text-red-700 border-red-400/20',
  info: 'bg-blue-500/10 text-blue-700 border-blue-400/20',
};

export const GlassPill: React.FC<GlassPillProps> = ({
  variant = 'default',
  children,
  icon,
  className = '',
}) => {
  return (
    <span
      className={`
        inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-semibold
        border backdrop-blur-sm
        ${variantClasses[variant]} ${className}
      `}
    >
      {icon}
      {children}
    </span>
  );
};

export default GlassPill;
