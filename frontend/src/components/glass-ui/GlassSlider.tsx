/**
 * GlassSlider - Custom range slider with glass track and glowing thumb.
 */

import React from 'react';
import { motion } from 'framer-motion';

interface GlassSliderProps {
  value: number;
  min?: number;
  max?: number;
  step?: number;
  onChange: (value: number) => void;
  label?: string;
  unit?: string;
  className?: string;
}

export const GlassSlider: React.FC<GlassSliderProps> = ({
  value,
  min = 0,
  max = 100,
  step = 1,
  onChange,
  label,
  unit = '',
  className = '',
}) => {
  const pct = ((value - min) / (max - min)) * 100;

  return (
    <div className={`space-y-1.5 ${className}`}>
      {label && (
        <div className="flex items-center justify-between text-xs">
          <span className="text-slate-500 font-medium">{label}</span>
          <span className="text-slate-700 font-semibold tabular-nums">
            {value}{unit}
          </span>
        </div>
      )}
      <div className="relative h-7 flex items-center">
        {/* Track background */}
        <div className="absolute inset-x-0 h-2 rounded-full bg-white/[0.10] border border-white/[0.12] backdrop-blur-sm overflow-hidden">
          {/* Filled portion */}
          <motion.div
            className="h-full rounded-full bg-gradient-to-r from-[#4285F4] to-[#7C3AED]"
            initial={false}
            animate={{ width: `${pct}%` }}
            transition={{ type: 'spring', stiffness: 300, damping: 30 }}
          />
        </div>
        {/* Native range input (invisible, on top for accessibility) */}
        <input
          type="range"
          min={min}
          max={max}
          step={step}
          value={value}
          onChange={(e) => onChange(Number(e.target.value))}
          className="absolute inset-x-0 w-full h-7 opacity-0 cursor-pointer z-10"
        />
        {/* Custom thumb */}
        <motion.div
          className="absolute top-1/2 -translate-y-1/2 h-5 w-5 rounded-full bg-white border-2 border-[#4285F4] shadow-[0_0_12px_rgba(66,133,244,0.35)] pointer-events-none"
          initial={false}
          animate={{ left: `calc(${pct}% - 10px)` }}
          transition={{ type: 'spring', stiffness: 300, damping: 30 }}
        />
      </div>
    </div>
  );
};

export default GlassSlider;
