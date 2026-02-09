/**
 * GlassToggle - Toggle switch with glass capsule and animated knob.
 */

import React from 'react';
import { motion } from 'framer-motion';
import { spring } from '../../lib/glass-theme';

interface GlassToggleProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label?: string;
  size?: 'sm' | 'md';
  className?: string;
  disabled?: boolean;
}

const sizes = {
  sm: { track: 'w-9 h-5', knob: 'h-3.5 w-3.5', offset: 16 },
  md: { track: 'w-11 h-6', knob: 'h-4.5 w-4.5', offset: 20 },
};

export const GlassToggle: React.FC<GlassToggleProps> = ({
  checked,
  onChange,
  label,
  size = 'md',
  className = '',
  disabled = false,
}) => {
  const s = sizes[size];

  return (
    <label className={`inline-flex items-center gap-2 cursor-pointer select-none ${disabled ? 'opacity-50 pointer-events-none' : ''} ${className}`}>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        onClick={() => onChange(!checked)}
        disabled={disabled}
        className={`
          relative inline-flex items-center shrink-0 ${s.track} rounded-full
          transition-colors duration-200
          ${checked
            ? 'bg-gradient-to-r from-[#4285F4] to-[#7C3AED] border border-white/25'
            : 'bg-white/[0.10] border border-white/[0.15]'}
          backdrop-blur-md
        `}
      >
        <motion.span
          className={`
            ${s.knob} rounded-full bg-white shadow-[0_1px_4px_rgba(0,0,0,0.2)]
          `}
          initial={false}
          animate={{ x: checked ? s.offset : 3 }}
          transition={spring.snappy}
        />
      </button>
      {label && <span className="text-xs font-medium text-slate-600">{label}</span>}
    </label>
  );
};

export default GlassToggle;
