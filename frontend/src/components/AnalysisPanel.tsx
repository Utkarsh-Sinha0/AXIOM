import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useCorridorStore } from '../stores/useCorridorStore';
import { MapPin, Activity, Play, FileText, X } from 'lucide-react';
import { clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';

function cn(...inputs: (string | undefined | null | false)[]) {
    return twMerge(clsx(inputs));
}

export const AnalysisPanel: React.FC = () => {
    const {
        selectionMode,
        setSelectionMode,
        selectedPoint,
        setSelectedPoint,
        analysisRadius,
        setAnalysisRadius,
        roadType,
        setRoadType,
        userDescription,
        setUserDescription,
        analysisRunning,
        setAnalysisRunning
    } = useCorridorStore();

    const [_isExpanded, _setIsExpanded] = useState(true);

    const handleStartSelection = () => {
        setSelectionMode('single');
        setSelectedPoint(null); // Clear previous
    };

    const handleRunAnalysis = async () => {
        if (!selectedPoint) return;
        setAnalysisRunning(true);

        // Mock API call simulation
        setTimeout(() => {
            setAnalysisRunning(false);
            setSelectionMode(null);
            // In real world, would trigger fetch of results here
        }, 3000);
    };

    const handleClear = () => {
        setSelectedPoint(null);
        setSelectionMode(null);
    };

    return (
        <motion.div
            initial={{ x: -400, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            transition={{ type: 'spring', damping: 20, stiffness: 100 }}
            className="absolute top-4 left-4 z-10 w-96 flex flex-col gap-4"
        >
            {/* Main Panel */}
            <div className="glass-panel p-0 overflow-hidden bg-surface/90 backdrop-blur-xl border border-white/10 shadow-2xl rounded-xl">
                {/* Header */}
                <div className="p-4 border-b border-white/5 bg-white/5 flex items-center justify-between">
                    <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-lg bg-primary/20 flex items-center justify-center text-primary">
                            <Activity size={18} />
                        </div>
                        <h2 className="font-semibold text-white tracking-wide">Analysis Control</h2>
                    </div>
                </div>

                {/* Content */}
                <div className="p-4 space-y-6">
                    {/* Step 1: Location Selection */}
                    <div className="space-y-3">
                        <label className="text-xs font-bold text-white/40 uppercase tracking-widest">
                            1. Target Location
                        </label>

                        {!selectedPoint ? (
                            <button
                                onClick={handleStartSelection}
                                className={cn(
                                    "w-full py-4 border-2 border-dashed rounded-xl flex flex-col items-center justify-center gap-2 transition-all duration-300",
                                    selectionMode
                                        ? "border-primary bg-primary/10 text-primary animate-pulse"
                                        : "border-white/10 hover:border-white/20 hover:bg-white/5 text-white/50 hover:text-white/80"
                                )}
                            >
                                <MapPin size={24} />
                                <span className="text-sm font-medium">
                                    {selectionMode ? "Click on Map to Select" : "Select Location"}
                                </span>
                            </button>
                        ) : (
                            <div className="relative p-3 bg-white/5 rounded-xl border border-white/10 flex items-center gap-3">
                                <div className="w-10 h-10 rounded-full bg-green-500/20 text-green-400 flex items-center justify-center shrink-0">
                                    <MapPin size={20} className="fill-current" />
                                </div>
                                <div className="flex-1 min-w-0">
                                    <div className="text-xs text-white/40 font-mono">LATITUDE</div>
                                    <div className="text-sm font-mono text-white truncate">{selectedPoint.lat.toFixed(6)}</div>
                                    <div className="text-xs text-white/40 font-mono mt-1">LONGITUDE</div>
                                    <div className="text-sm font-mono text-white truncate">{selectedPoint.lng.toFixed(6)}</div>
                                </div>
                                <button
                                    onClick={handleClear}
                                    className="p-2 hover:bg-white/10 rounded-lg text-white/40 hover:text-white transition-colors"
                                >
                                    <X size={16} />
                                </button>
                            </div>
                        )}
                    </div>

                    {/* Controls (Only visible when point is selected) */}
                    <AnimatePresence>
                        {selectedPoint && (
                            <motion.div
                                initial={{ opacity: 0, height: 0 }}
                                animate={{ opacity: 1, height: 'auto' }}
                                exit={{ opacity: 0, height: 0 }}
                                className="space-y-6 overflow-hidden"
                            >
                                {/* Step 2: Radius */}
                                <div className="space-y-3">
                                    <div className="flex justify-between items-center">
                                        <label className="text-xs font-bold text-white/40 uppercase tracking-widest">
                                            2. Analysis Radius
                                        </label>
                                        <span className="text-xs font-mono text-primary bg-primary/10 px-2 py-0.5 rounded">
                                            {analysisRadius}m
                                        </span>
                                    </div>
                                    <input
                                        type="range"
                                        min="100"
                                        max="5000"
                                        step="100"
                                        value={analysisRadius}
                                        onChange={(e) => setAnalysisRadius(Number(e.target.value))}
                                        className="w-full h-2 bg-white/10 rounded-lg appearance-none cursor-pointer accent-primary hover:accent-primary/80"
                                    />
                                    <div className="flex justify-between text-[10px] text-white/20 font-mono">
                                        <span>100m</span>
                                        <span>5km</span>
                                    </div>
                                </div>

                                {/* Step 3: Road Type */}
                                <div className="space-y-3">
                                    <label className="text-xs font-bold text-white/40 uppercase tracking-widest">
                                        3. Road Environment
                                    </label>
                                    <div className="grid grid-cols-2 gap-2">
                                        {['urban', 'highway', 'rural', 'junction'].map((type) => (
                                            <button
                                                key={type}
                                                onClick={() => setRoadType(type)}
                                                className={cn(
                                                    "px-3 py-2 rounded-lg text-sm font-medium transition-all capitalize border",
                                                    roadType === type
                                                        ? "bg-primary text-black border-primary shadow-[0_0_15px_rgba(138,180,248,0.4)]"
                                                        : "bg-white/5 text-white/60 border-transparent hover:bg-white/10 hover:text-white"
                                                )}
                                            >
                                                {type}
                                            </button>
                                        ))}
                                    </div>
                                </div>

                                {/* Step 4: Description */}
                                <div className="space-y-3">
                                    <label className="text-xs font-bold text-white/40 uppercase tracking-widest">
                                        4. Context / Notes
                                    </label>
                                    <div className="relative">
                                        <div className="absolute top-3 left-3 text-white/30">
                                            <FileText size={16} />
                                        </div>
                                        <textarea
                                            value={userDescription}
                                            onChange={(e) => setUserDescription(e.target.value)}
                                            placeholder="Describe the traffic scenario..."
                                            className="w-full bg-white/5 border border-white/10 rounded-xl p-3 pl-10 text-sm text-white focus:outline-none focus:border-primary/50 focus:bg-white/10 transition-all resize-none min-h-[80px]"
                                        />
                                    </div>
                                </div>

                                {/* Action Button */}
                                <button
                                    onClick={handleRunAnalysis}
                                    disabled={analysisRunning}
                                    className="w-full glass-button group relative overflow-hidden py-3 rounded-xl font-bold tracking-wide"
                                >
                                    <div className={cn(
                                        "absolute inset-0 bg-primary/20 translate-y-full transition-transform duration-300",
                                        !analysisRunning && "group-hover:translate-y-0"
                                    )} />
                                    <div className="relative z-10 flex items-center justify-center gap-2">
                                        {analysisRunning ? (
                                            <>
                                                <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                                                <span>Processing...</span>
                                            </>
                                        ) : (
                                            <>
                                                <Play size={18} className="fill-current" />
                                                <span>Run Simulation</span>
                                            </>
                                        )}
                                    </div>
                                </button>
                            </motion.div>
                        )}
                    </AnimatePresence>
                </div>
            </div>
        </motion.div>
    );
};
