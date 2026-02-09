import React, { useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { AlertCircle, CheckCircle, Info, AlertTriangle } from 'lucide-react';

interface ThinkingStep {
    id: string;
    stage: string;
    text: string;
    timestamp: string;
    category?: 'evidence' | 'decision' | 'output' | 'risk';
    riskLevel?: 'low' | 'medium' | 'high';
}

interface GeminiThinkingPanelProps {
    steps: ThinkingStep[];
    isVisible?: boolean;
}

const getRiskIcon = (level?: string) => {
    switch (level) {
        case 'low':
            return <CheckCircle size={14} className="text-success" />;
        case 'medium':
            return <AlertTriangle size={14} className="text-accent" />;
        case 'high':
            return <AlertCircle size={14} className="text-secondary" />;
        default:
            return <Info size={14} className="text-primary" />;
    }
};

const getCategoryColor = (category?: string) => {
    switch (category) {
        case 'evidence':
            return 'text-primary';
        case 'decision':
            return 'text-violet';
        case 'output':
            return 'text-success';
        case 'risk':
            return 'text-secondary';
        default:
            return 'text-slate-600';
    }
};

export const GeminiThinkingPanel: React.FC<GeminiThinkingPanelProps> = ({ steps, isVisible = true }) => {
    const scrollRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        if (scrollRef.current) {
            scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
        }
    }, [steps]);

    if (!isVisible) return null;

    return (
        <motion.div
            className="fixed bottom-6 left-1/2 transform -translate-x-1/2 w-[600px] max-w-[90vw] z-20"
            initial={{ y: 100, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ y: 100, opacity: 0 }}
            transition={{ type: 'spring', stiffness: 200, damping: 25 }}
        >
            <div className="glass-panel-3d p-4 max-h-[240px] overflow-hidden">
                <div className="flex items-center justify-between mb-3">
                    <div>
                        <div className="text-xs uppercase tracking-[0.3em] text-slate-500 font-mono">AI Reasoning</div>
                        <h3 className="text-sm font-display font-semibold text-slate-900">Gemini Thinking</h3>
                    </div>
                    <div className="flex items-center gap-2">
                        <div className="h-2 w-2 rounded-full bg-success animate-pulse" />
                        <span className="text-xs text-slate-500">Processing</span>
                    </div>
                </div>

                <div ref={scrollRef} className="space-y-2 overflow-y-auto max-h-[160px] panel-scroll pr-2">
                    <AnimatePresence initial={false}>
                        {steps.length === 0 && (
                            <motion.div
                                initial={{ opacity: 0 }}
                                animate={{ opacity: 1 }}
                                className="text-xs text-slate-400 text-center py-4"
                            >
                                Waiting for analysis to start...
                            </motion.div>
                        )}
                        {steps.map((step, index) => (
                            <motion.div
                                key={step.id}
                                initial={{ opacity: 0, x: -20 }}
                                animate={{ opacity: 1, x: 0 }}
                                transition={{ delay: index * 0.05 }}
                                className="flex items-start gap-2 text-xs"
                            >
                                <div className="mt-0.5">{getRiskIcon(step.riskLevel)}</div>
                                <div className="flex-1 min-w-0">
                                    <div className="flex items-center gap-2 mb-0.5">
                                        <span className="font-semibold text-slate-700 uppercase tracking-wider text-[10px]">
                                            {step.stage}
                                        </span>
                                        {step.category && (
                                            <span className={`text-[10px] font-mono ${getCategoryColor(step.category)}`}>
                                                [{step.category}]
                                            </span>
                                        )}
                                    </div>
                                    <p className="text-slate-600 leading-relaxed">{step.text}</p>
                                    <span className="text-[10px] text-slate-400 font-mono">
                                        {new Date(step.timestamp).toLocaleTimeString()}
                                    </span>
                                </div>
                            </motion.div>
                        ))}
                    </AnimatePresence>
                </div>
            </div>
        </motion.div>
    );
};
