import React from 'react';
import { motion } from 'framer-motion';
import { useCorridorStore } from '../../stores/useCorridorStore';
import { HoverInfo } from '../shared/HoverInfo';

interface MapControlsProps {
  compact?: boolean;
  className?: string;
}

export const MapControls: React.FC<MapControlsProps> = ({ compact = false, className = '' }) => {
  const {
    mapStyleMode,
    setMapStyleMode,
    mapDimensionMode,
    setMapDimensionMode,
  } = useCorridorStore();

  return (
    <div className={`flex ${compact ? 'items-center gap-2' : 'flex-col items-stretch w-[140px] gap-2'} ${className}`}>
      <motion.div
        className={`relative grid grid-cols-2 gap-1 rounded-full bg-white/85 p-1 border border-white/90 shadow-[0_12px_28px_rgba(15,23,42,0.22)] backdrop-blur-2xl ${compact ? 'w-[132px]' : ''}`}
        layout
      >
        <motion.span
          className="absolute top-1 bottom-1 left-1 w-[calc(50%-6px)] rounded-full bg-gradient-to-b from-white via-white/80 to-white/60 shadow-[0_8px_18px_rgba(15,23,42,0.28)]"
          layout
          initial={false}
          animate={{ x: mapStyleMode === 'light' ? 0 : '100%' }}
          transition={{ type: 'spring', stiffness: 300, damping: 24 }}
        />
        <HoverInfo
          title="Light 3D"
          status={mapStyleMode === 'light' ? 'Current: Active' : 'Current: Inactive'}
          description="Switches to the light 3D basemap for clearer network geometry and lane visualization."
          example="Use Light 3D when reviewing lane counts and junction geometry."
          positionClassName="top-full right-0 mt-2"
        >
          <button
            onClick={() => setMapStyleMode('light')}
            className={`relative z-10 ${compact ? 'py-0.5' : 'py-1'} rounded-full text-[10px] font-semibold tracking-wide text-center transition-colors ${mapStyleMode === 'light'
              ? 'text-slate-800'
              : 'text-slate-500 hover:text-slate-700'
              }`}
          >
            Light 3D
          </button>
        </HoverInfo>
        <HoverInfo
          title="Satellite"
          status={mapStyleMode === 'satellite' ? 'Current: Active' : 'Current: Inactive'}
          description="Uses satellite imagery to confirm real-world alignment of lanes, medians, and kerbs."
          example="Use Satellite to verify whether a roundabout has space in the existing right-of-way."
          positionClassName="top-full right-0 mt-2"
        >
          <button
            onClick={() => setMapStyleMode('satellite')}
            className={`relative z-10 ${compact ? 'py-0.5' : 'py-1'} rounded-full text-[10px] font-semibold tracking-wide text-center transition-colors ${mapStyleMode === 'satellite'
              ? 'text-slate-800'
              : 'text-slate-500 hover:text-slate-700'
              }`}
          >
            Satellite
          </button>
        </HoverInfo>
      </motion.div>

      <motion.div
        className={`relative grid grid-cols-2 gap-1 rounded-full bg-white/85 p-1 border border-white/90 shadow-[0_12px_28px_rgba(15,23,42,0.22)] backdrop-blur-2xl ${compact ? 'w-[104px]' : ''}`}
        layout
      >
        <motion.span
          className="absolute top-1 bottom-1 left-1 w-[calc(50%-6px)] rounded-full bg-gradient-to-b from-white via-white/80 to-white/60 shadow-[0_8px_18px_rgba(15,23,42,0.28)]"
          layout
          initial={false}
          animate={{ x: mapDimensionMode === '2d' ? 0 : '100%' }}
          transition={{ type: 'spring', stiffness: 300, damping: 24 }}
        />
        <HoverInfo
          title="2D Mode"
          status={mapDimensionMode === '2d' ? 'Current: Active' : 'Current: Inactive'}
          description="Top-down map view for precise link/junction selection and network filtering."
          example="Use 2D while selecting exact road segments or multiple junction points."
          positionClassName="top-full right-0 mt-2"
        >
          <button
            onClick={() => setMapDimensionMode('2d')}
            className={`relative z-10 ${compact ? 'py-0.5' : 'py-1'} rounded-full text-[10px] font-semibold tracking-wide text-center transition-colors ${mapDimensionMode === '2d'
              ? 'text-slate-800'
              : 'text-slate-500 hover:text-slate-700'
              }`}
          >
            2D
          </button>
        </HoverInfo>
        <HoverInfo
          title="3D Mode"
          status={mapDimensionMode === '3d' ? 'Current: Active' : 'Current: Inactive'}
          description="Perspective map view with building extrusion for corridor shape and spatial context."
          example="Use 3D to evaluate geometry fit and visual right-of-way constraints."
          positionClassName="top-full right-0 mt-2"
        >
          <button
            onClick={() => setMapDimensionMode('3d')}
            className={`relative z-10 ${compact ? 'py-0.5' : 'py-1'} rounded-full text-[10px] font-semibold tracking-wide text-center transition-colors ${mapDimensionMode === '3d'
              ? 'text-slate-800'
              : 'text-slate-500 hover:text-slate-700'
              }`}
          >
            3D
          </button>
        </HoverInfo>
      </motion.div>
    </div>
  );
};
