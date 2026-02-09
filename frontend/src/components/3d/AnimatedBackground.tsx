/**
 * AnimatedBackground - Floating glass orbs and geometric shapes.
 *
 * Renders a set of slowly drifting glass spheres and icosahedrons that
 * create an ambient, luxurious backdrop for the dashboard or landing page.
 * Each shape uses MeshTransmissionMaterial for real glass refraction.
 */

import React, { useRef, useMemo } from 'react';
import { useFrame } from '@react-three/fiber';
import { Float, MeshTransmissionMaterial } from '@react-three/drei';
import * as THREE from 'three';

interface OrbProps {
  position: [number, number, number];
  radius: number;
  speed: number;
  color: string;
  transmission?: number;
  roughness?: number;
}

const GlassOrb: React.FC<OrbProps> = ({
  position,
  radius,
  speed,
  color,
  transmission = 0.9,
  roughness = 0.2,
}) => {
  const ref = useRef<THREE.Mesh>(null!);

  useFrame((state) => {
    if (!ref.current) return;
    const t = state.clock.elapsedTime * speed;
    ref.current.position.y = position[1] + Math.sin(t) * 0.3;
    ref.current.rotation.x = t * 0.15;
    ref.current.rotation.z = t * 0.1;
  });

  return (
    <Float speed={speed * 0.5} rotationIntensity={0.2} floatIntensity={0.3}>
      <mesh ref={ref} position={position}>
        <icosahedronGeometry args={[radius, 1]} />
        <MeshTransmissionMaterial
          color={color}
          transmission={transmission}
          roughness={roughness}
          thickness={radius * 2}
          chromaticAberration={0.06}
          anisotropy={0.15}
          distortion={0.1}
          distortionScale={0.3}
          temporalDistortion={0.03}
          ior={1.45}
          toneMapped={false}
          backside
        />
      </mesh>
    </Float>
  );
};

interface AnimatedBackgroundProps {
  /** Total orb count.  Lower = faster. */
  count?: number;
  /** Visual spread radius. */
  spread?: number;
  /** Overall opacity multiplier via material. */
  intensity?: number;
}

export const AnimatedBackground: React.FC<AnimatedBackgroundProps> = ({
  count = 6,
  spread = 5,
  intensity: _intensity = 1,
}) => {
  const orbs = useMemo(() => {
    const palette = ['#a5b4fc', '#c084fc', '#67e8f9', '#fbbf24', '#f0abfc', '#6ee7b7'];
    return Array.from({ length: count }, (_, i) => ({
      position: [
        (Math.random() - 0.5) * spread * 2,
        (Math.random() - 0.5) * spread * 1.5,
        (Math.random() - 0.5) * spread - 2,
      ] as [number, number, number],
      radius: 0.25 + Math.random() * 0.5,
      speed: 0.3 + Math.random() * 0.5,
      color: palette[i % palette.length],
      transmission: 0.85 + Math.random() * 0.1,
      roughness: 0.1 + Math.random() * 0.3,
    }));
  }, [count, spread]);

  return (
    <group>
      {orbs.map((orb, i) => (
        <GlassOrb key={i} {...orb} />
      ))}
    </group>
  );
};

export default AnimatedBackground;
