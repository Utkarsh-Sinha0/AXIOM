import React from 'react';
import { motion } from 'framer-motion';
import { Map, Layers, Maximize2 } from 'lucide-react';
import { VRButton } from '../shared/VRButton';

interface MapControlsProps {
    onToggleSatellite?: () => void;
    onToggle3D?: () => void;
    satelliteEnabled?: boolean;
    threeDEnabled?: boolean;
}

export const MapControls: React.FC<MapControlsProps> = ({
    onToggleSatellite,
    onToggle3D,
    satelliteEnabled = false,
    threeDEnabled = false,
}) => {
    return (
        <motion.div
            className="fixed top-24 right-6 z-40 glass-panel-3d p-3 space-y-2"
            initial={{ x: 100, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            transition={{ delay: 0.2 }}
        >
            <div className="text-xs font-semibold text-slate-600 uppercase tracking-widest mb-3">
                Map Controls
            </div>

            {/* Satellite Toggle */}
            <VRButton
                onClick={onToggleSatellite}
                variant={satelliteEnabled ? 'primary' : 'default'}
                className="w-full justify-start gap-2 text-sm"
            >
                <Layers size={16} />
                {satelliteEnabled ? 'Street View' : 'Satellite'}
            </VRButton>

            {/* 3D Toggle */}
            <VRButton
                onClick={onToggle3D}
                variant={threeDEnabled ? 'primary' : 'default'}
                className="w-full justify-start gap-2 text-sm"
            >
                <Maximize2 size={16} />
                {threeDEnabled ? '2D View' : '3D View'}
            </VRButton>

            {/* Map Type Indicator */}
            <div className="mt-3 pt-3 border-t border-white/20">
                <div className="flex items-center gap-2 text-xs text-slate-500">
                    <Map size={12} />
                    <span>
                        {satelliteEnabled ? 'Satellite' : 'Street'} | {threeDEnabled ? '3D' : '2D'}
                    </span>
                </div>
            </div>
        </motion.div>
    );
};
