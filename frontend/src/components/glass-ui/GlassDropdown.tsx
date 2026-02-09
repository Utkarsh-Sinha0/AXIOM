/**
 * GlassDropdown - Select dropdown with glass panel styling.
 */

import React from 'react';
import { ChevronDown } from 'lucide-react';

interface Option {
  value: string;
  label: string;
}

interface GlassDropdownProps {
  value: string;
  options: Option[];
  onChange: (value: string) => void;
  label?: string;
  className?: string;
}

export const GlassDropdown: React.FC<GlassDropdownProps> = ({
  value,
  options,
  onChange,
  label,
  className = '',
}) => {
  return (
    <div className={`space-y-1 ${className}`}>
      {label && (
        <label className="text-[11px] uppercase tracking-[0.2em] text-slate-500 font-medium">
          {label}
        </label>
      )}
      <div className="relative">
        <select
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className="
            w-full appearance-none rounded-xl border border-white/[0.15]
            bg-white/[0.06] backdrop-blur-[20px]
            px-3.5 py-2.5 pr-9 text-sm text-slate-800
            focus:outline-none focus:border-[#4285F4]/40 focus:ring-2 focus:ring-[#4285F4]/10
            transition-all duration-200 cursor-pointer
          "
        >
          {options.map((opt) => (
            <option key={opt.value} value={opt.value}>{opt.label}</option>
          ))}
        </select>
        <ChevronDown
          size={14}
          className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none"
        />
      </div>
    </div>
  );
};

export default GlassDropdown;
