/**
 * GlassCard - Frosted-glass card container with border glow.
 *
 * The primary surface for dashboard panels, feature cards, and any
 * content block that needs the glass aesthetic.
 */

import React from 'react';
import { motion, type HTMLMotionProps } from 'framer-motion';
import { spring } from '../../lib/glass-theme';

type Variant = 'default' | 'strong' | 'subtle' | 'accent';

interface GlassCardProps extends HTMLMotionProps<'div'> {
  variant?: Variant;
  /** Adds a coloured top-border glow line. */
  glow?: boolean;
  /** Glow colour (CSS). */
  glowColor?: string;
  padding?: string;
  children: React.ReactNode;
}

const variantStyles: Record<Variant, string> = {
  default:
    'bg-white/[0.06] border border-white/[0.12] shadow-[0_8px_32px_rgba(15,23,42,0.08)] backdrop-blur-[40px] backdrop-saturate-[140%]',
  strong:
    'bg-white/[0.72] border border-white/[0.45] shadow-[0_12px_40px_rgba(15,23,42,0.12)] backdrop-blur-[80px] backdrop-saturate-[160%]',
  subtle:
    'bg-white/[0.04] border border-white/[0.08] shadow-[0_4px_16px_rgba(15,23,42,0.04)] backdrop-blur-[20px] backdrop-saturate-[120%]',
  accent:
    'bg-gradient-to-br from-white/[0.10] to-white/[0.04] border border-white/[0.15] shadow-[0_12px_40px_rgba(66,133,244,0.10)] backdrop-blur-[40px] backdrop-saturate-[140%]',
};

export const GlassCard: React.FC<GlassCardProps> = ({
  variant = 'default',
  glow = false,
  glowColor = '#4285F4',
  padding = 'p-5',
  children,
  className = '',
  ...motionProps
}) => {
  return (
    <motion.div
      className={`rounded-2xl overflow-hidden ${variantStyles[variant]} ${padding} ${className}`}
      whileHover={{ scale: 1.005, boxShadow: '0 16px 48px rgba(15,23,42,0.14)' }}
      transition={spring.smooth}
      {...motionProps}
    >
      {glow && (
        <div
          className="absolute top-0 left-4 right-4 h-[2px] rounded-full opacity-60"
          style={{ background: glowColor }}
        />
      )}
      {children}
    </motion.div>
  );
};

export default GlassCard;
