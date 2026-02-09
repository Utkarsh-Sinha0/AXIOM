import React from 'react';
import { motion } from 'framer-motion';
import { Activity, User, Settings, Bell } from 'lucide-react';

interface NavigationBarProps {
    liveAnalysisActive?: boolean;
    onToggleLiveAnalysis?: () => void;
    userName?: string;
    notificationCount?: number;
    onLoginClick?: () => void;
    onSubscribeClick?: () => void;
}

export const NavigationBar: React.FC<NavigationBarProps> = ({
    liveAnalysisActive = false,
    onToggleLiveAnalysis,
    userName = 'Engineer',
    notificationCount = 0,
    onLoginClick,
    onSubscribeClick,
}) => {
    return (
        <motion.nav
            className="fixed top-0 left-0 right-0 z-50 glass-panel-3d"
            initial={{ y: -100, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ type: 'spring', stiffness: 200, damping: 25 }}
        >
            <div className="flex items-center justify-between px-6 py-3">
                {/* Left: Branding */}
                <div className="flex items-center gap-4">
                    <div className="flex flex-col">
                        <span className="text-xs font-semibold text-slate-400 uppercase tracking-widest">
                            GREENWARE AI
                        </span>
                        <span className="text-lg font-bold bg-gradient-to-r from-[#f29900] via-[#ea4335] to-[#4285f4] bg-clip-text text-transparent">
                            AXIOM Urban
                        </span>
                    </div>
                </div>

                {/* Center: Live Analysis Toggle */}
                <div className="flex items-center gap-3">
                    <span className="text-sm font-medium text-slate-600">Live Analysis</span>
                    <button
                        onClick={onToggleLiveAnalysis}
                        className={`relative w-14 h-7 rounded-full transition-all duration-300 ${liveAnalysisActive
                                ? 'bg-gradient-to-r from-green-400 to-green-500 shadow-lg shadow-green-500/50'
                                : 'bg-slate-300'
                            }`}
                        aria-label={liveAnalysisActive ? 'Disable live analysis' : 'Enable live analysis'}
                    >
                        <motion.div
                            className="absolute top-1 left-1 w-5 h-5 bg-white rounded-full shadow-md flex items-center justify-center"
                            animate={{ x: liveAnalysisActive ? 24 : 0 }}
                            transition={{ type: 'spring', stiffness: 500, damping: 30 }}
                        >
                            {liveAnalysisActive && <Activity size={12} className="text-green-600" />}
                        </motion.div>
                    </button>
                    {liveAnalysisActive && (
                        <motion.div
                            className="flex items-center gap-1 text-xs font-semibold text-green-600"
                            initial={{ opacity: 0, scale: 0.8 }}
                            animate={{ opacity: 1, scale: 1 }}
                            transition={{ duration: 0.2 }}
                        >
                            <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse" />
                            Active
                        </motion.div>
                    )}
                </div>

                {/* Right: User Actions */}
                <div className="flex items-center gap-3">
                    {/* Notifications */}
                    <button
                        className="relative p-2 rounded-full hover:bg-white/50 transition-colors"
                        aria-label="Notifications"
                    >
                        <Bell size={20} className="text-slate-600" />
                        {notificationCount > 0 && (
                            <motion.span
                                className="absolute -top-1 -right-1 w-5 h-5 bg-secondary text-white text-[10px] font-bold rounded-full flex items-center justify-center"
                                initial={{ scale: 0 }}
                                animate={{ scale: 1 }}
                                transition={{ type: 'spring', stiffness: 500, damping: 15 }}
                            >
                                {notificationCount > 9 ? '9+' : notificationCount}
                            </motion.span>
                        )}
                    </button>

                    {/* Settings */}
                    <button
                        className="p-2 rounded-full hover:bg-white/50 transition-colors"
                        aria-label="Settings"
                    >
                        <Settings size={20} className="text-slate-600" />
                    </button>

                    {/* User Profile */}
                    <div className="flex items-center gap-2 pl-3 border-l border-slate-300">
                        <div className="w-8 h-8 rounded-full bg-gradient-to-br from-primary to-purple-500 flex items-center justify-center text-white font-semibold text-sm">
                            <User size={16} />
                        </div>
                        <span className="text-sm font-medium text-slate-700">{userName}</span>
                    </div>
                    <button
                        type="button"
                        onClick={onLoginClick}
                        title="Login placeholder for upcoming auth integration."
                        className="px-3 py-1.5 rounded-full border border-white/70 bg-white/70 text-[11px] font-semibold text-slate-700 hover:bg-white/90 transition-colors"
                    >
                        Login
                    </button>
                    <button
                        type="button"
                        onClick={onSubscribeClick}
                        title="Subscribe placeholder for upcoming plans and billing."
                        className="px-3 py-1.5 rounded-full border border-primary/30 bg-primary/10 text-[11px] font-semibold text-primary hover:bg-primary/20 transition-colors"
                    >
                        Subscribe
                    </button>
                </div>
            </div>
        </motion.nav>
    );
};
