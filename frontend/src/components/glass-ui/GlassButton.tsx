/**
 * GlassButton - Rounded 3D-effect button with hover depth animation.
 */

import React from 'react';
import { motion, type HTMLMotionProps } from 'framer-motion';
import { spring } from '../../lib/glass-theme';

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger';

interface GlassButtonProps extends Omit<HTMLMotionProps<'button'>, 'children'> {
  variant?: Variant;
  size?: 'sm' | 'md' | 'lg';
  icon?: React.ReactNode;
  children: React.ReactNode;
  loading?: boolean;
}

const variantClasses: Record<Variant, string> = {
  primary:
    'bg-gradient-to-r from-[#4285F4] to-[#7C3AED] text-white border border-white/20 shadow-[0_4px_16px_rgba(66,133,244,0.30)]',
  secondary:
    'bg-white/[0.08] text-slate-200 border border-white/[0.15] shadow-[0_4px_16px_rgba(15,23,42,0.06)] backdrop-blur-[20px]',
  ghost:
    'bg-transparent text-slate-300 border border-transparent hover:border-white/[0.12] hover:bg-white/[0.05]',
  danger:
    'bg-gradient-to-r from-[#EF4444] to-[#DC2626] text-white border border-white/20 shadow-[0_4px_16px_rgba(239,68,68,0.25)]',
};

const sizeClasses: Record<'sm' | 'md' | 'lg', string> = {
  sm: 'px-3 py-1.5 text-xs rounded-xl gap-1.5',
  md: 'px-5 py-2.5 text-sm rounded-2xl gap-2',
  lg: 'px-7 py-3.5 text-base rounded-2xl gap-2.5',
};

export const GlassButton: React.FC<GlassButtonProps> = ({
  variant = 'primary',
  size = 'md',
  icon,
  children,
  loading = false,
  disabled,
  className = '',
  ...rest
}) => {
  return (
    <motion.button
      className={`
        inline-flex items-center justify-center font-semibold
        transition-colors cursor-pointer select-none
        ${variantClasses[variant]}
        ${sizeClasses[size]}
        ${disabled || loading ? 'opacity-60 pointer-events-none' : ''}
        ${className}
      `}
      whileHover={!disabled ? { scale: 1.03, y: -1 } : undefined}
      whileTap={!disabled ? { scale: 0.97, y: 0 } : undefined}
      transition={spring.snappy}
      disabled={disabled || loading}
      {...rest}
    >
      {loading ? (
        <span className="h-4 w-4 border-2 border-white/40 border-t-white rounded-full animate-spin" />
      ) : (
        icon
      )}
      {children}
    </motion.button>
  );
};

export default GlassButton;
