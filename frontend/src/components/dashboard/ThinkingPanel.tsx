import React from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Check, ChevronDown } from 'lucide-react';
import { useCorridorStore } from '../../stores/useCorridorStore';
import { mapBackendStageToSchemaStage } from '../../utils/stageMapping';

interface ThinkingStep {
  id: string;
  stage: string;
  schemaStage: string;
  functionName?: string;
  evidence: string;
  decision: string;
  output: string;
  confidence: string;
  timestamp: string;
}

export const ThinkingPanel: React.FC = () => {
  const { activeJobId, analysisStatus } = useCorridorStore();
  const [steps, setSteps] = React.useState<ThinkingStep[]>([]);
  const [isCollapsed, setIsCollapsed] = React.useState(false);

  React.useEffect(() => {
    if (!activeJobId) {
      setSteps([]);
      return;
    }

    const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws';
    const wsUrl = `${protocol}://${window.location.host}/api/v1/ws/${activeJobId}`;
    const socket = new WebSocket(wsUrl);

    socket.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === 'thought') {
          const summary = data.summary || {};
          const functionName = summary.function || data.function || data.tool || data.stage_display || data.stage;
          const mappedStage = mapBackendStageToSchemaStage(summary.stage || data.stage_display || data.stage);
          const step: ThinkingStep = {
            id: `${data.step}-${data.timestamp}`,
            stage: summary.stage || data.stage_display || data.stage,
            schemaStage: mappedStage.title,
            functionName: functionName || undefined,
            evidence: summary.evidence || data.text || 'Processing stage updates',
            decision: summary.decision || 'Continuing analysis',
            output: summary.output || data.text || 'Output pending',
            confidence: summary.confidence || 'Medium',
            timestamp: data.timestamp,
          };
          setSteps((prev) => [...prev.slice(-20), step]);
        }
      } catch (err) {
        // Ignore parse errors
      }
    };

    return () => {
      socket.close();
    };
  }, [activeJobId]);

  return (
    <div className="relative w-[340px] sm:w-[380px] xl:w-[440px] max-w-[92vw] surface-panel text-slate-900">
      <div className="px-5 pt-4 pb-3 border-b border-white/40 flex items-start justify-between gap-3">
        <div>
          <div className="text-[11px] uppercase tracking-[0.35em] text-slate-600 font-mono">Process Stream</div>
          <h3 className="text-base font-display font-semibold text-slate-900">AXIOM Thinking</h3>
          <div className="text-[11px] text-slate-600">
            orchestrated by{' '}
            <span className="font-semibold text-transparent bg-clip-text bg-[linear-gradient(120deg,#4285F4,#EA4335,#FBBC04,#34A853)]">
              Gemini 3
            </span>
          </div>
        </div>
        <button
          onClick={() => setIsCollapsed((prev) => !prev)}
          className="h-8 w-8 rounded-full border border-white/60 bg-white/60 text-slate-500 hover:text-slate-700 transition"
          aria-label={isCollapsed ? 'Expand panel' : 'Collapse panel'}
        >
          <motion.span
            className="flex items-center justify-center"
            animate={{ rotate: isCollapsed ? -90 : 0 }}
            transition={{ type: 'spring', stiffness: 240, damping: 22 }}
          >
            <ChevronDown size={16} />
          </motion.span>
        </button>
      </div>

      <AnimatePresence initial={false}>
        {!isCollapsed && (
          <motion.div
            className="max-h-[220px] overflow-y-auto panel-scroll px-5 pb-5 pt-4 space-y-3"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.25 }}
          >
            <AnimatePresence>
              {steps.length === 0 && (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="text-xs text-slate-700"
                >
                  {analysisStatus === 'running' ? 'Awaiting first reasoning steps...' : 'Start an analysis to see live reasoning.'}
                </motion.div>
              )}

              {steps.map((step) => (
                <motion.div
                  key={step.id}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="glass-tile p-3 text-xs text-slate-700 shadow-[0_12px_26px_rgba(15,23,42,0.14)]"
                >
                  <div className="flex items-center justify-between text-[10px] uppercase tracking-[0.2em] text-slate-600">
                    <span>{step.stage}</span>
                    <div className="flex items-center gap-2">
                      <span>{step.confidence}</span>
                      <span className="flex h-6 w-6 items-center justify-center rounded-full border border-emerald-400/70 bg-white">
                        <Check className="h-3 w-3 text-emerald-500" />
                      </span>
                    </div>
                  </div>
                  <div className="mt-2 grid gap-1 text-[11px]">
                    <div><strong>Schema Stage:</strong> {step.schemaStage}</div>
                    <div><strong>Function:</strong> {step.functionName || 'General reasoning'}</div>
                    <div><strong>Evidence:</strong> {step.evidence}</div>
                    <div><strong>Decision:</strong> {step.decision}</div>
                    <div><strong>Output:</strong> {step.output}</div>
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};
