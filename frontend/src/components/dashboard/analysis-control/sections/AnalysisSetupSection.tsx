import React from 'react';
import { MapPin } from 'lucide-react';
import { HoverInfo } from '../../../shared/HoverInfo';
import type { PointSelectionMeta, RoadClassFilters } from '../../../../types/dashboard';
import { roadTypeDescriptions } from '../config';

interface MapPoint {
  lat: number;
  lng: number;
}

interface NetworkPreviewData {
  links: Array<{ link_id: number; highway_type: string }>;
  junctions: Array<{ junction_id: number; degree: number }>;
  road_classes: Array<{ class: string; count: number }>;
}

interface AnalysisSetupSectionProps {
  selectionMode: 'single' | 'multi' | null;
  maxPoints: number;
  selectedPoint: MapPoint | null;
  selectedPoints: MapPoint[];
  selectedPointMeta: PointSelectionMeta[];
  onStartSelection: (mode: 'single' | 'multi') => void;
  onClearSelectedLocations: () => void;
  analysisRadius: number;
  onAnalysisRadiusChange: (value: number) => void;
  roadType: string;
  onRoadTypeChange: (value: string) => void;
  roadClassFilters: RoadClassFilters;
  onRoadClassFiltersChange: (value: RoadClassFilters) => void;
  includeLinkIdsInput: string;
  onIncludeLinkIdsInputChange: (value: string) => void;
  excludeLinkIdsInput: string;
  onExcludeLinkIdsInputChange: (value: string) => void;
  includeJunctionIdsInput: string;
  onIncludeJunctionIdsInputChange: (value: string) => void;
  excludeJunctionIdsInput: string;
  onExcludeJunctionIdsInputChange: (value: string) => void;
  previewLoading: boolean;
  networkPreview: NetworkPreviewData | null;
  onLoadNetworkPreview: () => void;
  onUploadPointGeoJson: (pointIndex: number, file: File) => void;
  onClearPointGeoJson: (pointIndex: number) => void;
}

export const AnalysisSetupSection: React.FC<AnalysisSetupSectionProps> = ({
  selectionMode,
  maxPoints,
  selectedPoint,
  selectedPoints,
  selectedPointMeta,
  onStartSelection,
  onClearSelectedLocations,
  analysisRadius,
  onAnalysisRadiusChange,
  roadType,
  onRoadTypeChange,
  roadClassFilters,
  onRoadClassFiltersChange,
  includeLinkIdsInput,
  onIncludeLinkIdsInputChange,
  excludeLinkIdsInput,
  onExcludeLinkIdsInputChange,
  includeJunctionIdsInput,
  onIncludeJunctionIdsInputChange,
  excludeJunctionIdsInput,
  onExcludeJunctionIdsInputChange,
  previewLoading,
  networkPreview,
  onLoadNetworkPreview,
  onUploadPointGeoJson,
  onClearPointGeoJson,
}) => {
  const displayPoints = selectedPoints.length > 0 ? selectedPoints : (selectedPoint ? [selectedPoint] : []);

  return (
    <>
      <div className="space-y-3">
        <label className="text-xs font-semibold text-slate-500 uppercase tracking-widest">1. Target location *</label>
        <div className="grid grid-cols-2 gap-2">
          <button
            type="button"
            onClick={() => onStartSelection('single')}
            className={`w-full px-3 py-2 rounded-xl text-xs font-semibold border transition-colors ${selectionMode === 'single'
              ? 'border-primary bg-primary/10 text-primary'
              : 'border-white/35 bg-white/10 text-slate-600 hover:border-white/60'
              }`}
          >
            Single Junction
          </button>
          <button
            type="button"
            onClick={() => onStartSelection('multi')}
            className={`w-full px-3 py-2 rounded-xl text-xs font-semibold border transition-colors ${selectionMode === 'multi'
              ? 'border-primary bg-primary/10 text-primary'
              : 'border-white/35 bg-white/10 text-slate-600 hover:border-white/60'
              }`}
          >
            Multi-Location (max {maxPoints})
          </button>
        </div>
        <HoverInfo
          title="Target location"
          status={selectionMode ? `Status: ${selectionMode} selection active` : 'Status: Awaiting selection'}
          description="Locks the analysis to selected junctions/segments. Multi-point mode uses the synchronized batch pipeline."
          example="Use multi-point for 2-5 junction corridors and compare aggregate + per-point impacts."
          positionClassName="top-full left-0 mt-2"
        >
          <button
            onClick={() => onStartSelection(selectionMode === 'multi' ? 'multi' : 'single')}
            className={`w-full py-4 border-2 border-dashed rounded-2xl flex flex-col items-center gap-2 transition-all ${selectionMode
              ? 'border-primary bg-primary/10 text-primary'
              : 'border-white/40 bg-white/10 text-slate-500 hover:border-white/70 hover:text-slate-700'
              }`}
          >
            <MapPin size={20} />
            <span className="text-sm font-medium">
              {selectionMode ? `Click map to add ${selectionMode === 'multi' ? 'locations' : 'location'}` : 'Select on map'}
            </span>
          </button>
        </HoverInfo>
        {displayPoints.length > 0 && (
          <div className="glass-tile p-3 text-xs font-mono text-slate-700 space-y-2">
            {displayPoints.map((point, index) => (
              <div key={`${point.lat}-${point.lng}-${index}`} className="space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span>{selectedPointMeta[index]?.label || `J${index + 1}`} | LAT {point.lat.toFixed(5)} | LON {point.lng.toFixed(5)}</span>
                </div>
                <div className="flex items-center gap-2">
                  <label className="text-[11px] text-slate-500">Exact geometry GeoJSON</label>
                  <input
                    type="file"
                    accept=".geojson,.json,application/geo+json,application/json"
                    className="text-[10px]"
                    onChange={(event) => {
                      const file = event.target.files?.[0];
                      if (file) {
                        onUploadPointGeoJson(index, file);
                      }
                      event.currentTarget.value = '';
                    }}
                  />
                  {selectedPointMeta[index]?.geometry_mode === 'geojson_exact' && (
                    <button
                      type="button"
                      onClick={() => onClearPointGeoJson(index)}
                      className="text-[10px] font-semibold text-primary underline underline-offset-2"
                    >
                      Clear
                    </button>
                  )}
                </div>
                <div className="text-[10px] text-slate-500">
                  Geometry mode: {selectedPointMeta[index]?.geometry_mode || 'osm_radius'}
                </div>
              </div>
            ))}
            <div className="flex items-center justify-between pt-1">
              <span className="text-[11px] text-slate-500">
                Selected: {displayPoints.length} / {maxPoints}
              </span>
              <button
                type="button"
                onClick={onClearSelectedLocations}
                className="text-[11px] font-semibold text-primary underline underline-offset-4"
              >
                Clear
              </button>
            </div>
          </div>
        )}
      </div>

      <div className="space-y-3">
        <label className="text-xs font-semibold text-slate-500 uppercase tracking-widest">2. Simulation radius *</label>
        <div className="flex items-center justify-between text-sm text-slate-600">
          <span>{analysisRadius} m</span>
          <span className="text-xs text-slate-400">50 - 1500</span>
        </div>
        <div className="grid grid-cols-[1fr_86px] gap-3 items-center">
          <HoverInfo
            title="Simulation radius"
            status={`Current: ${analysisRadius} m`}
            description="Defines the corridor boundary for OSM extraction, SUMO runs, and POI collection."
            example="Use 300-800 m for single junction focus and 900-1500 m for corridor spillover capture."
            positionClassName="top-full left-0 mt-2"
          >
            <input
              type="range"
              min={50}
              max={1500}
              step={50}
              value={analysisRadius}
              onChange={(event) => onAnalysisRadiusChange(Number(event.target.value))}
              className="w-full glass-range"
            />
          </HoverInfo>
          <input
            type="number"
            min={50}
            max={1500}
            step={50}
            value={analysisRadius}
            onChange={(event) => onAnalysisRadiusChange(Math.max(50, Math.min(1500, Number(event.target.value) || 50)))}
            className="floating-input text-xs text-center font-mono"
          />
        </div>
      </div>

      <div className="space-y-3">
        <label className="text-xs font-semibold text-slate-500 uppercase tracking-widest">3. Road environment *</label>
        <div className="grid grid-cols-2 gap-2">
          {['urban', 'highway', 'rural', 'junction'].map((type) => (
            <HoverInfo
              key={type}
              title={`Road Environment: ${type}`}
              status={roadType === type ? 'Current: Selected' : 'Current: Not selected'}
              description={roadTypeDescriptions[type]?.description}
              example={roadTypeDescriptions[type]?.example}
              positionClassName="top-full left-0 mt-2"
            >
              <button
                onClick={() => onRoadTypeChange(type)}
                className={`w-full px-3 py-2 rounded-xl text-xs font-semibold border transition-colors ${roadType === type
                  ? 'border-primary bg-primary/10 text-primary'
                  : 'border-white/35 bg-white/10 text-slate-600 hover:border-white/60'
                  }`}
              >
                {type}
              </button>
            </HoverInfo>
          ))}
        </div>
      </div>

      <div className="space-y-3">
        <label className="text-xs font-semibold text-slate-500 uppercase tracking-widest">3b. Road Class + Segment Overrides</label>
        <div className="space-y-2">
          <div className="text-[11px] uppercase tracking-[0.2em] text-slate-400">Road Class Filters</div>
          <div className="grid grid-cols-2 gap-2">
            {['motorway', 'primary', 'secondary', 'tertiary', 'residential', 'service'].map((roadClass) => (
              <button
                key={roadClass}
                type="button"
                onClick={() => {
                  const exists = roadClassFilters.classes.includes(roadClass);
                  const nextClasses = exists
                    ? roadClassFilters.classes.filter((item) => item !== roadClass)
                    : [...roadClassFilters.classes, roadClass];
                  onRoadClassFiltersChange({
                    ...roadClassFilters,
                    classes: nextClasses,
                  });
                }}
                className={`w-full px-3 py-2 rounded-xl text-[11px] font-semibold border transition-colors ${roadClassFilters.classes.includes(roadClass)
                  ? 'border-primary bg-primary/10 text-primary'
                  : 'border-white/35 bg-white/10 text-slate-600 hover:border-white/60'
                  }`}
              >
                {roadClass}
              </button>
            ))}
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={roadClassFilters.include_service_roads}
              onChange={(event) => onRoadClassFiltersChange({
                ...roadClassFilters,
                include_service_roads: event.target.checked,
              })}
            />
            Include service roads
          </label>
          <button
            type="button"
            onClick={onLoadNetworkPreview}
            className="w-full px-3 py-2 rounded-xl text-[11px] font-semibold border border-primary/40 bg-primary/10 text-primary hover:bg-primary/15 transition-colors"
          >
            {previewLoading ? 'Loading Preview...' : 'Load Network Preview'}
          </button>
          {networkPreview && (
            <div className="glass-tile p-2 space-y-2 text-[11px]">
              <div className="text-slate-500">Classes: {networkPreview.road_classes.map((item) => `${item.class} (${item.count})`).join(', ') || '--'}</div>
              <div className="text-slate-500">
                Links: {networkPreview.links.slice(0, 8).map((item) => item.link_id).join(', ') || '--'}
              </div>
              <div className="text-slate-500">
                Junctions: {networkPreview.junctions.slice(0, 8).map((item) => item.junction_id).join(', ') || '--'}
              </div>
            </div>
          )}
        </div>
        <div className="grid grid-cols-2 gap-2">
          <div className="space-y-1">
            <label className="text-[11px] text-slate-500">Include link IDs</label>
            <input
              value={includeLinkIdsInput}
              onChange={(event) => onIncludeLinkIdsInputChange(event.target.value)}
              placeholder="12, 18, 27"
              className="floating-input text-xs"
            />
          </div>
          <div className="space-y-1">
            <label className="text-[11px] text-slate-500">Exclude link IDs</label>
            <input
              value={excludeLinkIdsInput}
              onChange={(event) => onExcludeLinkIdsInputChange(event.target.value)}
              placeholder="31, 44"
              className="floating-input text-xs"
            />
          </div>
          <div className="space-y-1">
            <label className="text-[11px] text-slate-500">Include junction IDs</label>
            <input
              value={includeJunctionIdsInput}
              onChange={(event) => onIncludeJunctionIdsInputChange(event.target.value)}
              placeholder="101, 109"
              className="floating-input text-xs"
            />
          </div>
          <div className="space-y-1">
            <label className="text-[11px] text-slate-500">Exclude junction IDs</label>
            <input
              value={excludeJunctionIdsInput}
              onChange={(event) => onExcludeJunctionIdsInputChange(event.target.value)}
              placeholder="121"
              className="floating-input text-xs"
            />
          </div>
        </div>
      </div>
    </>
  );
};
