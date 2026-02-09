import React from 'react';
import { motion } from 'framer-motion';
import { Clock, TrendingUp, Upload, Database } from 'lucide-react';

interface AnalysisOptionsProps {
    peakTiming?: 'morning' | 'evening' | 'festival';
    onPeakTimingChange?: (timing: 'morning' | 'evening' | 'festival') => void;
    growthAdjustment?: number;
    onGrowthAdjustmentChange?: (value: number) => void;
    dataSource?: 'synthetic' | 'upload' | 'external';
    onDataSourceChange?: (source: 'synthetic' | 'upload' | 'external') => void;
}

export const AnalysisOptions: React.FC<AnalysisOptionsProps> = ({
    peakTiming = 'morning',
    onPeakTimingChange,
    growthAdjustment = 0,
    onGrowthAdjustmentChange,
    dataSource = 'synthetic',
    onDataSourceChange,
}) => {
    return (
        <div className="space-y-4">
            {/* Peak Timings Selector */}
            <div className="space-y-2">
                <label className="text-xs font-semibold text-slate-500 uppercase tracking-widest flex items-center gap-2">
                    <Clock size={12} />
                    Peak Timing
                </label>
                <div className="grid grid-cols-3 gap-2">
                    {(['morning', 'evening', 'festival'] as const).map((timing) => (
                        <button
                            key={timing}
                            onClick={() => onPeakTimingChange?.(timing)}
                            className={`py-2 px-3 rounded-lg text-xs font-medium transition-all ${peakTiming === timing
                                    ? 'bg-primary text-white shadow-lg shadow-primary/30'
                                    : 'bg-white/40 text-slate-600 hover:bg-white/60'
                                }`}
                        >
                            {timing.charAt(0).toUpperCase() + timing.slice(1)}
                        </button>
                    ))}
                </div>
            </div>

            {/* Growth Adjustment Slider */}
            <div className="space-y-2">
                <label className="text-xs font-semibold text-slate-500 uppercase tracking-widest flex items-center gap-2">
                    <TrendingUp size={12} />
                    Growth Adjustment: {growthAdjustment}%
                </label>
                <input
                    type="range"
                    min="0"
                    max="15"
                    step="0.5"
                    value={growthAdjustment}
                    onChange={(e) => onGrowthAdjustmentChange?.(parseFloat(e.target.value))}
                    className="w-full h-2 bg-white/40 rounded-lg appearance-none cursor-pointer slider"
                />
                <div className="flex justify-between text-[10px] text-slate-400">
                    <span>0%</span>
                    <span>7.5%</span>
                    <span>15%</span>
                </div>
            </div>

            {/* Data Source Selection */}
            <div className="space-y-2">
                <label className="text-xs font-semibold text-slate-500 uppercase tracking-widest flex items-center gap-2">
                    <Database size={12} />
                    Data Source
                </label>
                <div className="grid grid-cols-3 gap-2">
                    <button
                        onClick={() => onDataSourceChange?.('synthetic')}
                        className={`py-2 px-2 rounded-lg text-xs font-medium transition-all flex flex-col items-center gap-1 ${dataSource === 'synthetic'
                                ? 'bg-primary text-white shadow-lg shadow-primary/30'
                                : 'bg-white/40 text-slate-600 hover:bg-white/60'
                            }`}
                    >
                        <Database size={14} />
                        Synthetic
                    </button>
                    <button
                        onClick={() => onDataSourceChange?.('upload')}
                        className={`py-2 px-2 rounded-lg text-xs font-medium transition-all flex flex-col items-center gap-1 ${dataSource === 'upload'
                                ? 'bg-primary text-white shadow-lg shadow-primary/30'
                                : 'bg-white/40 text-slate-600 hover:bg-white/60'
                            }`}
                    >
                        <Upload size={14} />
                        Upload
                    </button>
                    <button
                        onClick={() => onDataSourceChange?.('external')}
                        className={`py-2 px-2 rounded-lg text-xs font-medium transition-all flex flex-col items-center gap-1 ${dataSource === 'external'
                                ? 'bg-primary text-white shadow-lg shadow-primary/30'
                                : 'bg-white/40 text-slate-600 hover:bg-white/60'
                            }`}
                    >
                        <Database size={14} />
                        External
                    </button>
                </div>
            </div>

            {/* Upload Interface (shown when upload is selected) */}
            {dataSource === 'upload' && (
                <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    className="glass-tile p-3 space-y-2"
                >
                    <label className="text-xs font-semibold text-slate-600">Upload Observed Data</label>
                    <div className="border-2 border-dashed border-white/40 rounded-lg p-4 text-center hover:border-primary/40 transition-colors cursor-pointer">
                        <Upload size={20} className="mx-auto mb-2 text-slate-400" />
                        <p className="text-xs text-slate-500">Click to upload or drag & drop</p>
                        <p className="text-[10px] text-slate-400 mt-1">CSV, JSON, or Excel files</p>
                    </div>
                </motion.div>
            )}
        </div>
    );
};
