import React from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { ChevronDown, Download } from 'lucide-react';
import { useCorridorStore } from '../../stores/useCorridorStore';
import { buildApiUrl } from '../../lib/api';
import {
  ExistingConditionsSection,
  MethodologySection,
  MultiLocationSummarySection,
  StudyContextSection,
} from './report-panel/overview-sections';
import {
  ComparativeImpactSection,
  RecommendationsSection,
  SafetyResultsSection,
  ScenarioDesignSection,
  PhysicsResultsSection,
  SimulationResultsSection,
} from './report-panel/results-sections';
import {
  AppendicesSection,
  ImplementationSection,
} from './report-panel/planning-sections';

interface ReportPanelProps {
  collapsed?: boolean;
}

export const ReportPanel: React.FC<ReportPanelProps> = ({ collapsed: _externalCollapsed }) => {
  const {
    reportData,
    reportMeta,
    activeJobId,
    batchAggregateReportData,
    consolidatedReportMeta,
    analysisStatus,
    beforeAfterMode,
    setBeforeAfterMode,
  } = useCorridorStore();

  const [activeTab, setActiveTab] = React.useState<'throughput' | 'safety' | 'balanced'>('balanced');
  const [isCollapsed, setIsCollapsed] = React.useState(true);
  const [activePointTab, setActivePointTab] = React.useState<'aggregate' | number>('aggregate');

  React.useEffect(() => {
    if (analysisStatus === 'completed' && (reportData || reportMeta)) {
      setIsCollapsed(false);
    }
  }, [analysisStatus, reportData, reportMeta]);

  const recommendationSets = reportData?.recommendation_sets || {};
  const activeRecs = recommendationSets[activeTab] || [];
  const impact = reportData?.impact_summary || {};
  const aggregateMetrics = batchAggregateReportData?.metrics || null;
  const effectiveImpact = {
    delay_reduction_pct: aggregateMetrics?.delay_reduction_pct ?? impact.delay_reduction_pct,
    accident_reduction_pct: aggregateMetrics?.accident_reduction_pct ?? impact.accident_reduction_pct,
    queue_reduction_pct: aggregateMetrics?.queue_reduction_pct ?? impact.queue_reduction_pct,
    throughput_gain_pct: aggregateMetrics?.throughput_gain_pct ?? impact.throughput_gain_pct,
  };
  const pointReports = batchAggregateReportData?.point_reports || [];
  const isMultiPoint = pointReports.length > 1;

  React.useEffect(() => {
    if (!pointReports.length) {
      setActivePointTab('aggregate');
      return;
    }
    if (activePointTab === 'aggregate') return;
    if (typeof activePointTab === 'number' && !pointReports[activePointTab]) {
      setActivePointTab('aggregate');
    }
  }, [activePointTab, pointReports]);

  const beforeMetrics = reportData?.before_metrics || {};
  const afterMetrics = reportData?.after_metrics || {};
  const cost = reportData?.cost_summary || {};
  const validation = reportData?.validation_plan || {};
  const engineStatus = reportData?.engine_status || {};
  const dataOrigin = reportData?.data_origin || {};
  const externalData = reportData?.external_data || null;
  const sumoMetrics = reportData?.sumo_metrics || null;
  const sumoConfig = reportData?.sumo_scenarios?.config || null;
  const sumoRuns = reportData?.sumo_scenarios?.runs || [];
  const poiSummary = reportData?.poi_summary || null;
  const selectionSummary = reportData?.selection_summary || null;
  const studyObjectives = reportData?.study_objectives || [];
  const scopeLimitations = reportData?.scope_limitations || [];
  const scenarioDesign = reportData?.scenario_design || [];
  const stakeholderImpacts = reportData?.stakeholder_impacts || [];
  const monitoringPlan = reportData?.monitoring_plan || [];
  const sensitivityAnalysis = reportData?.sensitivity_analysis || [];
  const uncertaintyNotes = reportData?.uncertainty_notes || [];
  const riskPoints = reportData?.accident_risk_points || [];
  const riskTableNote = reportData?.risk_table_note || null;
  const libraryHits = reportData?.library_hits || [];
  const jurisdictionLabel = reportData?.jurisdiction_label || null;
  const trafficSide = reportData?.traffic_side || null;
  const designAlternatives = reportData?.design_alternatives || [];
  const vehicleMixMeta = sumoConfig?.vehicle_mix_meta || null;
  const presetRegion = sumoConfig?.preset_region || null;
  const locationName = reportData?.location_name || null;
  const methodologyText = reportData?.methodology_text || null;
  const sumoTuningConfig = sumoConfig?.sumo_tuning || null;
  const calculations = reportData?.calculations || {};
  const geometrySvgs = reportData?.geometry_svgs || {};
  const geometryEntries = Object.entries(geometrySvgs).sort((a, b) => {
    const aExisting = a[0].includes('existing');
    const bExisting = b[0].includes('existing');
    if (aExisting !== bExisting) {
      return aExisting ? -1 : 1;
    }
    return a[0].localeCompare(b[0]);
  });
  const center = selectionSummary?.center || null;
  const centerLabel = typeof center?.lat === 'number' && typeof center?.lon === 'number'
    ? `${center.lat.toFixed(4)}, ${center.lon.toFixed(4)}`
    : '--';
  const sumoLogTail = sumoRuns.find((row: any) => row.log_tail)?.log_tail;

  const pdfUrl = reportMeta?.pdf_url || (activeJobId ? `/api/v1/results/${activeJobId}/pdf` : undefined);
  const masterPdfUrl = consolidatedReportMeta?.pdf_url || undefined;
  const effectivePdfUrl = isMultiPoint ? (masterPdfUrl || pdfUrl) : pdfUrl;
  const complianceScore = reportMeta?.compliance_score;
  const batchSummary = batchAggregateReportData?.summary;
  const periodicTrafficGenerators = batchAggregateReportData?.periodic_traffic_generators || [];

  const handleDownloadSvg = React.useCallback((svgKey: string) => {
    if (!activeJobId) return;
    const url = buildApiUrl(`/api/v1/results/${activeJobId}/svg/${encodeURIComponent(svgKey)}`);
    window.open(url, '_blank');
  }, [activeJobId]);

  const handleDownloadDxf = React.useCallback((drawingKey: string) => {
    if (!activeJobId) return;
    const url = buildApiUrl(`/api/v1/results/${activeJobId}/dxf/${encodeURIComponent(drawingKey)}`);
    window.open(url, '_blank');
  }, [activeJobId]);

  const preferredDrawingKey = React.useMemo(() => {
    const proposed = geometryEntries.find(([key]) => !key.includes('existing'))?.[0];
    return proposed || geometryEntries[0]?.[0] || null;
  }, [geometryEntries]);

  return (
    <motion.div
      className="surface-panel text-slate-900 w-[360px] max-w-[90vw] max-h-[calc(100vh-180px)] flex flex-col overflow-hidden min-h-0"
      initial={false}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.6 }}
    >
      <div className="p-5 border-b border-white/40">
        <div className="text-xs uppercase tracking-[0.3em] text-slate-600 font-mono">Report</div>
        <div className="flex items-center justify-between gap-3">
          <h3 className="text-lg font-display font-semibold">Engineering Summary</h3>
          <div className="flex items-center gap-2">
            <div className="text-xs font-mono text-slate-700">{analysisStatus.toUpperCase()}</div>
            <span className="surface-chip text-slate-700">Score {complianceScore ?? '--'}</span>
            <button
              onClick={() => setIsCollapsed((prev) => !prev)}
              className="h-8 w-8 rounded-full border border-white/60 bg-white/60 text-slate-500 hover:text-slate-700 transition"
              aria-label={isCollapsed ? 'Expand panel' : 'Collapse panel'}
            >
              <motion.span
                className="flex items-center justify-center"
                animate={{ rotate: isCollapsed ? -90 : 0 }}
                transition={{ type: 'spring', stiffness: 240, damping: 22 }}
              >
                <ChevronDown size={16} />
              </motion.span>
            </button>
          </div>
        </div>
        {jurisdictionLabel && (
          <div className="text-[11px] text-slate-600 mt-1 font-mono">Jurisdiction: {jurisdictionLabel}</div>
        )}
        {reportMeta?.summary && (
          <p className="text-xs text-slate-700 mt-2 line-clamp-3">{reportMeta.summary}</p>
        )}
      </div>

      <AnimatePresence initial={false}>
        {!isCollapsed && (
          <motion.div
            key="report-body"
            className="flex-1 flex flex-col min-h-0"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.25 }}
          >
            <div className="flex-1 overflow-y-auto panel-scroll p-5 pr-4 space-y-8">
              <StudyContextSection
                locationName={locationName}
                center={center}
                centerLabel={centerLabel}
                dataOrigin={dataOrigin}
                studyObjectives={studyObjectives}
                scopeLimitations={scopeLimitations}
              />

              <MultiLocationSummarySection
                batchSummary={batchSummary}
                pointReports={pointReports}
                activePointTab={activePointTab}
                setActivePointTab={setActivePointTab}
                aggregateMetrics={aggregateMetrics}
                periodicTrafficGenerators={periodicTrafficGenerators}
              />

              <ExistingConditionsSection
                calculations={calculations}
                selectionSummary={selectionSummary}
                poiSummary={poiSummary}
              />

              <MethodologySection
                methodologyText={methodologyText}
                engineStatus={engineStatus}
                locationName={locationName}
                jurisdictionLabel={jurisdictionLabel}
                trafficSide={trafficSide}
                designAlternatives={designAlternatives}
                vehicleMixMeta={vehicleMixMeta}
                presetRegion={presetRegion}
                sumoTuningConfig={sumoTuningConfig}
              />

              <ScenarioDesignSection scenarioDesign={scenarioDesign} />
              <SimulationResultsSection sumoMetrics={sumoMetrics} sumoRuns={sumoRuns} />
              <PhysicsResultsSection calculations={calculations} selectionSummary={selectionSummary} />
              <SafetyResultsSection riskTableNote={riskTableNote} riskPoints={riskPoints} />

              <ComparativeImpactSection
                effectiveImpact={effectiveImpact}
                beforeAfterMode={beforeAfterMode}
                setBeforeAfterMode={setBeforeAfterMode}
                beforeMetrics={beforeMetrics}
                afterMetrics={afterMetrics}
              />

              <RecommendationsSection
                activeTab={activeTab}
                setActiveTab={setActiveTab}
                activeRecs={activeRecs}
                libraryHits={libraryHits}
              />

              <ImplementationSection
                cost={cost}
                validation={validation}
                monitoringPlan={monitoringPlan}
                stakeholderImpacts={stakeholderImpacts}
              />

              <AppendicesSection
                geometryEntries={geometryEntries}
                externalData={externalData}
                sumoLogTail={sumoLogTail}
                sensitivityAnalysis={sensitivityAnalysis}
                uncertaintyNotes={uncertaintyNotes}
              />
            </div>

            <div className="p-4 border-t border-white/40">
              <button
                disabled={!effectivePdfUrl}
                onClick={() => effectivePdfUrl && window.open(effectivePdfUrl, '_blank')}
                className="w-full py-2.5 rounded-xl font-semibold flex items-center justify-center gap-2 disabled:opacity-50 border border-blue-300/60 bg-gradient-to-b from-blue-400 to-blue-500 text-white shadow-[0_14px_24px_rgba(37,99,235,0.28)]"
              >
                <Download size={16} /> {isMultiPoint ? 'Report: Master PDF' : 'Report: Detailed PDF'}
              </button>
              {activeJobId && preferredDrawingKey && (
                <button
                  type="button"
                  onClick={() => handleDownloadDxf(preferredDrawingKey)}
                  className="mt-2 w-full py-2 rounded-xl font-semibold flex items-center justify-center gap-2 border border-white/60 bg-white/80 text-slate-700 hover:bg-white transition"
                >
                  <Download size={16} /> Download DXF: {preferredDrawingKey}
                </button>
              )}
              {activeJobId && geometryEntries.length > 0 && (
                <div className="mt-2 grid grid-cols-1 gap-1">
                  {geometryEntries.slice(0, 4).map(([key]) => (
                    <button
                      key={key}
                      type="button"
                      className="text-[11px] rounded-lg border border-white/50 bg-white/70 px-2 py-1 text-slate-700 hover:bg-white/90"
                      onClick={() => handleDownloadSvg(key)}
                    >
                      <Download size={12} className="inline mr-1" />
                      Download SVG: {key}
                    </button>
                  ))}
                </div>
              )}
              {isMultiPoint && pointReports.some((point: any) => point?.report_meta?.pdf_url) && (
                <div className="mt-2 text-[11px] text-slate-500 space-y-1">
                  {pointReports.map((point: any) => (
                    <div key={point.job_id}>
                      {point.location_label}:{' '}
                      <button
                        type="button"
                        className="underline underline-offset-2 text-primary"
                        onClick={() => point?.report_meta?.pdf_url && window.open(point.report_meta.pdf_url, '_blank')}
                      >
                        per-point PDF
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
};
