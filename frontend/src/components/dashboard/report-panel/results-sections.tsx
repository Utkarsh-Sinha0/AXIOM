import React from 'react';
import { Scale, Shield, Zap } from 'lucide-react';
import { HoverInfo } from '../../shared/HoverInfo';

interface ScenarioDesignSectionProps {
  scenarioDesign: any[];
}

export const ScenarioDesignSection: React.FC<ScenarioDesignSectionProps> = ({ scenarioDesign }) => (
  <section className="space-y-3">
    <div className="text-xs uppercase tracking-[0.3em] text-slate-400 font-mono">Scenario Design</div>
    <div className="glass-panel p-4 space-y-2 text-xs text-slate-700">
      {scenarioDesign.length === 0 && <div>No scenarios were configured.</div>}
      {scenarioDesign.map((scenario: any) => (
        <div key={scenario.scenario} className={`glass-tile p-3 ${scenario.selected ? 'border-primary/60' : ''}`}>
          <div className="text-xs font-semibold text-slate-700">{scenario.label}</div>
          <div className="text-[11px] text-slate-500">{scenario.rationale}</div>
          {scenario.selected && <div className="text-[11px] text-primary font-semibold mt-1">Selected</div>}
        </div>
      ))}
    </div>
  </section>
);

interface SimulationResultsSectionProps {
  sumoMetrics: any;
  sumoRuns: any[];
}

export const SimulationResultsSection: React.FC<SimulationResultsSectionProps> = ({ sumoMetrics, sumoRuns }) => (
  <section className="space-y-3">
    <div className="text-xs uppercase tracking-[0.3em] text-slate-400 font-mono">Results - Simulation</div>
    <div className="glass-panel p-4 space-y-3 text-xs text-slate-700">
      {sumoMetrics && (
        <div className="grid grid-cols-2 gap-3">
          <div>Avg Speed: {sumoMetrics.avg_speed_kph ?? '--'} km/h</div>
          <div>Avg Delay: {sumoMetrics.avg_delay_sec ?? '--'} sec</div>
          <div>LOS: {sumoMetrics.los_grade ?? '--'}</div>
          <div>Trips: {sumoMetrics.completed_trips ?? '--'} / {sumoMetrics.total_trips ?? '--'}</div>
        </div>
      )}
      {sumoRuns.length > 0 ? (
        <div className="space-y-2">
          {sumoRuns.map((row: any) => (
            <div key={row.scenario} className="glass-tile p-3">
              <div className="text-xs font-semibold text-slate-700">{row.label || row.scenario}</div>
              <div className="grid grid-cols-2 gap-2 text-[11px] text-slate-500 mt-1">
                <div>Speed: {row.avg_speed_kph ?? '--'} km/h</div>
                <div>Delay: {row.avg_delay_sec ?? '--'} s</div>
                <div>Throughput: {row.throughput_vph ?? '--'} vph</div>
                <div>LOS: {row.los_grade ?? '--'}</div>
                <div>Delay Delta: {row.delay_reduction_pct ?? '--'}%</div>
                <div>Flow Delta: {row.throughput_gain_pct ?? '--'}%</div>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="text-xs text-slate-400">SUMO scenario results will appear after simulation completes.</div>
      )}
    </div>
  </section>
);

interface PhysicsResultsSectionProps {
  calculations: any;
  selectionSummary: any;
}

export const PhysicsResultsSection: React.FC<PhysicsResultsSectionProps> = ({ calculations, selectionSummary }) => (
  <section className="space-y-3">
    <div className="text-xs uppercase tracking-[0.3em] text-slate-400 font-mono">Results - Physics</div>
    <div className="glass-panel p-4 space-y-2 text-xs text-slate-700">
      <div>Critical Links: {calculations.critical_link_count ?? '--'}</div>
      <div>Average Shockwave Speed: {calculations.avg_wave_speed ?? '--'} km/hr</div>
      <div>Average Queue Length: {calculations.avg_queue_m ?? '--'} m</div>
      {selectionSummary?.critical_links?.length > 0 && (
        <div>
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono mb-2">Critical Link IDs</div>
          <div>{selectionSummary.critical_links.join(', ')}</div>
        </div>
      )}
    </div>
  </section>
);

interface SafetyResultsSectionProps {
  riskTableNote: string | null;
  riskPoints: any[];
}

export const SafetyResultsSection: React.FC<SafetyResultsSectionProps> = ({ riskTableNote, riskPoints }) => (
  <section className="space-y-3">
    <div className="text-xs uppercase tracking-[0.3em] text-slate-400 font-mono">Results - Safety & Risk</div>
    <div className="glass-panel p-4 space-y-2 text-xs text-slate-700">
      {riskTableNote && <div className="text-[11px] text-slate-400">{riskTableNote}</div>}
      {riskPoints.length === 0 && <div className="text-xs text-slate-400">No risk points recorded.</div>}
      {riskPoints.slice(0, 6).map((point: any, idx: number) => (
        <div key={point.id || idx} className="glass-tile p-3">
          <div className="text-xs font-semibold text-slate-700">R{idx + 1} ({point.id}) - {point.severity}</div>
          <div className="text-[11px] text-slate-500">{point.classification}</div>
          <div className="grid grid-cols-2 gap-2 text-[11px] text-slate-500 mt-1">
            <div>Before Severity: {point.before_severity ?? point.severity ?? '--'}</div>
            <div>After Severity: {point.after_severity ?? point.severity ?? '--'}</div>
            <div>Before: {point.before_risk ?? '--'}</div>
            <div>After: {point.after_risk ?? '--'}</div>
            <div>Reduction: {point.reduction_pct ?? '--'}%</div>
            <div>Users: {point.at_risk_users?.join(', ') ?? '--'}</div>
          </div>
          {point.evidence?.length > 0 && (
            <div className="text-[11px] text-slate-400 mt-2">Evidence: {point.evidence.join(', ')}</div>
          )}
        </div>
      ))}
    </div>
  </section>
);

interface ComparativeImpactSectionProps {
  effectiveImpact: any;
  beforeAfterMode: 'before' | 'after';
  setBeforeAfterMode: (mode: 'before' | 'after') => void;
  beforeMetrics: any;
  afterMetrics: any;
}

export const ComparativeImpactSection: React.FC<ComparativeImpactSectionProps> = ({
  effectiveImpact,
  beforeAfterMode,
  setBeforeAfterMode,
  beforeMetrics,
  afterMetrics,
}) => (
  <section className="space-y-3">
    <div className="text-xs uppercase tracking-[0.3em] text-slate-400 font-mono">Comparative Impact Summary</div>
    <div className="glass-panel p-4 space-y-3">
      <div className="grid grid-cols-2 gap-3">
        <div className="glass-tile p-3">
          <div className="text-xs text-slate-500">Delay Reduction</div>
          <div className="text-lg font-semibold text-primary">{effectiveImpact.delay_reduction_pct ?? '--'}%</div>
        </div>
        <div className="glass-tile p-3">
          <div className="text-xs text-slate-500">Accident Reduction</div>
          <div className="text-lg font-semibold text-secondary">{effectiveImpact.accident_reduction_pct ?? '--'}%</div>
        </div>
        <div className="glass-tile p-3">
          <div className="text-xs text-slate-500">Queue Reduction</div>
          <div className="text-lg font-semibold text-success">{effectiveImpact.queue_reduction_pct ?? '--'}%</div>
        </div>
        <div className="glass-tile p-3">
          <div className="text-xs text-slate-500">Throughput Gain</div>
          <div className="text-lg font-semibold text-amber-600">{effectiveImpact.throughput_gain_pct ?? '--'}%</div>
        </div>
      </div>

      <HoverInfo
        title="Before/After toggle"
        status={`Current: ${beforeAfterMode === 'before' ? 'Before' : 'After'}`}
        description="Switches the map overlay between baseline conditions and the selected scenario."
        example="Use After to view reduced risk points and adjusted heatmaps."
        positionClassName="top-full left-0 mt-2"
      >
        <div className="flex gap-2 rounded-2xl bg-white/16 p-1 border border-white/35 backdrop-blur-xl">
          <button
            onClick={() => setBeforeAfterMode('before')}
            className={`flex-1 py-2 rounded-xl text-xs font-semibold transition-colors ${beforeAfterMode === 'before'
              ? 'bg-white/70 shadow-card text-slate-800'
              : 'text-slate-500'
              }`}
          >
            Before
          </button>
          <button
            onClick={() => setBeforeAfterMode('after')}
            className={`flex-1 py-2 rounded-xl text-xs font-semibold transition-colors ${beforeAfterMode === 'after'
              ? 'bg-white/70 shadow-card text-slate-800'
              : 'text-slate-500'
              }`}
          >
            After
          </button>
        </div>
      </HoverInfo>

      <div className="grid grid-cols-2 gap-3 text-xs text-slate-700">
        <div className="glass-tile p-3">
          <div className="text-[11px] text-slate-500">Before Delay</div>
          <div className="text-sm font-semibold text-slate-700">{beforeMetrics.delay_sec ?? '--'} sec</div>
        </div>
        <div className="glass-tile p-3">
          <div className="text-[11px] text-slate-500">After Delay</div>
          <div className="text-sm font-semibold text-slate-700">{afterMetrics.delay_sec ?? '--'} sec</div>
        </div>
        <div className="glass-tile p-3">
          <div className="text-[11px] text-slate-500">Before Queue</div>
          <div className="text-sm font-semibold text-slate-700">{beforeMetrics.queue_m ?? '--'} m</div>
        </div>
        <div className="glass-tile p-3">
          <div className="text-[11px] text-slate-500">After Queue</div>
          <div className="text-sm font-semibold text-slate-700">{afterMetrics.queue_m ?? '--'} m</div>
        </div>
        <div className="glass-tile p-3">
          <div className="text-[11px] text-slate-500">Before LOS</div>
          <div className="text-sm font-semibold text-slate-700">{beforeMetrics.los ?? '--'}</div>
        </div>
        <div className="glass-tile p-3">
          <div className="text-[11px] text-slate-500">After LOS</div>
          <div className="text-sm font-semibold text-slate-700">{afterMetrics.los ?? '--'}</div>
        </div>
      </div>
    </div>
  </section>
);

interface RecommendationsSectionProps {
  activeTab: 'throughput' | 'safety' | 'balanced';
  setActiveTab: (tab: 'throughput' | 'safety' | 'balanced') => void;
  activeRecs: any[];
  libraryHits: any[];
}

export const RecommendationsSection: React.FC<RecommendationsSectionProps> = ({
  activeTab,
  setActiveTab,
  activeRecs,
  libraryHits,
}) => (
  <section className="space-y-3">
    <div className="text-xs uppercase tracking-[0.3em] text-slate-400 font-mono">Recommendations</div>
    <div className="glass-panel p-4 space-y-3">
      <div className="flex gap-2 rounded-2xl bg-white/16 p-1 border border-white/35 backdrop-blur-xl">
        <button
          onClick={() => setActiveTab('safety')}
          className={`flex-1 py-2 rounded-xl text-xs font-semibold ${activeTab === 'safety' ? 'bg-white shadow-card text-success' : 'text-slate-500'}`}
        >
          <Shield size={14} className="inline mr-1" /> Safety
        </button>
        <button
          onClick={() => setActiveTab('balanced')}
          className={`flex-1 py-2 rounded-xl text-xs font-semibold ${activeTab === 'balanced' ? 'bg-white shadow-card text-primary' : 'text-slate-500'}`}
        >
          <Scale size={14} className="inline mr-1" /> Balanced
        </button>
        <button
          onClick={() => setActiveTab('throughput')}
          className={`flex-1 py-2 rounded-xl text-xs font-semibold ${activeTab === 'throughput' ? 'bg-white shadow-card text-secondary' : 'text-slate-500'}`}
        >
          <Zap size={14} className="inline mr-1" /> Flow
        </button>
      </div>

      <div className="space-y-2">
        {activeRecs.length === 0 && (
          <div className="text-xs text-slate-400">Recommendations will appear after analysis completes.</div>
        )}
        {activeRecs.map((rec: any) => (
          <div key={rec.id} className="glass-tile p-3">
            <div className="text-xs font-mono text-slate-400">{rec.priority_label || rec.priority}</div>
            <div className="text-sm font-semibold text-slate-800">{rec.title}</div>
            <p className="text-xs text-slate-500 mt-1">{rec.description}</p>
          </div>
        ))}
      </div>

      {libraryHits.length > 0 && (
        <div className="space-y-2">
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono">Design Library</div>
          {libraryHits.slice(0, 3).map((hit: any) => (
            <div key={hit.doc_id} className="glass-tile p-3">
              <div className="text-xs font-semibold text-slate-700">{hit.title}</div>
              <div className="text-[11px] text-slate-500 mt-1 line-clamp-3">{hit.excerpt}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  </section>
);
