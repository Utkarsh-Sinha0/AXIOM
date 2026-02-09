/**
 * AXIOM Urban V4.0 - Glass Design System Tokens
 *
 * Shared constants for the glassmorphism / React Three Fiber UI.
 * Import this wherever you need consistent colours, blurs, or animation curves.
 */

// ---------------------------------------------------------------------------
// Colour palette
// ---------------------------------------------------------------------------
export const colors = {
  // Core glass surfaces
  glassBg: 'rgba(255, 255, 255, 0.06)',
  glassBgHover: 'rgba(255, 255, 255, 0.10)',
  glassBgActive: 'rgba(255, 255, 255, 0.14)',
  glassBorder: 'rgba(255, 255, 255, 0.12)',
  glassBorderHover: 'rgba(255, 255, 255, 0.22)',

  // Frosted-white panels (dashboard overlay panels)
  panelBg: 'rgba(255, 255, 255, 0.72)',
  panelBgStrong: 'rgba(255, 255, 255, 0.82)',
  panelBorder: 'rgba(255, 255, 255, 0.45)',

  // Accent gradients
  accentBlue: '#4285F4',
  accentPurple: '#7C3AED',
  accentCyan: '#06B6D4',
  accentOrange: '#F59E0B',
  accentGreen: '#10B981',
  accentRed: '#EF4444',

  // Gradient presets (CSS strings)
  gradientPrimary: 'linear-gradient(135deg, #4285F4 0%, #7C3AED 100%)',
  gradientWarm: 'linear-gradient(135deg, #F59E0B 0%, #EF4444 100%)',
  gradientCool: 'linear-gradient(135deg, #06B6D4 0%, #4285F4 100%)',
  gradientGlass: 'linear-gradient(135deg, rgba(255,255,255,0.15) 0%, rgba(255,255,255,0.05) 100%)',

  // Text
  textPrimary: '#0f172a',
  textSecondary: '#475569',
  textMuted: '#94a3b8',
  textOnAccent: '#ffffff',

  // Shadows & glow
  shadowSoft: '0 8px 32px rgba(15, 23, 42, 0.08)',
  shadowMedium: '0 12px 40px rgba(15, 23, 42, 0.12)',
  shadowStrong: '0 20px 60px rgba(15, 23, 42, 0.18)',
  glowBlue: '0 0 30px rgba(66, 133, 244, 0.25)',
  glowPurple: '0 0 30px rgba(124, 58, 237, 0.25)',
} as const;

// ---------------------------------------------------------------------------
// Blur presets
// ---------------------------------------------------------------------------
export const blur = {
  subtle: 'blur(8px)',
  medium: 'blur(20px)',
  heavy: 'blur(40px)',
  ultra: 'blur(80px)',
} as const;

// ---------------------------------------------------------------------------
// MeshTransmissionMaterial presets (for R3F 3D glass panels)
// ---------------------------------------------------------------------------
export const transmission = {
  clear: {
    transmission: 0.95,
    roughness: 0.05,
    thickness: 0.5,
    chromaticAberration: 0.02,
    anisotropy: 0.1,
    distortion: 0.0,
    distortionScale: 0.3,
    temporalDistortion: 0.0,
    ior: 1.5,
  },
  frosted: {
    transmission: 0.85,
    roughness: 0.35,
    thickness: 1.0,
    chromaticAberration: 0.06,
    anisotropy: 0.2,
    distortion: 0.1,
    distortionScale: 0.4,
    temporalDistortion: 0.05,
    ior: 1.4,
  },
  tinted: {
    transmission: 0.75,
    roughness: 0.15,
    thickness: 1.5,
    chromaticAberration: 0.1,
    anisotropy: 0.15,
    distortion: 0.05,
    distortionScale: 0.2,
    temporalDistortion: 0.02,
    ior: 1.6,
  },
} as const;

// ---------------------------------------------------------------------------
// Animation presets (Framer Motion)
// ---------------------------------------------------------------------------
export const spring = {
  snappy: { type: 'spring' as const, stiffness: 300, damping: 26 },
  smooth: { type: 'spring' as const, stiffness: 180, damping: 22 },
  gentle: { type: 'spring' as const, stiffness: 120, damping: 18 },
  bouncy: { type: 'spring' as const, stiffness: 400, damping: 14 },
} as const;

export const duration = {
  fast: 0.15,
  normal: 0.25,
  slow: 0.4,
  verySlow: 0.6,
} as const;

// ---------------------------------------------------------------------------
// Border radius presets
// ---------------------------------------------------------------------------
export const radius = {
  sm: '10px',
  md: '16px',
  lg: '22px',
  xl: '28px',
  full: '9999px',
} as const;

export const glassTheme = {
  colors,
  blur,
  transmission,
  spring,
  duration,
  radius,
} as const;

export default glassTheme;
