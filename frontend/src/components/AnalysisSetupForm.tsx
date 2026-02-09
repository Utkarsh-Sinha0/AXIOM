import React, { useState } from 'react';
import { motion, type Transition } from 'framer-motion';
import { Search, Sliders, AlertTriangle, TrendingUp, Layers } from 'lucide-react';

interface AnalysisSetupProps {
    onSubmit: (data: any) => void;
}

export const AnalysisSetupForm: React.FC<AnalysisSetupProps> = ({ onSubmit }) => {
    const [scope, setScope] = useState<'junction' | 'corridor' | 'area'>('junction');
    const [radius, setRadius] = useState(250);
    const [locationQuery, setLocationQuery] = useState('');
    const [peakTimings, setPeakTimings] = useState<string[]>([]);
    const [futureGrowth, setFutureGrowth] = useState(5);

    // Physics-based spring config
    const spring: Transition = { type: "spring", stiffness: 300, damping: 30 };

    const toggleTiming = (time: string) => {
        setPeakTimings(prev =>
            prev.includes(time) ? prev.filter(t => t !== time) : [...prev, time]
        );
    };

    return (
        <motion.div
            className="fixed top-24 left-8 z-50 w-96 glass-panel"
            initial={{ opacity: 0, x: -50 }}
            animate={{ opacity: 1, x: 0 }}
            drag
            dragConstraints={{ left: 0, top: 0, right: window.innerWidth - 400, bottom: window.innerHeight - 600 }}
            transition={spring}
        >
            <div className="p-6 space-y-6">
                {/* Header */}
                <div className="flex items-center space-x-3 cursor-move">
                    <div className="w-3 h-3 rounded-full bg-secondary animate-pulse" />
                    <div className="w-3 h-3 rounded-full bg-accent animate-bounce" style={{ animationDelay: '0.1s' }} />
                    <div className="w-3 h-3 rounded-full bg-success animate-bounce" style={{ animationDelay: '0.2s' }} />
                    <h2 className="text-xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-primary to-secondary ml-2">
                        Axiom Analysis
                    </h2>
                </div>

                {/* Natural Language Search */}
                <div className="relative group">
                    <input
                        type="text"
                        placeholder="Analyze Indiranagar to MG Road..."
                        className="floating-input pl-10 group-hover:shadow-lg focus:shadow-floating"
                        value={locationQuery}
                        onChange={(e) => setLocationQuery(e.target.value)}
                    />
                    <Search className="absolute left-3 top-3.5 text-gray-400 group-hover:text-primary transition-colors" size={18} />
                </div>

                {/* Scope Selection */}
                <div className="space-y-2">
                    <label className="text-xs font-bold text-gray-500 uppercase tracking-wide">Scope</label>
                    <div className="flex bg-surface p-1 rounded-xl">
                        {['Macro', 'Meso', 'Micro'].map((s) => (
                            <button
                                key={s}
                                onClick={() => setScope(s as any)}
                                className={`flex-1 py-1.5 rounded-lg text-xs font-bold transition-all ${scope === s ? 'bg-white shadow-sm text-primary' : 'text-gray-400 hover:text-gray-600'}`}
                            >
                                {s}
                            </button>
                        ))}
                    </div>
                </div>

                {/* Smart Road Filter */}
                <div className="space-y-2">
                    <label className="text-xs font-bold text-gray-500 uppercase tracking-wide">Smart Road Filter</label>
                    <div className="grid grid-cols-2 gap-2">
                        {['Highway', 'Arterial', 'Collector', 'Local'].map((type) => (
                            <label key={type} className="flex items-center space-x-2 bg-surface p-2 rounded-lg cursor-pointer hover:bg-surface_hover transition-colors">
                                <input type="checkbox" defaultChecked={type !== 'Local'} className="rounded text-primary focus:ring-primary/20 border-gray-300" />
                                <span className="text-xs font-medium text-gray-700">{type}</span>
                            </label>
                        ))}
                    </div>
                </div>

                {/* Document Ingestion */}
                <div className="space-y-2">
                    <label className="text-xs font-bold text-gray-500 uppercase tracking-wide">Data Source</label>
                    <div className="border-2 border-dashed border-gray-200 rounded-xl p-4 hover:border-primary/50 transition-colors cursor-pointer bg-surface/50 text-center">
                        <div className="text-gray-400 mb-1">
                            <svg className="w-8 h-8 mx-auto" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
                            </svg>
                        </div>
                        <div className="text-xs font-bold text-gray-600">Upload TVC / Diagrams</div>
                        <div className="text-[10px] text-gray-400 mt-1">Supports PDF, CSV, PNG (AI Extraction)</div>
                    </div>
                </div>

                {/* Radius Slider */}
                <div className="space-y-3 bg-surface p-4 rounded-xl border border-dashed border-gray-200">
                    <div className="flex justify-between items-center text-sm font-medium">
                        <span className="flex items-center text-gray-600">
                            <Layers size={16} className="mr-2" /> Simulation Radius
                        </span>
                        <span className="text-primary">{radius}m</span>
                    </div>
                    <input
                        type="range"
                        min="50"
                        max="1000"
                        step="50"
                        value={radius}
                        onChange={(e) => setRadius(Number(e.target.value))}
                        className="w-full accent-primary h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer"
                    />
                </div>

                {/* Context Inputs */}
                <div className="space-y-4">
                    <div className="space-y-2">
                        <label className="text-sm font-medium text-gray-600 flex items-center">
                            <TrendingUp size={16} className="mr-2" /> Peak Timings
                        </label>
                        <div className="flex flex-wrap gap-2">
                            {['Morning Peak', 'Evening Peak', 'Festival'].map((t) => (
                                <button
                                    key={t}
                                    onClick={() => toggleTiming(t)}
                                    className={`px-3 py-1 rounded-full text-xs font-semibold border transition-all ${peakTimings.includes(t)
                                        ? 'bg-primary text-white border-primary shadow-lg shadow-primary/30'
                                        : 'bg-white text-gray-500 border-gray-200 hover:border-primary/50'
                                        }`}
                                >
                                    {t}
                                </button>
                            ))}
                        </div>
                    </div>

                    <div className="space-y-2">
                        <label className="text-sm font-medium text-gray-600 flex items-center">
                            <AlertTriangle size={16} className="mr-2" /> Future Growth
                        </label>
                        <div className="flex items-center space-x-3">
                            <input
                                type="number"
                                value={futureGrowth}
                                onChange={(e) => setFutureGrowth(Number(e.target.value))}
                                className="w-20 floating-input py-1 text-center font-bold text-primary"
                            />
                            <span className="text-sm text-gray-400">% per year</span>
                        </div>
                    </div>
                </div>

                {/* Action Button */}
                <motion.button
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.95 }}
                    onClick={() => onSubmit({ scope, radius, locationQuery, peakTimings, futureGrowth })}
                    className="w-full py-3 bg-primary text-white font-bold rounded-xl shadow-floating hover:shadow-xl hover:bg-blue-600 transition-all flex items-center justify-center space-x-2"
                >
                    <Sliders size={20} />
                    <span>Run Engineering Simulation</span>
                </motion.button>
            </div>
        </motion.div>
    );
};
