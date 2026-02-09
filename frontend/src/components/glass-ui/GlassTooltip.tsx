/**
 * GlassTooltip - Hover tooltip with glass styling.
 */

import React, { useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';

interface GlassTooltipProps {
  content: React.ReactNode;
  children: React.ReactNode;
  position?: 'top' | 'bottom';
  className?: string;
}

export const GlassTooltip: React.FC<GlassTooltipProps> = ({
  content,
  children,
  position = 'top',
  className = '',
}) => {
  const [visible, setVisible] = useState(false);

  const posClass = position === 'top'
    ? 'bottom-full mb-2 left-1/2 -translate-x-1/2'
    : 'top-full mt-2 left-1/2 -translate-x-1/2';

  return (
    <span
      className={`relative inline-flex ${className}`}
      onMouseEnter={() => setVisible(true)}
      onMouseLeave={() => setVisible(false)}
    >
      {children}
      <AnimatePresence>
        {visible && (
          <motion.div
            className={`
              absolute ${posClass} z-50 whitespace-nowrap
              px-3 py-1.5 rounded-xl text-xs font-medium text-slate-700
              bg-white/[0.75] backdrop-blur-[30px] border border-white/[0.25]
              shadow-[0_6px_20px_rgba(15,23,42,0.10)]
              pointer-events-none
            `}
            initial={{ opacity: 0, y: position === 'top' ? 4 : -4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: position === 'top' ? 4 : -4 }}
            transition={{ duration: 0.15 }}
          >
            {content}
          </motion.div>
        )}
      </AnimatePresence>
    </span>
  );
};

export default GlassTooltip;
