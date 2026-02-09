import React, { lazy, Suspense } from 'react';
import { motion } from 'framer-motion';
import { GlassCard, GlassButton } from '../glass-ui';
import { spring } from '../../lib/glass-theme';

// Lazy-load the heavy R3F canvas so the page shell paints instantly.
const GlassScene = lazy(() => import('../3d/GlassScene'));
const TrafficElements3D = lazy(() => import('../3d/TrafficElements3D'));

interface HeroLandingProps {
  onLaunch: () => void;
}

const featureCards = [
  {
    icon: (
      <svg className="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
      </svg>
    ),
    gradient: 'from-orange-400 to-orange-500',
    title: 'Physics Engine',
    desc: 'LWR shockwave & queue modeling',
  },
  {
    icon: (
      <svg className="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
      </svg>
    ),
    gradient: 'from-blue-400 to-blue-500',
    title: 'AI Analysis',
    desc: 'Gemini-powered orchestration',
  },
  {
    icon: (
      <svg className="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
    ),
    gradient: 'from-green-400 to-green-500',
    title: 'IRC Compliance',
    desc: 'Standards-aware design',
  },
  {
    icon: (
      <svg className="w-5 h-5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
    ),
    gradient: 'from-violet-400 to-violet-500',
    title: 'Cost Estimation',
    desc: 'PWD rate projections',
  },
];

export const HeroLanding: React.FC<HeroLandingProps> = ({ onLaunch }) => {
  return (
    <div className="relative w-full h-full overflow-hidden">
      {/* Pastel gradient background */}
      <div className="absolute inset-0 bg-linear-to-br from-[#e0e7ff] via-[#f0e6ff] to-[#dbeafe]" />
      <div className="absolute inset-0 bg-linear-to-br from-white/40 via-white/20 to-white/40" />

      {/* R3F 3D background -- glass traffic elements (cars, cones, signals, pedestrians) */}
      <Suspense fallback={null}>
        <GlassScene
          dpr={0.75}
          postProcessing
          className="z-0"
          pointerEvents="none"
          frameloop="always"
        >
          <TrafficElements3D spread={5.5} />
        </GlassScene>
      </Suspense>

      {/* Foreground content */}
      <div className="relative z-10 flex flex-col items-center justify-center h-full text-center px-6">
        {/* Branding chip */}
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2, ...spring.smooth }}
          className="inline-flex items-center gap-2 rounded-full border border-white/40 bg-white/20 px-5 py-2 backdrop-blur-xl shadow-[0_8px_24px_rgba(15,23,42,0.08)] mb-6"
        >
          <span className="text-[11px] uppercase tracking-[0.35em] text-slate-600 font-mono">
            GreenWave AI Controller
          </span>
        </motion.div>

        {/* Title */}
        <motion.h1
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.35, ...spring.smooth }}
          className="text-6xl md:text-7xl font-display font-bold leading-tight bg-linear-to-r from-[#f29900] via-[#ea4335] to-[#4285f4] bg-clip-text text-transparent"
        >
          AXIOM Urban
        </motion.h1>

        <motion.p
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.5, ...spring.smooth }}
          className="mt-4 text-xl text-slate-500 max-w-xl font-medium tracking-wide"
        >
          Turning Traffic Data into Drivable Reality
        </motion.p>

        {/* Feature cards */}
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.65, ...spring.smooth }}
          className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-10 max-w-3xl w-full"
        >
          {featureCards.map((card, i) => (
            <GlassCard
              key={card.title}
              variant="strong"
              padding="p-4"
              className="text-left"
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.7 + i * 0.08, ...spring.smooth }}
            >
              <div className={`w-9 h-9 rounded-xl bg-linear-to-br ${card.gradient} flex items-center justify-center mb-2.5`}>
                {card.icon}
              </div>
              <h3 className="font-semibold text-sm text-slate-800">{card.title}</h3>
              <p className="text-xs text-slate-500 mt-1">{card.desc}</p>
            </GlassCard>
          ))}
        </motion.div>

        {/* Launch button */}
        <motion.div
          initial={{ opacity: 0, scale: 0.9 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 1.0, ...spring.bouncy }}
          className="mt-10"
        >
          <GlassButton
            variant="primary"
            size="lg"
            onClick={onLaunch}
            className="px-12 tracking-[0.25em] text-base"
          >
            DASHBOARD
          </GlassButton>
        </motion.div>

        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 1.2 }}
          className="mt-5 text-xs font-mono text-slate-400"
        >
          SYSTEM READY | AWAITING INPUT
        </motion.div>
      </div>
    </div>
  );
};
