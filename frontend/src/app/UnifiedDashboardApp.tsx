import React, { lazy, Suspense } from 'react';
import { DashboardShell } from '../components/dashboard/DashboardShell';
import { MapLayout } from '../components/MapLayout';
import { LaunchOverlay } from '../components/landing/LaunchOverlay';
import { HeroLanding } from '../components/landing/HeroLanding';
import { useAnalysisJobSync } from '../hooks/useAnalysisJobSync';

// Lazy-load the R3F background so it doesn't block dashboard paint.
const GlassScene = lazy(() => import('../components/3d/GlassScene'));
const AnimatedBackground = lazy(() => import('../components/3d/AnimatedBackground'));

const PHASE_STORAGE_KEY = 'axiom_phase';

type AppPhase = 'landing' | 'dashboard';

const resolvePhaseFromPath = (): AppPhase => {
  const path = window.location.pathname;
  if (path === '/301') {
    window.history.replaceState({}, '', '/dashboard');
    return 'dashboard';
  }
  if (path === '/dashboard') {
    return 'dashboard';
  }
  return 'landing';
};

export const UnifiedDashboardApp: React.FC = () => {
  useAnalysisJobSync();

  const [phase, setPhase] = React.useState<AppPhase>(() => resolvePhaseFromPath());
  const [launching, setLaunching] = React.useState(false);
  const [liveAnalysisActive, setLiveAnalysisActive] = React.useState(true);
  const handleLaunchComplete = React.useCallback(() => {
    setLaunching(false);
  }, []);

  React.useEffect(() => {
    const handlePopState = () => setPhase(resolvePhaseFromPath());
    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, []);

  const handleLaunch = () => {
    window.history.pushState({}, '', '/dashboard');
    setPhase('dashboard');
    setLaunching(true);
    window.localStorage.setItem(PHASE_STORAGE_KEY, 'dashboard');
  };

  // ---- Landing page -------------------------------------------------------
  if (phase === 'landing') {
    return (
      <div className="relative h-dvh w-screen overflow-hidden">
        <HeroLanding onLaunch={handleLaunch} />
      </div>
    );
  }

  // ---- Dashboard ----------------------------------------------------------
  return (
    <div className="h-dvh w-screen overflow-hidden bg-background text-text_main font-sans">
      <main className="relative h-dvh w-screen overflow-hidden">
        {/* Ambient 3D glass-orb background (behind map, low DPR) */}
        <Suspense fallback={null}>
          <GlassScene
            dpr={0.5}
            className="z-0"
            pointerEvents="none"
            frameloop="demand"
          >
            <AnimatedBackground count={4} spread={8} />
          </GlassScene>
        </Suspense>

        <MapLayout />

        <DashboardShell
          launching={launching}
          liveAnalysisActive={liveAnalysisActive}
          onToggleLiveAnalysis={() => setLiveAnalysisActive((prev) => !prev)}
        />

        {launching && (
          <LaunchOverlay
            vehicle="car"
            onComplete={handleLaunchComplete}
          />
        )}
      </main>
    </div>
  );
};
