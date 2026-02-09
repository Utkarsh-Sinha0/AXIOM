import React from 'react';
import { motion } from 'framer-motion';
import { AnalysisControlPanel } from './AnalysisControlPanel';
import { ReportPanel } from './ReportPanel';
import { ThinkingPanel } from './ThinkingPanel';
import { MapControls } from './MapControls';
import { MapSearchBar } from './MapSearchBar';
import { useCorridorStore } from '../../stores/useCorridorStore';
import { AxiomIcon } from '../brand';
import { Activity } from 'lucide-react';
import { GlassPill } from '../glass-ui';

interface DashboardShellProps {
  launching?: boolean;
  liveAnalysisActive?: boolean;
  onToggleLiveAnalysis?: () => void;
}

export const DashboardShell: React.FC<DashboardShellProps> = ({
  launching = false,
  liveAnalysisActive = true,
  onToggleLiveAnalysis,
}) => {
  const { analysisStatus } = useCorridorStore();
  const [analysisPulse, setAnalysisPulse] = React.useState(0);
  const [leftPanelCollapsed, setLeftPanelCollapsed] = React.useState(false);
  const [rightPanelCollapsed, setRightPanelCollapsed] = React.useState(false);
  const prevStatus = React.useRef(analysisStatus);

  React.useEffect(() => {
    if (prevStatus.current !== 'running' && analysisStatus === 'running') {
      setAnalysisPulse((count) => count + 1);
    }
    prevStatus.current = analysisStatus;
  }, [analysisStatus]);

  const statusLabel = {
    idle: 'READY',
    running: 'ANALYZING',
    completed: 'READY',
    failed: 'FAILED',
  }[analysisStatus];

  const launchDelay = launching ? 1.8 : 0;
  const baseTransition = { type: 'spring' as const, stiffness: 160, damping: 20, delay: launchDelay };

  const getOffset = (direction: 'left' | 'right' | 'bottom' | 'top' | 'center') => {
    switch (direction) {
      case 'left':
        return { x: -80, y: 18 };
      case 'right':
        return { x: 80, y: 18 };
      case 'bottom':
        return { x: 0, y: 50 };
      case 'top':
        return { x: 0, y: -30 };
      default:
        return { x: 0, y: 0 };
    }
  };

  const buildInitial = (direction: 'left' | 'right' | 'bottom' | 'top' | 'center') => {
    if (!launching) return false;
    const { x, y } = getOffset(direction);
    return {
      opacity: 0,
      x,
      y,
      rotateX: -24,
      scale: 0.94,
      filter: 'blur(10px)',
    };
  };

  const buildAnimate = (
    direction: 'left' | 'right' | 'bottom' | 'top' | 'center',
    allowPulse = false,
  ) => {
    const base = {
      opacity: 1,
      x: 0,
      y: 0,
      rotateX: 0,
      scale: 1,
      filter: 'blur(0px)',
      transition: baseTransition,
    };

    if (!allowPulse || analysisPulse === 0) return base;

    const { x, y } = getOffset(direction);
    return {
      ...base,
      x: [x * 0.5, 0],
      y: [y * 0.5, 0],
      rotateX: [10, 0],
      scale: [0.98, 1],
      opacity: [0.6, 1],
      filter: ['blur(6px)', 'blur(0px)'],
      transition: { type: 'spring' as const, stiffness: 180, damping: 18 },
    };
  };

  const interactiveClass = launching ? 'pointer-events-none' : 'pointer-events-auto';

  return (
    <div className="absolute inset-0 z-20 pointer-events-none">
      {/* Top Navigation Bar - Spread Layout */}
      <motion.header
        className={`${interactiveClass} absolute left-3 right-3 top-3 flex items-center justify-between gap-4`}
        style={{ transformStyle: 'preserve-3d' }}
        initial={buildInitial('top')}
        animate={buildAnimate('top')}
      >
        {/* Left: Axiom Urban + Status */}
        <div className="surface-panel px-3 py-2 flex items-center gap-3 shrink-0">
          <AxiomIcon className="w-7 h-7" />
          <span className="text-sm font-display font-semibold">Axiom Urban</span>
          <GlassPill
            variant={
              analysisStatus === 'running' ? 'info'
                : analysisStatus === 'failed' ? 'danger'
                : 'success'
            }
          >
            {statusLabel}
          </GlassPill>
        </div>

        {/* Center: Search Bar */}
        <MapSearchBar compact className="flex-1 max-w-xl" />

        {/* Right: Controls - Live Analysis + Map Style + 2D/3D */}
        <div className="flex items-center gap-2">
          {/* Live Analysis Toggle */}
          <div className="surface-panel px-3 py-1.5 flex items-center gap-2">
            <span className="text-[10px] font-medium text-slate-600 uppercase tracking-wide">Live</span>
            <button
              onClick={onToggleLiveAnalysis}
              className={`toggle-compact ${liveAnalysisActive ? 'active' : ''}`}
              aria-label={liveAnalysisActive ? 'Disable live analysis' : 'Enable live analysis'}
            >
              <motion.div
                className="toggle-compact-thumb flex items-center justify-center"
                animate={{ x: liveAnalysisActive ? 16 : 0 }}
                transition={{ type: 'spring', stiffness: 500, damping: 30 }}
              >
                {liveAnalysisActive && <Activity size={9} className="text-green-600" />}
              </motion.div>
            </button>
          </div>

          {/* Map Controls (Satellite/Light 3D + 2D/3D) */}
          <MapControls compact />
        </div>
      </motion.header>

      {/* Left Panel - Scenario Input (Collapsible) */}
      <motion.div
        className={`${interactiveClass} absolute left-3 top-[68px] bottom-3 panel-width panel-collapsible ${leftPanelCollapsed ? 'panel-collapsed' : ''}`}
        style={{ transformStyle: 'preserve-3d' }}
        initial={buildInitial('left')}
        animate={buildAnimate('left', true)}
      >
        <div className="relative h-full">
          <AnalysisControlPanel collapsed={leftPanelCollapsed} />
          {/* Collapse Arrow */}
          <button
            onClick={() => setLeftPanelCollapsed(!leftPanelCollapsed)}
            className="panel-collapse-arrow panel-collapse-arrow-left"
            aria-label={leftPanelCollapsed ? 'Expand panel' : 'Collapse panel'}
          >
            {leftPanelCollapsed ? (
              <svg className="w-3 h-3 text-slate-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
              </svg>
            ) : (
              <svg className="w-3 h-3 text-slate-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
              </svg>
            )}
          </button>
        </div>
      </motion.div>

      {/* Right Panel - Engineering Summary (Collapsible) */}
      <motion.div
        className={`${interactiveClass} absolute right-3 top-[68px] bottom-3 panel-width panel-collapsible ${rightPanelCollapsed ? 'panel-collapsed' : ''}`}
        style={{ transformStyle: 'preserve-3d' }}
        initial={buildInitial('right')}
        animate={buildAnimate('right', true)}
      >
        <div className="relative h-full">
          <ReportPanel collapsed={rightPanelCollapsed} />
          {/* Collapse Arrow */}
          <button
            onClick={() => setRightPanelCollapsed(!rightPanelCollapsed)}
            className="panel-collapse-arrow panel-collapse-arrow-right"
            aria-label={rightPanelCollapsed ? 'Expand panel' : 'Collapse panel'}
          >
            {rightPanelCollapsed ? (
              <svg className="w-3 h-3 text-slate-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
              </svg>
            ) : (
              <svg className="w-3 h-3 text-slate-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
              </svg>
            )}
          </button>
        </div>
      </motion.div>

      {/* Bottom Panel - Gemini Thinking */}
      <motion.div
        className={`${interactiveClass} absolute left-1/2 bottom-3 -translate-x-1/2`}
        style={{ transformStyle: 'preserve-3d' }}
        initial={buildInitial('bottom')}
        animate={buildAnimate('bottom', true)}
      >
        <ThinkingPanel />
      </motion.div>
    </div>
  );
};
