import React from 'react';

interface StudyContextSectionProps {
  locationName: string | null;
  center: any;
  centerLabel: string;
  dataOrigin: any;
  studyObjectives: string[];
  scopeLimitations: string[];
}

export const StudyContextSection: React.FC<StudyContextSectionProps> = ({
  locationName,
  center,
  centerLabel,
  dataOrigin,
  studyObjectives,
  scopeLimitations,
}) => (
  <section className="space-y-3">
    <div className="text-xs uppercase tracking-[0.3em] text-slate-600 font-mono">Study Context</div>
    <div className="glass-panel p-4 space-y-3 text-xs text-slate-800">
      <div className="grid grid-cols-2 gap-3">
        <div><span className="font-semibold">Location:</span> {locationName ?? '--'}</div>
        <div><span className="font-semibold">Radius:</span> {center?.radius_m ?? '--'} m</div>
        <div><span className="font-semibold">Coordinates:</span> {centerLabel}</div>
        <div><span className="font-semibold">Dataset Mode:</span> {dataOrigin?.mode ?? '--'}</div>
      </div>
      {dataOrigin?.sources && (
        <div><span className="font-semibold">Sources:</span> {dataOrigin.sources.join(', ')}</div>
      )}
      {dataOrigin?.assumptions && dataOrigin.assumptions.length > 0 && (
        <div>
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono mb-2">Assumptions</div>
          <ul className="list-disc list-inside space-y-1">
            {dataOrigin.assumptions.map((item: string, idx: number) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      )}
      {studyObjectives.length > 0 && (
        <div>
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono mb-2">Study Objectives</div>
          <ul className="list-disc list-inside space-y-1">
            {studyObjectives.map((item: string, idx: number) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      )}
      {scopeLimitations.length > 0 && (
        <div>
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono mb-2">Scope Limitations</div>
          <ul className="list-disc list-inside space-y-1">
            {scopeLimitations.map((item: string, idx: number) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  </section>
);

interface MultiLocationSummarySectionProps {
  batchSummary?: string;
  pointReports: Array<any>;
  activePointTab: 'aggregate' | number;
  setActivePointTab: (tab: 'aggregate' | number) => void;
  aggregateMetrics: any;
  periodicTrafficGenerators: string[];
}

export const MultiLocationSummarySection: React.FC<MultiLocationSummarySectionProps> = ({
  batchSummary,
  pointReports,
  activePointTab,
  setActivePointTab,
  aggregateMetrics,
  periodicTrafficGenerators,
}) => {
  if (!batchSummary && pointReports.length === 0) {
    return null;
  }

  return (
    <section className="space-y-3">
      <div className="text-xs uppercase tracking-[0.3em] text-slate-600 font-mono">Multi-Location Summary</div>
      <div className="glass-panel p-4 space-y-3 text-xs text-slate-700">
        {batchSummary && <div>{batchSummary}</div>}
        {pointReports.length > 0 && (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setActivePointTab('aggregate')}
              className={`px-3 py-1 rounded-full border text-[11px] font-semibold ${activePointTab === 'aggregate'
                ? 'border-primary bg-primary/10 text-primary'
                : 'border-white/35 bg-white/10 text-slate-600'
                }`}
            >
              Aggregate
            </button>
            {pointReports.map((point, index) => (
              <button
                key={point.job_id}
                type="button"
                onClick={() => setActivePointTab(index)}
                className={`px-3 py-1 rounded-full border text-[11px] font-semibold ${activePointTab === index
                  ? 'border-primary bg-primary/10 text-primary'
                  : 'border-white/35 bg-white/10 text-slate-600'
                  }`}
              >
                {point.location_label}
              </button>
            ))}
          </div>
        )}
        {activePointTab === 'aggregate' && aggregateMetrics && (
          <div className="grid grid-cols-2 gap-2">
            <div>Delay Reduction: {aggregateMetrics.delay_reduction_pct ?? '--'}%</div>
            <div>Accident Reduction: {aggregateMetrics.accident_reduction_pct ?? '--'}%</div>
            <div>Queue Reduction: {aggregateMetrics.queue_reduction_pct ?? '--'}%</div>
            <div>Throughput Gain: {aggregateMetrics.throughput_gain_pct ?? '--'}%</div>
          </div>
        )}
        {typeof activePointTab === 'number' && pointReports[activePointTab] && (
          <div className="space-y-1">
            <div className="text-[11px] uppercase tracking-[0.25em] text-slate-400 font-mono">
              {pointReports[activePointTab].location_label} Snapshot
            </div>
            <div>Job: {pointReports[activePointTab].job_id}</div>
            <div>Compliance: {(pointReports[activePointTab].report_meta as any)?.compliance_score ?? '--'}</div>
          </div>
        )}
        {periodicTrafficGenerators.length > 0 && (
          <div>
            <div className="text-[11px] uppercase tracking-[0.25em] text-slate-400 font-mono mb-2">Periodic Traffic Generators</div>
            <ul className="list-disc list-inside space-y-1">
              {periodicTrafficGenerators.slice(0, 6).map((entry, index) => (
                <li key={index}>{entry}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </section>
  );
};

interface ExistingConditionsSectionProps {
  calculations: any;
  selectionSummary: any;
  poiSummary: any;
}

export const ExistingConditionsSection: React.FC<ExistingConditionsSectionProps> = ({
  calculations,
  selectionSummary,
  poiSummary,
}) => (
  <section className="space-y-3">
    <div className="text-xs uppercase tracking-[0.3em] text-slate-400 font-mono">Existing Conditions</div>
    <div className="glass-panel p-4 space-y-3 text-xs text-slate-700">
      <div className="grid grid-cols-2 gap-3">
        <div><span className="font-semibold">Network Links:</span> {calculations.link_count ?? '--'}</div>
        <div><span className="font-semibold">Critical Links:</span> {calculations.critical_link_count ?? '--'}</div>
        <div><span className="font-semibold">Avg Queue:</span> {calculations.avg_queue_m ?? '--'} m</div>
        <div><span className="font-semibold">Avg Shockwave:</span> {calculations.avg_wave_speed ?? '--'} km/hr</div>
      </div>
      {selectionSummary?.nearest_junction && (
        <div>
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono mb-2">Selected Junction</div>
          <div>Junction: {selectionSummary.nearest_junction.junction_id} ({selectionSummary.nearest_junction.distance_m} m)</div>
          {selectionSummary.nearest_junction.control_type && (
            <div>Control: {selectionSummary.nearest_junction.control_type}</div>
          )}
          {selectionSummary.nearest_junction.junction_type && (
            <div>Type: {selectionSummary.nearest_junction.junction_type}</div>
          )}
        </div>
      )}
      {selectionSummary?.connected_links?.length > 0 && (
        <div>
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono mb-2">Connected Links</div>
          <div>{selectionSummary.connected_links.join(', ')}</div>
        </div>
      )}
      {poiSummary && (
        <div>
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono mb-2">Traffic Generators</div>
          <div>Total POIs: {poiSummary.total_pois ?? 0}</div>
          {Array.isArray(poiSummary.types) && poiSummary.types.length > 0 && (
            <div>Top Types: {poiSummary.types.slice(0, 6).map((item: any) => `${item.type} (${item.count})`).join(', ')}</div>
          )}
          {Array.isArray(poiSummary.assumed_impacts) && poiSummary.assumed_impacts.length > 0 && (
            <ul className="list-disc list-inside space-y-1">
              {poiSummary.assumed_impacts.slice(0, 4).map((impact: string, idx: number) => (
                <li key={idx}>{impact}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  </section>
);

interface MethodologySectionProps {
  methodologyText: string | null;
  engineStatus: any;
  locationName: string | null;
  jurisdictionLabel?: string | null;
  trafficSide?: string | null;
  designAlternatives?: Array<any>;
  vehicleMixMeta: any;
  presetRegion: any;
  sumoTuningConfig: any;
}

export const MethodologySection: React.FC<MethodologySectionProps> = ({
  methodologyText,
  engineStatus,
  locationName,
  jurisdictionLabel,
  trafficSide,
  designAlternatives,
  vehicleMixMeta,
  presetRegion,
  sumoTuningConfig,
}) => (
  <section className="space-y-3">
    <div className="text-xs uppercase tracking-[0.3em] text-slate-400 font-mono">Methodology</div>
    <div className="glass-panel p-4 space-y-3 text-xs text-slate-700">
      {methodologyText && <p className="text-xs text-slate-500">{methodologyText}</p>}
      <div className="grid grid-cols-2 gap-3">
        <div className="glass-tile p-3">
          <div className="text-[11px] text-slate-500">Physics Engine</div>
          <div className="text-sm font-semibold text-slate-700">{engineStatus.physics ?? '--'}</div>
        </div>
        <div className="glass-tile p-3">
          <div className="text-[11px] text-slate-500">SUMO Engine</div>
          <div className="text-sm font-semibold text-slate-700">{engineStatus.sumo ?? '--'}</div>
        </div>
      </div>
      {(jurisdictionLabel || trafficSide) && (
        <div className="space-y-1">
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono">Jurisdiction</div>
          {jurisdictionLabel && <div>Jurisdiction: {jurisdictionLabel}</div>}
          {trafficSide && <div>Driving Side: {trafficSide === 'left' ? 'Left-hand (LHT)' : trafficSide === 'right' ? 'Right-hand (RHT)' : trafficSide}</div>}
        </div>
      )}
      {Array.isArray(designAlternatives) && designAlternatives.length > 0 && (
        <div className="space-y-1">
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono">Design Support</div>
          <div className="text-xs text-slate-600">
            {(() => {
              const sorted = [...designAlternatives].sort((a, b) => (b?.composite_score ?? -1) - (a?.composite_score ?? -1));
              const top = sorted[0];
              const level = top?.design_metadata?.support_level ?? top?.design_metadata?.supportLevel ?? '--';
              const name = top?.design_metadata?.display_name ?? top?.junction_type ?? 'Top Candidate';
              return `Top candidate: ${name} (${level})`;
            })()}
          </div>
          <div className="text-[11px] text-slate-500">Legend: SUMO_MUTABLE (simulated), PARAMETRIC_APPROX (estimated), SVG_ONLY (visual only)</div>
        </div>
      )}
      {(locationName || vehicleMixMeta || sumoTuningConfig) && (
        <div className="space-y-1">
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono">SUMO Inputs</div>
          {locationName && <div>Location: {locationName}</div>}
          {vehicleMixMeta?.state_code && <div>Vehicle Mix: RTO ({vehicleMixMeta.state_code})</div>}
          {!vehicleMixMeta?.state_code && <div>Vehicle Mix: Default {presetRegion === 'Global' ? 'Global' : 'Indian'} mix (fallback)</div>}
          {vehicleMixMeta?.heavy_vehicle_split && (
            <div>Heavy Split: Bus {vehicleMixMeta.heavy_vehicle_split.bus_pct ?? '--'}% / Truck {vehicleMixMeta.heavy_vehicle_split.truck_pct ?? '--'}%</div>
          )}
          {presetRegion && <div>Preset Region: {presetRegion}</div>}
          {sumoTuningConfig?.enabled ? (
            <div>SUMO Tuning: Custom ({sumoTuningConfig.use_defaults ? 'with standards fallback' : 'override only'})</div>
          ) : (
            <div>SUMO Tuning: Baseline presets (auto)</div>
          )}
        </div>
      )}
    </div>
  </section>
);
