/**
 * TrafficElements3D - Elegant glass traffic objects for the landing scene.
 *
 * Each element is a minimal, geometric representation rendered with
 * MeshTransmissionMaterial for a premium glass-sculpture aesthetic.
 * They float and drift slowly to create an ambient, official feel.
 */

import React, { useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import { Float, MeshTransmissionMaterial, RoundedBox } from '@react-three/drei';
import * as THREE from 'three';

/* ------------------------------------------------------------------ */
/*  Shared glass material props                                       */
/* ------------------------------------------------------------------ */
const glassProps = {
  transmission: 0.92,
  roughness: 0.08,
  chromaticAberration: 0.04,
  anisotropy: 0.1,
  distortion: 0.0,
  distortionScale: 0.2,
  temporalDistortion: 0.0,
  ior: 1.5,
  toneMapped: false,
  backside: true,
};

const glass = (
  overrides: Partial<
    (typeof glassProps) & {
      color?: string;
      thickness?: number;
    }
  >,
) => ({
  ...glassProps,
  ...overrides,
});

/* ------------------------------------------------------------------ */
/*  Glass Sedan                                                       */
/* ------------------------------------------------------------------ */
const GlassSedan: React.FC<{
  position: [number, number, number];
  color: string;
  speed: number;
}> = ({ position, color, speed }) => {
  const ref = useRef<THREE.Group>(null!);

  useFrame((state) => {
    if (!ref.current) return;
    const t = state.clock.elapsedTime * speed;
    ref.current.position.y = position[1] + Math.sin(t) * 0.15;
    ref.current.rotation.y = Math.sin(t * 0.4) * 0.08;
  });

  return (
    <Float speed={speed * 0.4} rotationIntensity={0.08} floatIntensity={0.15}>
      <group ref={ref} position={position} scale={0.38}>
        {/* Body */}
        <RoundedBox args={[2.4, 0.7, 1.1]} radius={0.15} smoothness={4} position={[0, 0, 0]}>
          <MeshTransmissionMaterial {...glass({ color, thickness: 0.8 })} />
        </RoundedBox>
        {/* Cabin / roof */}
        <RoundedBox args={[1.4, 0.55, 0.95]} radius={0.18} smoothness={4} position={[0.1, 0.55, 0]}>
          <MeshTransmissionMaterial {...glass({ color, thickness: 0.5, roughness: 0.04 })} />
        </RoundedBox>
        {/* Front wheel */}
        <mesh position={[-0.7, -0.32, 0.55]} rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[0.18, 0.06, 12, 24]} />
          <MeshTransmissionMaterial {...glass({ color: "#94a3b8", thickness: 0.3, roughness: 0.2 })} />
        </mesh>
        {/* Rear wheel */}
        <mesh position={[0.7, -0.32, 0.55]} rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[0.18, 0.06, 12, 24]} />
          <MeshTransmissionMaterial {...glass({ color: "#94a3b8", thickness: 0.3, roughness: 0.2 })} />
        </mesh>
        {/* Headlight accent */}
        <mesh position={[-1.22, 0.05, 0.3]}>
          <sphereGeometry args={[0.08, 12, 12]} />
          <meshStandardMaterial color="#fbbf24" emissive="#fbbf24" emissiveIntensity={0.6} transparent opacity={0.7} />
        </mesh>
        <mesh position={[-1.22, 0.05, -0.3]}>
          <sphereGeometry args={[0.08, 12, 12]} />
          <meshStandardMaterial color="#fbbf24" emissive="#fbbf24" emissiveIntensity={0.6} transparent opacity={0.7} />
        </mesh>
      </group>
    </Float>
  );
};

/* ------------------------------------------------------------------ */
/*  Glass Bus                                                         */
/* ------------------------------------------------------------------ */
const GlassBus: React.FC<{
  position: [number, number, number];
  color: string;
  speed: number;
}> = ({ position, color, speed }) => {
  const ref = useRef<THREE.Group>(null!);

  useFrame((state) => {
    if (!ref.current) return;
    const t = state.clock.elapsedTime * speed;
    ref.current.position.y = position[1] + Math.sin(t + 1) * 0.12;
    ref.current.rotation.y = Math.sin(t * 0.3) * 0.06;
  });

  return (
    <Float speed={speed * 0.35} rotationIntensity={0.06} floatIntensity={0.12}>
      <group ref={ref} position={position} scale={0.3}>
        {/* Body */}
        <RoundedBox args={[3.8, 1.4, 1.2]} radius={0.12} smoothness={4} position={[0, 0, 0]}>
          <MeshTransmissionMaterial {...glass({ color, thickness: 1.2 })} />
        </RoundedBox>
        {/* Windshield band */}
        <RoundedBox args={[0.08, 1.0, 1.05]} radius={0.04} smoothness={2} position={[-1.9, 0.1, 0]}>
          <MeshTransmissionMaterial
            {...glass({
              color: "#e0e7ff",
              thickness: 0.3,
              roughness: 0.02,
              transmission: 0.97,
            })}
          />
        </RoundedBox>
        {/* Window strip */}
        <RoundedBox args={[2.6, 0.45, 0.04]} radius={0.05} smoothness={2} position={[0, 0.35, 0.62]}>
          <MeshTransmissionMaterial
            {...glass({
              color: "#dbeafe",
              thickness: 0.2,
              roughness: 0.03,
              transmission: 0.96,
            })}
          />
        </RoundedBox>
        {/* Front wheel */}
        <mesh position={[-1.3, -0.65, 0.65]} rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[0.22, 0.08, 12, 24]} />
          <MeshTransmissionMaterial {...glass({ color: "#94a3b8", thickness: 0.3, roughness: 0.2 })} />
        </mesh>
        {/* Rear wheel */}
        <mesh position={[1.3, -0.65, 0.65]} rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[0.22, 0.08, 12, 24]} />
          <MeshTransmissionMaterial {...glass({ color: "#94a3b8", thickness: 0.3, roughness: 0.2 })} />
        </mesh>
      </group>
    </Float>
  );
};

/* ------------------------------------------------------------------ */
/*  Glass Traffic Cone                                                */
/* ------------------------------------------------------------------ */
const GlassCone: React.FC<{
  position: [number, number, number];
  speed: number;
}> = ({ position, speed }) => {
  const ref = useRef<THREE.Group>(null!);

  useFrame((state) => {
    if (!ref.current) return;
    const t = state.clock.elapsedTime * speed;
    ref.current.position.y = position[1] + Math.sin(t + 2) * 0.12;
    ref.current.rotation.y = t * 0.2;
  });

  return (
    <Float speed={speed * 0.5} rotationIntensity={0.15} floatIntensity={0.2}>
      <group ref={ref} position={position} scale={0.4}>
        {/* Cone body */}
        <mesh position={[0, 0.45, 0]}>
          <coneGeometry args={[0.35, 1.1, 16]} />
          <MeshTransmissionMaterial {...glass({ color: "#fb923c", thickness: 0.6, roughness: 0.12 })} />
        </mesh>
        {/* Reflective band */}
        <mesh position={[0, 0.4, 0]}>
          <torusGeometry args={[0.28, 0.04, 8, 20]} />
          <meshStandardMaterial color="#ffffff" emissive="#ffffff" emissiveIntensity={0.3} transparent opacity={0.6} />
        </mesh>
        {/* Base */}
        <RoundedBox args={[0.7, 0.1, 0.7]} radius={0.03} smoothness={2} position={[0, -0.1, 0]}>
          <MeshTransmissionMaterial {...glass({ color: "#f97316", thickness: 0.4, roughness: 0.15 })} />
        </RoundedBox>
      </group>
    </Float>
  );
};

/* ------------------------------------------------------------------ */
/*  Glass Traffic Signal                                              */
/* ------------------------------------------------------------------ */
const GlassSignal: React.FC<{
  position: [number, number, number];
  speed: number;
}> = ({ position, speed }) => {
  const ref = useRef<THREE.Group>(null!);

  useFrame((state) => {
    if (!ref.current) return;
    const t = state.clock.elapsedTime * speed;
    ref.current.position.y = position[1] + Math.sin(t + 3) * 0.1;
  });

  return (
    <Float speed={speed * 0.3} rotationIntensity={0.05} floatIntensity={0.12}>
      <group ref={ref} position={position} scale={0.35}>
        {/* Housing */}
        <RoundedBox args={[0.5, 1.5, 0.45]} radius={0.12} smoothness={4} position={[0, 0.8, 0]}>
          <MeshTransmissionMaterial
            {...glass({
              color: "#334155",
              thickness: 1.0,
              roughness: 0.15,
              transmission: 0.8,
            })}
          />
        </RoundedBox>
        {/* Red */}
        <mesh position={[0, 1.28, 0.24]}>
          <sphereGeometry args={[0.13, 16, 16]} />
          <meshStandardMaterial color="#ef4444" emissive="#ef4444" emissiveIntensity={0.8} transparent opacity={0.9} />
        </mesh>
        {/* Amber */}
        <mesh position={[0, 0.9, 0.24]}>
          <sphereGeometry args={[0.13, 16, 16]} />
          <meshStandardMaterial color="#fbbf24" emissive="#fbbf24" emissiveIntensity={0.6} transparent opacity={0.8} />
        </mesh>
        {/* Green */}
        <mesh position={[0, 0.52, 0.24]}>
          <sphereGeometry args={[0.13, 16, 16]} />
          <meshStandardMaterial color="#22c55e" emissive="#22c55e" emissiveIntensity={0.9} transparent opacity={0.9} />
        </mesh>
        {/* Pole */}
        <mesh position={[0, -0.4, 0]}>
          <cylinderGeometry args={[0.06, 0.08, 1.6, 12]} />
          <MeshTransmissionMaterial
            {...glass({
              color: "#64748b",
              thickness: 0.5,
              roughness: 0.2,
              transmission: 0.85,
            })}
          />
        </mesh>
      </group>
    </Float>
  );
};

/* ------------------------------------------------------------------ */
/*  Glass Pedestrian Figure                                           */
/* ------------------------------------------------------------------ */
const GlassPedestrian: React.FC<{
  position: [number, number, number];
  color: string;
  speed: number;
}> = ({ position, color, speed }) => {
  const ref = useRef<THREE.Group>(null!);

  useFrame((state) => {
    if (!ref.current) return;
    const t = state.clock.elapsedTime * speed;
    ref.current.position.y = position[1] + Math.sin(t + 0.5) * 0.12;
    // Subtle walking sway
    ref.current.rotation.z = Math.sin(t * 1.5) * 0.04;
  });

  return (
    <Float speed={speed * 0.4} rotationIntensity={0.08} floatIntensity={0.15}>
      <group ref={ref} position={position} scale={0.32}>
        {/* Head */}
        <mesh position={[0, 1.55, 0]}>
          <sphereGeometry args={[0.22, 16, 16]} />
          <MeshTransmissionMaterial {...glass({ color, thickness: 0.4, roughness: 0.06 })} />
        </mesh>
        {/* Torso */}
        <RoundedBox args={[0.4, 0.75, 0.25]} radius={0.08} smoothness={3} position={[0, 0.9, 0]}>
          <MeshTransmissionMaterial {...glass({ color, thickness: 0.5, roughness: 0.08 })} />
        </RoundedBox>
        {/* Left leg */}
        <RoundedBox args={[0.16, 0.7, 0.16]} radius={0.05} smoothness={2} position={[-0.1, 0.18, 0]} rotation={[0, 0, 0.03]}>
          <MeshTransmissionMaterial {...glass({ color, thickness: 0.3, roughness: 0.1 })} />
        </RoundedBox>
        {/* Right leg */}
        <RoundedBox args={[0.16, 0.7, 0.16]} radius={0.05} smoothness={2} position={[0.1, 0.18, 0]} rotation={[0, 0, -0.03]}>
          <MeshTransmissionMaterial {...glass({ color, thickness: 0.3, roughness: 0.1 })} />
        </RoundedBox>
        {/* Left arm */}
        <RoundedBox args={[0.12, 0.55, 0.12]} radius={0.04} smoothness={2} position={[-0.3, 0.85, 0]} rotation={[0, 0, 0.2]}>
          <MeshTransmissionMaterial {...glass({ color, thickness: 0.25, roughness: 0.1 })} />
        </RoundedBox>
        {/* Right arm */}
        <RoundedBox args={[0.12, 0.55, 0.12]} radius={0.04} smoothness={2} position={[0.3, 0.85, 0]} rotation={[0, 0, -0.2]}>
          <MeshTransmissionMaterial {...glass({ color, thickness: 0.25, roughness: 0.1 })} />
        </RoundedBox>
      </group>
    </Float>
  );
};

/* ------------------------------------------------------------------ */
/*  Glass Road Barrier / Bollard                                      */
/* ------------------------------------------------------------------ */
const GlassBollard: React.FC<{
  position: [number, number, number];
  speed: number;
}> = ({ position, speed }) => {
  const ref = useRef<THREE.Group>(null!);

  useFrame((state) => {
    if (!ref.current) return;
    const t = state.clock.elapsedTime * speed;
    ref.current.position.y = position[1] + Math.sin(t + 4) * 0.1;
    ref.current.rotation.y = t * 0.15;
  });

  return (
    <Float speed={speed * 0.4} rotationIntensity={0.1} floatIntensity={0.15}>
      <group ref={ref} position={position} scale={0.38}>
        {/* Post */}
        <mesh position={[0, 0.5, 0]}>
          <cylinderGeometry args={[0.12, 0.15, 1.1, 16]} />
          <MeshTransmissionMaterial {...glass({ color: "#94a3b8", thickness: 0.5, roughness: 0.12 })} />
        </mesh>
        {/* Reflective band top */}
        <mesh position={[0, 0.85, 0]}>
          <torusGeometry args={[0.13, 0.035, 8, 20]} />
          <meshStandardMaterial color="#fbbf24" emissive="#fbbf24" emissiveIntensity={0.4} transparent opacity={0.7} />
        </mesh>
        {/* Reflective band bottom */}
        <mesh position={[0, 0.55, 0]}>
          <torusGeometry args={[0.13, 0.035, 8, 20]} />
          <meshStandardMaterial color="#fbbf24" emissive="#fbbf24" emissiveIntensity={0.4} transparent opacity={0.7} />
        </mesh>
        {/* Base */}
        <mesh position={[0, -0.05, 0]}>
          <cylinderGeometry args={[0.22, 0.22, 0.08, 16]} />
          <MeshTransmissionMaterial {...glass({ color: "#64748b", thickness: 0.3, roughness: 0.15 })} />
        </mesh>
      </group>
    </Float>
  );
};

/* ------------------------------------------------------------------ */
/*  Composed Traffic Scene                                            */
/* ------------------------------------------------------------------ */
export interface TrafficElements3DProps {
  /** Spread factor for element placement. */
  spread?: number;
}

export const TrafficElements3D: React.FC<TrafficElements3DProps> = ({
  spread = 5,
}) => {
  return (
    <group>
      {/* Sedan - front left */}
      <GlassSedan position={[-spread * 0.7, 0.8, -1.5]} color="#a5b4fc" speed={0.35} />

      {/* Bus - back right */}
      <GlassBus position={[spread * 0.65, -0.5, -3]} color="#93c5fd" speed={0.28} />

      {/* Second sedan - far right */}
      <GlassSedan position={[spread * 0.85, 1.2, -2.5]} color="#c4b5fd" speed={0.32} />

      {/* Traffic signal - left of center */}
      <GlassSignal position={[-spread * 0.35, -0.9, -1]} speed={0.3} />

      {/* Traffic cone - right of center */}
      <GlassCone position={[spread * 0.3, 1.6, -2]} speed={0.4} />

      {/* Second cone - far left low */}
      <GlassCone position={[-spread * 0.9, -1.3, -2.5]} speed={0.35} />

      {/* Pedestrian - center right */}
      <GlassPedestrian position={[spread * 0.45, 0.3, -1.5]} color="#c084fc" speed={0.33} />

      {/* Second pedestrian - left */}
      <GlassPedestrian position={[-spread * 0.55, 1.4, -2.8]} color="#a78bfa" speed={0.3} />

      {/* Bollard - bottom center */}
      <GlassBollard position={[0.2, -1.5, -1.8]} speed={0.36} />

      {/* Bollard - top right */}
      <GlassBollard position={[spread * 0.5, 1.8, -3.5]} speed={0.3} />
    </group>
  );
};

export default TrafficElements3D;
