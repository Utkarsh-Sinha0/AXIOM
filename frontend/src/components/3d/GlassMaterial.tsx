/**
 * GlassMaterial - Reusable MeshTransmissionMaterial wrapper.
 *
 * Uses @react-three/drei's MeshTransmissionMaterial to create
 * physically-based glass with chromatic aberration, refraction, and
 * adjustable roughness.  Three presets from glass-theme are available.
 */

import React from 'react';
import { MeshTransmissionMaterial } from '@react-three/drei';
import { transmission } from '../../lib/glass-theme';

export type GlassPreset = 'clear' | 'frosted' | 'tinted';

interface GlassMaterialProps {
  preset?: GlassPreset;
  color?: string;
  /** Override any individual transmission param. */
  overrides?: Partial<(typeof transmission)['clear']>;
}

export const GlassMaterial: React.FC<GlassMaterialProps> = ({
  preset = 'frosted',
  color = '#ffffff',
  overrides = {},
}) => {
  const base = transmission[preset];
  const merged = { ...base, ...overrides };

  return (
    <MeshTransmissionMaterial
      color={color}
      transmission={merged.transmission}
      roughness={merged.roughness}
      thickness={merged.thickness}
      chromaticAberration={merged.chromaticAberration}
      anisotropy={merged.anisotropy}
      distortion={merged.distortion}
      distortionScale={merged.distortionScale}
      temporalDistortion={merged.temporalDistortion}
      ior={merged.ior}
      toneMapped={false}
      backside
    />
  );
};

export default GlassMaterial;
