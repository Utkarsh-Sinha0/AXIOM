import React from 'react';
import { motion } from 'framer-motion';
import { VehicleWireframe } from '../shared/VehicleWireframe';
import type { VehicleType } from '../shared/VehicleWireframe';

interface LaunchOverlayProps {
  vehicle: VehicleType;
  onComplete: () => void;
}

const TOTAL_DURATION_MS = 2400;

const iconStroke = {
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.6,
  strokeLinecap: 'round' as const,
  strokeLinejoin: 'round' as const,
};

const TukTukIcon: React.FC<{ className?: string }> = ({ className }) => (
  <svg viewBox="0 0 120 60" className={className}>
    <rect x="16" y="26" width="48" height="18" rx="4" {...iconStroke} />
    <rect x="64" y="22" width="32" height="22" rx="4" {...iconStroke} />
    <path d="M64 22 L58 14 L30 14 L22 22" {...iconStroke} />
    <circle cx="32" cy="48" r="6" {...iconStroke} />
    <circle cx="58" cy="48" r="6" {...iconStroke} />
    <circle cx="88" cy="48" r="6" {...iconStroke} />
  </svg>
);

const ConeIcon: React.FC<{ className?: string }> = ({ className }) => (
  <svg viewBox="0 0 60 60" className={className}>
    <path d="M30 10 L48 50 L12 50 Z" {...iconStroke} />
    <path d="M22 32 L38 32" {...iconStroke} />
  </svg>
);

const SignalIcon: React.FC<{ className?: string }> = ({ className }) => (
  <svg viewBox="0 0 60 80" className={className}>
    <rect x="18" y="10" width="24" height="46" rx="6" {...iconStroke} />
    <circle cx="30" cy="22" r="5" {...iconStroke} />
    <circle cx="30" cy="34" r="5" {...iconStroke} />
    <circle cx="30" cy="46" r="5" {...iconStroke} />
    <path d="M30 56 L30 72" {...iconStroke} />
  </svg>
);

const PedestrianIcon: React.FC<{ className?: string }> = ({ className }) => (
  <svg viewBox="0 0 60 80" className={className}>
    <circle cx="30" cy="14" r="6" {...iconStroke} />
    <path d="M30 20 L30 44" {...iconStroke} />
    <path d="M30 30 L18 40" {...iconStroke} />
    <path d="M30 30 L42 40" {...iconStroke} />
    <path d="M30 44 L20 66" {...iconStroke} />
    <path d="M30 44 L40 66" {...iconStroke} />
  </svg>
);

const ChildIcon: React.FC<{ className?: string }> = ({ className }) => (
  <svg viewBox="0 0 60 80" className={className}>
    <circle cx="30" cy="16" r="5" {...iconStroke} />
    <path d="M30 21 L30 40" {...iconStroke} />
    <path d="M30 28 L20 36" {...iconStroke} />
    <path d="M30 28 L40 36" {...iconStroke} />
    <path d="M30 40 L22 58" {...iconStroke} />
    <path d="M30 40 L38 58" {...iconStroke} />
  </svg>
);

interface RoadItemProps {
  delay: number;
  lane: number;
  children: React.ReactNode;
}

const RoadItem: React.FC<RoadItemProps> = ({ delay, lane, children }) => (
  <motion.div
    className="absolute left-1/2 top-4 text-slate-700/80"
    style={{ translateX: '-50%', x: lane * 46 }}
    initial={{ y: 10, opacity: 0, scale: 0.6 }}
    animate={{ y: 360, opacity: [0, 1, 1, 0], scale: [0.6, 0.9, 1.1, 1.35] }}
    transition={{ duration: 1.8, delay, ease: [0.2, 0.7, 0.3, 1] }}
  >
    {children}
  </motion.div>
);

export const LaunchOverlay: React.FC<LaunchOverlayProps> = ({ vehicle, onComplete }) => {
  const onCompleteRef = React.useRef(onComplete);

  React.useEffect(() => {
    onCompleteRef.current = onComplete;
  }, [onComplete]);

  React.useEffect(() => {
    // Run exactly once. Parent components may re-render frequently (e.g. Zustand store subscriptions)
    // and re-create callback props; we should not reset the launch timer in those cases.
    const timer = window.setTimeout(() => onCompleteRef.current(), TOTAL_DURATION_MS);
    return () => window.clearTimeout(timer);
  }, []);

  const roadSegments = [
    { id: 'fold-1', height: 130, delay: 0.15 },
    { id: 'fold-2', height: 150, delay: 0.3 },
    { id: 'fold-3', height: 190, delay: 0.45 },
  ];

  let topOffset = 0;

  const totalSeconds = TOTAL_DURATION_MS / 1000;

  return (
    <motion.div
      className="absolute inset-0 z-40 flex items-center justify-center"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.25 }}
    >
      <motion.div
        className="absolute inset-0"
        animate={{ opacity: [1, 1, 0.45, 0] }}
        transition={{ duration: totalSeconds, times: [0, 0.7, 0.9, 1], ease: [0.22, 0.7, 0.2, 1] }}
      >
        <div className="absolute inset-0 bg-[#dfe6ee]" />
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_30%_20%,rgba(255,255,255,0.85),transparent_60%)]" />
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_70%_10%,rgba(255,255,255,0.6),transparent_55%)]" />
        <div className="absolute inset-0 network-background opacity-35" />
        <div className="absolute inset-0 network-lines opacity-25" />
      </motion.div>

      <motion.div
        className="absolute inset-0 flex items-center justify-center"
        animate={{ scale: [1, 1, 1.12], y: [0, 0, -40] }}
        transition={{ duration: totalSeconds, times: [0, 0.75, 1], ease: [0.22, 0.7, 0.2, 1] }}
      >
        <div className="absolute left-1/2 top-8 h-[520px] w-[520px] -translate-x-1/2 rounded-full border border-white/60 bg-white/20 backdrop-blur-2xl shadow-[0_30px_80px_rgba(15,23,42,0.2)]" />

        <div className="relative w-[600px] max-w-[92vw] h-[720px]">
          <div className="absolute left-1/2 top-6 -translate-x-1/2 text-center">
            <div className="text-xs uppercase tracking-[0.35em] text-white/70 font-mono">Axiom Launch</div>
            <div className="mt-2 flex items-center justify-center text-4xl md:text-5xl font-display font-semibold text-white/85">
              <span>A</span>
              <span>X</span>
              <motion.span
                className="mx-1"
                initial={{ x: 0 }}
                animate={{ x: -12 }}
                transition={{ delay: 0.2, type: 'spring', stiffness: 180, damping: 18 }}
              >
                I
              </motion.span>
              <motion.span
                className="mx-1"
                initial={{ x: 0 }}
                animate={{ x: 12 }}
                transition={{ delay: 0.2, type: 'spring', stiffness: 180, damping: 18 }}
              >
                O
              </motion.span>
              <span>M</span>
            </div>
          </div>

          <motion.div
            className="absolute left-1/2 top-[130px] -translate-x-1/2"
            initial={{ y: -20, rotateX: 72 }}
            animate={{ y: 0, rotateX: 56 }}
            transition={{ type: 'spring', stiffness: 120, damping: 18 }}
            style={{ transformStyle: 'preserve-3d' }}
          >
            <motion.div
              className="relative w-[260px] h-[520px]"
              style={{ transformStyle: 'preserve-3d' }}
              animate={{ scale: [1, 1, 1.35], opacity: [1, 1, 0] }}
              transition={{ duration: totalSeconds, times: [0, 0.75, 1], ease: [0.22, 0.7, 0.2, 1] }}
            >
              {roadSegments.map((segment) => {
                const currentTop = topOffset;
                topOffset += segment.height - 12;
                return (
                  <motion.div
                    key={segment.id}
                    className="paper-road absolute left-0 w-full rounded-[22px]"
                    style={{ height: segment.height, top: currentTop, transformOrigin: 'top', transformStyle: 'preserve-3d' }}
                    initial={{ rotateX: -92, opacity: 0 }}
                    animate={{ rotateX: 0, opacity: 1 }}
                    transition={{ delay: segment.delay, type: 'spring', stiffness: 160, damping: 20 }}
                  >
                    <div className="road-centerline absolute left-1/2 top-2 h-[calc(100%-16px)] w-[6px] -translate-x-1/2 opacity-70" />
                    <div className="absolute inset-3 rounded-[18px] border border-white/60" />
                  </motion.div>
                );
              })}

              <div className="absolute inset-0 pointer-events-none">
                <RoadItem delay={0.55} lane={0}>
                  <VehicleWireframe type={vehicle} className="w-16 h-8" />
                </RoadItem>
                <RoadItem delay={0.7} lane={-1}>
                  <VehicleWireframe type="bike" className="w-14 h-8" />
                </RoadItem>
                <RoadItem delay={0.85} lane={1}>
                  <TukTukIcon className="w-16 h-8" />
                </RoadItem>
                <RoadItem delay={0.95} lane={-1}>
                  <VehicleWireframe type="car" className="w-16 h-8" />
                </RoadItem>
                <RoadItem delay={1.05} lane={1}>
                  <VehicleWireframe type="bus" className="w-20 h-10" />
                </RoadItem>
                <RoadItem delay={1.15} lane={-2}>
                  <ConeIcon className="w-10 h-10" />
                </RoadItem>
                <RoadItem delay={1.25} lane={2}>
                  <SignalIcon className="w-10 h-12" />
                </RoadItem>
                <RoadItem delay={1.35} lane={-2}>
                  <PedestrianIcon className="w-10 h-12" />
                </RoadItem>
                <RoadItem delay={1.45} lane={2}>
                  <ChildIcon className="w-8 h-10" />
                </RoadItem>
              </div>
            </motion.div>
          </motion.div>
        </div>

        <motion.div
          className="absolute inset-0 pointer-events-none"
          initial={{ opacity: 0 }}
          animate={{ opacity: [0, 0, 0.3, 0] }}
          transition={{ duration: totalSeconds, times: [0, 0.55, 0.85, 1] }}
        >
          <motion.div
            className="absolute inset-x-[12%] bottom-[8%] h-[160px] rounded-[40px] bg-white/75 border border-white/70 backdrop-blur-2xl shadow-[0_40px_80px_rgba(15,23,42,0.25)]"
            initial={{ scale: 0.7, y: 40 }}
            animate={{ scale: 1.45, y: -40 }}
            transition={{ delay: 1.6, duration: 0.7, ease: [0.22, 0.7, 0.2, 1] }}
          />
        </motion.div>
      </motion.div>
    </motion.div>
  );
};
