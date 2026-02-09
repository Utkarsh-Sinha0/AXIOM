/**
 * GlassScene - Shared React Three Fiber canvas wrapper.
 *
 * Provides consistent environment lighting, camera defaults, and optional
 * post-processing (bloom + depth-of-field).  Wrap your 3D content with
 * <GlassScene> to get the standard AXIOM glass-world look.
 */

import React, { Suspense } from 'react';
import { Canvas } from '@react-three/fiber';
import { Environment, Preload } from '@react-three/drei';
import { EffectComposer, Bloom } from '@react-three/postprocessing';

interface GlassSceneProps {
  children: React.ReactNode;
  /** Enable post-processing (bloom).  Disable on dashboard for perf. */
  postProcessing?: boolean;
  /** Device-pixel-ratio override.  Lower = faster background renders. */
  dpr?: number;
  /** CSS class forwarded to the wrapper div. */
  className?: string;
  /** Pointer-events on the canvas.  'none' lets clicks pass through. */
  pointerEvents?: 'auto' | 'none';
  /** R3F frameloop strategy.  'demand' only re-renders when needed. */
  frameloop?: 'always' | 'demand' | 'never';
  style?: React.CSSProperties;
}

export const GlassScene: React.FC<GlassSceneProps> = ({
  children,
  postProcessing = false,
  dpr = 1,
  className = '',
  pointerEvents = 'none',
  frameloop = 'always',
  style,
}) => {
  return (
    <div
      className={`absolute inset-0 ${className}`}
      style={{ pointerEvents, ...style }}
    >
      <Canvas
        dpr={dpr}
        frameloop={frameloop}
        camera={{ position: [0, 0, 8], fov: 45 }}
        gl={{ antialias: true, alpha: true }}
        style={{ background: 'transparent' }}
      >
        <Suspense fallback={null}>
          {/* Soft ambient + directional for glass refractions */}
          <ambientLight intensity={0.6} />
          <directionalLight position={[5, 8, 5]} intensity={0.8} />
          <directionalLight position={[-3, 4, -4]} intensity={0.3} color="#a5b4fc" />

          {/* HDRI environment for reflections */}
          <Environment preset="city" environmentIntensity={0.4} />

          {children}

          {postProcessing && (
            <EffectComposer>
              <Bloom
                luminanceThreshold={0.8}
                luminanceSmoothing={0.6}
                intensity={0.4}
                mipmapBlur
              />
            </EffectComposer>
          )}

          <Preload all />
        </Suspense>
      </Canvas>
    </div>
  );
};

export default GlassScene;
