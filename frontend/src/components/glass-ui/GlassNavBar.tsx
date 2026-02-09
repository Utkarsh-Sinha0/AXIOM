/**
 * GlassNavBar - Top navigation bar with transmission glass effect.
 */

import React from 'react';
import { motion } from 'framer-motion';

interface GlassNavBarProps {
  children: React.ReactNode;
  className?: string;
}

export const GlassNavBar: React.FC<GlassNavBarProps> = ({
  children,
  className = '',
}) => {
  return (
    <motion.nav
      className={`
        fixed top-0 inset-x-0 z-50 h-14
        flex items-center justify-between px-5
        bg-white/[0.55] backdrop-blur-[60px] backdrop-saturate-[160%]
        border-b border-white/[0.30]
        shadow-[0_4px_20px_rgba(15,23,42,0.05)]
        ${className}
      `}
      initial={{ y: -60, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ type: 'spring', stiffness: 200, damping: 24, delay: 0.1 }}
    >
      {children}
    </motion.nav>
  );
};

export default GlassNavBar;
