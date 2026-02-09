import React from 'react';
import { motion } from 'framer-motion';
import { TrendingDown, TrendingUp, AlertTriangle, Zap, Activity } from 'lucide-react';

interface KPITileProps {
    label: string;
    value: number;
    unit?: string;
    trend?: 'up' | 'down';
    icon?: React.ReactNode;
}

const KPITile: React.FC<KPITileProps> = ({ label, value, unit = '%', trend, icon }) => {
    const isPositive = trend === 'down'; // For reductions, down is good

    return (
        <div className="glass-tile p-4 hover:shadow-depth-2 transition-shadow">
            <div className="flex items-start justify-between mb-2">
                <div className="text-xs uppercase tracking-widest text-slate-500">{label}</div>
                {icon && <div className="text-slate-400">{icon}</div>}
            </div>
            <div className="flex items-baseline gap-2">
                <span className={`text-2xl font-bold ${isPositive ? 'text-success' : 'text-secondary'}`}>
                    {value > 0 && trend === 'down' && '-'}{value}{unit}
                </span>
                {trend && (
                    <div className={`${isPositive ? 'text-success' : 'text-secondary'}`}>
                        {trend === 'down' ? <TrendingDown size={16} /> : <TrendingUp size={16} />}
                    </div>
                )}
            </div>
        </div>
    );
};

interface EngineeringSummaryPanelProps {
    status?: 'idle' | 'running' | 'completed' | 'failed';
    progress?: number;
    kpis?: {
        delayReduction?: number;
        accidentReduction?: number;
        queueReduction?: number;
        throughputGain?: number;
    };
    recommendations?: Array<{
        title: string;
        description: string;
        thumbnail?: string;
    }>;
    costAnalysis?: {
        trialCost?: number;
        permanentCost?: number;
        bcRatio?: number;
        paybackPeriod?: number;
    };
    sumoStats?: {
        avgSpeed?: number;
        avgDelay?: number;
        avgWaiting?: number;
        congestionIndex?: number;
    };
}

export const EngineeringSummaryPanel: React.FC<EngineeringSummaryPanelProps> = ({
    status = 'idle',
    progress = 0,
    kpis = {},
    recommendations = [],
    costAnalysis = {},
    sumoStats = {},
}) => {
    const statusColors = {
        idle: 'text-slate-400',
        running: 'text-primary',
        completed: 'text-success',
        failed: 'text-secondary',
    };

    return (
        <div className="surface-panel w-[380px] max-w-[90vw] overflow-hidden">
            <div className="px-6 pt-5 pb-4 border-b border-white/40">
                <div className="text-xs uppercase tracking-[0.3em] text-slate-500 font-mono">Report</div>
                <h2 className="text-lg font-display font-semibold text-slate-900">Engineering Summary</h2>
            </div>

            <div className="p-6 space-y-6 overflow-y-auto panel-scroll max-h-[calc(100vh-260px)]">
                {/* Status Monitor */}
                <div className="space-y-3">
                    <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold text-slate-500 uppercase tracking-widest">Status</span>
                        <span className={`text-sm font-semibold ${statusColors[status]} uppercase`}>{status}</span>
                    </div>
                    {status === 'running' && (
                        <div className="space-y-2">
                            <div className="flex items-center justify-between text-xs text-slate-600">
                                <span>Progress</span>
                                <span>{progress}%</span>
                            </div>
                            <div className="h-2 bg-white/60 rounded-full overflow-hidden">
                                <motion.div
                                    className="h-full bg-gradient-to-r from-primary to-violet"
                                    initial={{ width: 0 }}
                                    animate={{ width: `${progress}%` }}
                                    transition={{ duration: 0.5 }}
                                />
                            </div>
                        </div>
                    )}
                </div>

                {/* KPI Tiles */}
                {status !== 'idle' && (
                    <div className="space-y-3">
                        <h3 className="text-xs font-semibold text-slate-500 uppercase tracking-widest">Core Metrics</h3>
                        <div className="grid grid-cols-2 gap-3">
                            <KPITile
                                label="Delay Reduction"
                                value={kpis.delayReduction || 0}
                                trend="down"
                                icon={<Activity size={16} />}
                            />
                            <KPITile
                                label="Accident Reduction"
                                value={kpis.accidentReduction || 0}
                                trend="down"
                                icon={<AlertTriangle size={16} />}
                            />
                            <KPITile
                                label="Queue Reduction"
                                value={kpis.queueReduction || 0}
                                trend="down"
                                icon={<TrendingDown size={16} />}
                            />
                            <KPITile
                                label="Throughput Gain"
                                value={kpis.throughputGain || 0}
                                trend="up"
                                icon={<Zap size={16} />}
                            />
                        </div>
                    </div>
                )}

                {/* Recommendations */}
                {recommendations.length > 0 && (
                    <div className="space-y-3">
                        <h3 className="text-xs font-semibold text-slate-500 uppercase tracking-widest">Recommendations</h3>
                        <div className="space-y-2">
                            {recommendations.map((rec, index) => (
                                <div key={index} className="glass-tile p-3 hover:shadow-depth-1 transition-shadow">
                                    <div className="text-sm font-semibold text-slate-800">{rec.title}</div>
                                    <p className="text-xs text-slate-600 mt-1">{rec.description}</p>
                                </div>
                            ))}
                        </div>
                    </div>
                )}

                {/* Cost & Trial Analysis */}
                {Object.keys(costAnalysis).length > 0 && (
                    <div className="space-y-3">
                        <h3 className="text-xs font-semibold text-slate-500 uppercase tracking-widest">Cost & Trial</h3>
                        <div className="glass-tile p-4 space-y-2">
                            {costAnalysis.trialCost !== undefined && (
                                <div className="flex items-center justify-between text-xs">
                                    <span className="text-slate-600">Trial Cost</span>
                                    <span className="font-semibold text-slate-800">₹{costAnalysis.trialCost.toLocaleString()}</span>
                                </div>
                            )}
                            {costAnalysis.permanentCost !== undefined && (
                                <div className="flex items-center justify-between text-xs">
                                    <span className="text-slate-600">Permanent Cost</span>
                                    <span className="font-semibold text-slate-800">₹{costAnalysis.permanentCost.toLocaleString()}</span>
                                </div>
                            )}
                            {costAnalysis.bcRatio !== undefined && (
                                <div className="flex items-center justify-between text-xs">
                                    <span className="text-slate-600">B/C Ratio</span>
                                    <span className="font-semibold text-success">{costAnalysis.bcRatio.toFixed(2)}</span>
                                </div>
                            )}
                            {costAnalysis.paybackPeriod !== undefined && (
                                <div className="flex items-center justify-between text-xs">
                                    <span className="text-slate-600">Payback</span>
                                    <span className="font-semibold text-slate-800">{costAnalysis.paybackPeriod} yrs</span>
                                </div>
                            )}
                        </div>
                    </div>
                )}

                {/* SUMO Engine Status */}
                {Object.keys(sumoStats).length > 0 && (
                    <div className="space-y-3">
                        <h3 className="text-xs font-semibold text-slate-500 uppercase tracking-widest">Engine Status</h3>
                        <div className="glass-tile p-4 space-y-2">
                            {sumoStats.avgSpeed !== undefined && (
                                <div className="flex items-center justify-between text-xs">
                                    <span className="text-slate-600">Avg Speed</span>
                                    <span className="font-mono text-slate-800">{sumoStats.avgSpeed.toFixed(1)} km/h</span>
                                </div>
                            )}
                            {sumoStats.avgDelay !== undefined && (
                                <div className="flex items-center justify-between text-xs">
                                    <span className="text-slate-600">Avg Delay</span>
                                    <span className="font-mono text-slate-800">{sumoStats.avgDelay.toFixed(1)} s</span>
                                </div>
                            )}
                            {sumoStats.avgWaiting !== undefined && (
                                <div className="flex items-center justify-between text-xs">
                                    <span className="text-slate-600">Avg Waiting</span>
                                    <span className="font-mono text-slate-800">{sumoStats.avgWaiting.toFixed(1)} s</span>
                                </div>
                            )}
                            {sumoStats.congestionIndex !== undefined && (
                                <div className="flex items-center justify-between text-xs">
                                    <span className="text-slate-600">Congestion Index</span>
                                    <span className="font-mono text-secondary">{sumoStats.congestionIndex.toFixed(2)}</span>
                                </div>
                            )}
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
};
