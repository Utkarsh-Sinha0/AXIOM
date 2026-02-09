/**
 * GlassInput - Text input with frosted glass background.
 */

import React from 'react';

interface GlassInputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  icon?: React.ReactNode;
}

export const GlassInput: React.FC<GlassInputProps> = ({
  label,
  icon,
  className = '',
  ...rest
}) => {
  return (
    <div className={`space-y-1 ${className}`}>
      {label && (
        <label className="text-[11px] uppercase tracking-[0.2em] text-slate-500 font-medium">
          {label}
        </label>
      )}
      <div className="relative">
        {icon && (
          <span className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400">
            {icon}
          </span>
        )}
        <input
          className={`
            w-full rounded-xl border border-white/[0.15]
            bg-white/[0.06] backdrop-blur-[20px]
            px-3.5 py-2.5 text-sm text-slate-800
            placeholder:text-slate-400
            focus:outline-none focus:border-[#4285F4]/40 focus:ring-2 focus:ring-[#4285F4]/10
            transition-all duration-200
            ${icon ? 'pl-9' : ''}
          `}
          {...rest}
        />
      </div>
    </div>
  );
};

export default GlassInput;
