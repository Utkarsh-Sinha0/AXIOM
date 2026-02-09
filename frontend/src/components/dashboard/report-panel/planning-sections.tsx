import React from 'react';

interface ImplementationSectionProps {
  cost: any;
  validation: any;
  monitoringPlan: string[];
  stakeholderImpacts: string[];
}

export const ImplementationSection: React.FC<ImplementationSectionProps> = ({
  cost,
  validation,
  monitoringPlan,
  stakeholderImpacts,
}) => (
  <section className="space-y-3">
    <div className="text-xs uppercase tracking-[0.3em] text-slate-400 font-mono">Implementation Planning</div>
    <div className="glass-panel p-4 space-y-3 text-xs text-slate-700">
      <div className="grid grid-cols-2 gap-3">
        <div>Trial Cost: Rs {cost.trial_cost ?? '--'}</div>
        <div>Permanent Cost: Rs {cost.permanent_cost ?? '--'}</div>
        <div>B/C Ratio: {cost.benefit_cost_ratio ?? '--'}</div>
        <div>Payback: {cost.payback_years ?? '--'} yrs</div>
      </div>
      {validation?.phases && (
        <div>
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono mb-2">Validation Phases</div>
          {validation.phases.slice(0, 3).map((phase: any) => (
            <div key={phase.phase_number} className="text-xs text-slate-700">
              <strong>Phase {phase.phase_number}:</strong> {phase.name} (Days {phase.start_day}-{phase.end_day})
            </div>
          ))}
        </div>
      )}
      {monitoringPlan.length > 0 && (
        <div>
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono mb-2">Monitoring Plan</div>
          <ul className="list-disc list-inside space-y-1">
            {monitoringPlan.map((item: string, idx: number) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      )}
      {stakeholderImpacts.length > 0 && (
        <div>
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono mb-2">Stakeholder Impacts</div>
          <ul className="list-disc list-inside space-y-1">
            {stakeholderImpacts.map((item: string, idx: number) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  </section>
);

interface AppendicesSectionProps {
  geometryEntries: Array<[string, unknown]>;
  externalData: any;
  sumoLogTail: string | undefined;
  sensitivityAnalysis: string[];
  uncertaintyNotes: string[];
}

export const AppendicesSection: React.FC<AppendicesSectionProps> = ({
  geometryEntries,
  externalData,
  sumoLogTail,
  sensitivityAnalysis,
  uncertaintyNotes,
}) => (
  <section className="space-y-3">
    <div className="text-xs uppercase tracking-[0.3em] text-slate-400 font-mono">Appendices</div>
    <div className="glass-panel p-4 space-y-3 text-xs text-slate-700">
      {geometryEntries.length > 0 && (
        <div className="space-y-3">
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono">Geometry Designs</div>
          {geometryEntries.slice(0, 3).map(([key, svg]) => (
            <div key={key} className="glass-tile p-3">
              <div className="text-[11px] text-slate-500 font-mono mb-2">{key}</div>
              <div
                className="w-full overflow-hidden rounded-lg border border-white/35 bg-white/60 p-2 [&_svg]:w-full [&_svg]:h-auto"
                dangerouslySetInnerHTML={{ __html: String(svg) }}
              />
            </div>
          ))}
        </div>
      )}
      {externalData && (
        <div className="space-y-1">
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono">External Snapshot</div>
          {externalData.avg_speed_kph && <div>Traffic Speed: {externalData.avg_speed_kph} km/h</div>}
          {externalData.weather && (
            <div>Weather: {externalData.weather.temperature_c ?? '--'} C, wind {externalData.weather.wind_speed_kph ?? '--'} km/h</div>
          )}
          {externalData.summary && <div className="text-[11px] text-slate-500">{externalData.summary}</div>}
        </div>
      )}
      {sumoLogTail && (
        <div className="space-y-1">
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono">SUMO Log Tail</div>
          <div className="text-[11px] text-slate-500 whitespace-pre-wrap">{sumoLogTail}</div>
        </div>
      )}
      {sensitivityAnalysis.length > 0 && (
        <div>
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono mb-2">Sensitivity Analysis</div>
          <ul className="list-disc list-inside space-y-1">
            {sensitivityAnalysis.map((item: string, idx: number) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      )}
      {uncertaintyNotes.length > 0 && (
        <div>
          <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono mb-2">Uncertainty Notes</div>
          <ul className="list-disc list-inside space-y-1">
            {uncertaintyNotes.map((item: string, idx: number) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  </section>
);
