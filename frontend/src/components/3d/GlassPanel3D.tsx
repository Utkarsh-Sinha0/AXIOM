/**
 * GlassPanel3D - A 3D glass panel primitive (rounded rectangle mesh).
 *
 * Used for 3D elements in the scene — floating cards, accent decorations, etc.
 * For DOM overlay panels, use the CSS-based GlassCard instead.
 */

import React, { useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import { RoundedBox, MeshTransmissionMaterial } from '@react-three/drei';
import * as THREE from 'three';
import type { GlassPreset } from './GlassMaterial';
import { transmission as presets } from '../../lib/glass-theme';

interface GlassPanel3DProps {
  width?: number;
  height?: number;
  depth?: number;
  borderRadius?: number;
  position?: [number, number, number];
  rotation?: [number, number, number];
  preset?: GlassPreset;
  color?: string;
  /** Subtle auto-rotation on hover / idle. */
  animate?: boolean;
}

export const GlassPanel3D: React.FC<GlassPanel3DProps> = ({
  width = 3,
  height = 2,
  depth = 0.08,
  borderRadius = 0.12,
  position = [0, 0, 0],
  rotation = [0, 0, 0],
  preset = 'frosted',
  color = '#ffffff',
  animate = false,
}) => {
  const ref = useRef<THREE.Mesh>(null!);
  const base = presets[preset];

  useFrame((state) => {
    if (!ref.current || !animate) return;
    const t = state.clock.elapsedTime;
    ref.current.rotation.x = rotation[0] + Math.sin(t * 0.5) * 0.02;
    ref.current.rotation.y = rotation[1] + Math.cos(t * 0.3) * 0.02;
  });

  return (
    <RoundedBox
      ref={ref}
      args={[width, height, depth]}
      radius={borderRadius}
      smoothness={4}
      position={position}
      rotation={rotation as unknown as THREE.Euler}
    >
      <MeshTransmissionMaterial
        color={color}
        transmission={base.transmission}
        roughness={base.roughness}
        thickness={base.thickness}
        chromaticAberration={base.chromaticAberration}
        anisotropy={base.anisotropy}
        distortion={base.distortion}
        distortionScale={base.distortionScale}
        temporalDistortion={base.temporalDistortion}
        ior={base.ior}
        toneMapped={false}
        backside
      />
    </RoundedBox>
  );
};

export default GlassPanel3D;
