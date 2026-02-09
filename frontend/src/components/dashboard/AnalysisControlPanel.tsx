import React from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { AlertCircle, ChevronDown, ChevronLeft, ChevronRight, Play } from 'lucide-react';
import { useCorridorStore } from '../../stores/useCorridorStore';
import type { SegmentOverrides } from '../../types/dashboard';
import { HoverInfo } from '../shared/HoverInfo';
import { GlassButton } from '../glass-ui';
import {
  globalScenarioTuning,
  indianScenarioTuning,
  isIndiaLocation,
} from './analysis-control/config';
import type {
  DocumentMeta,
  ScenarioKey,
  ScenarioTuningState,
  TuningValue,
} from './analysis-control/config';
import {
  buildBatchAnalysisPayload,
  buildSingleAnalysisPayload,
} from './analysis-control/payloadBuilders';
import {
  submitBatchAnalysis,
  submitSingleAnalysis,
} from './analysis-control/api';
import { AnalysisSetupSection } from './analysis-control/sections/AnalysisSetupSection';
import { DataIngestionSection } from './analysis-control/sections/DataIngestionSection';
import { SumoTuningSection } from './analysis-control/sections/SumoTuningSection';

interface NetworkPreviewData {
  links: Array<{ link_id: number; highway_type: string }>;
  junctions: Array<{ junction_id: number; degree: number }>;
  road_classes: Array<{ class: string; count: number }>;
}

interface AnalysisControlPanelProps {
  collapsed?: boolean;
}

export const AnalysisControlPanel: React.FC<AnalysisControlPanelProps> = ({ collapsed: _collapsed = false }) => {
  const {
    selectionMode,
    setSelectionMode,
    selectedPoint,
    selectedPoints,
    selectedPointMeta,
    setSelectedPoint,
    setSelectedPoints,
    setSelectedPointMeta,
    analysisRadius,
    setAnalysisRadius,
    roadType,
    setRoadType,
    roadClassFilters,
    setRoadClassFilters,
    segmentOverrides,
    setSegmentOverrides,
    userDescription,
    setUserDescription,
    calibrationId,
    setCalibrationId,
    useCalibration,
    setUseCalibration,
    analysisStatus,
    analysisRunning,
    setAnalysisRunning,
    setActiveJobId,
    setAnalysisStatus,
    setAnalysisError,
    setBatchJobIds,
    setBatchAggregateReportData,
    setConsolidatedReportMeta,
    clearAnalysisResults,
  } = useCorridorStore();

  const [datasetMode, setDatasetMode] = React.useState<'synthetic' | 'observed' | 'external'>('external');
  const [documents, setDocuments] = React.useState<DocumentMeta[]>([]);
  const [documentIds, setDocumentIds] = React.useState<string[]>([]);
  const [notesDocumentIds, setNotesDocumentIds] = React.useState<string[]>([]);
  const [peakTimings, setPeakTimings] = React.useState<string[]>([]);
  const [peakTimeRanges, setPeakTimeRanges] = React.useState<Array<{ id: string; start: string; end: string }>>([]);
  const [futureGrowth, setFutureGrowth] = React.useState(5);
  const [stateCode, setStateCode] = React.useState('');
  const [heavySplitEnabled, setHeavySplitEnabled] = React.useState(false);
  const [busShare, setBusShare] = React.useState(25);
  const [truckShare, setTruckShare] = React.useState(75);
  const [heavyPolicyMode, setHeavyPolicyMode] = React.useState<'standard' | 'night_only' | 'peak_restricted'>('standard');
  const [truckDayFactor, setTruckDayFactor] = React.useState(0.25);
  const [error, setError] = React.useState<string | null>(null);
  const isAnalyzing = analysisStatus === 'running';
  const [isCollapsed, setIsCollapsed] = React.useState(false);
  const [sumoTuningEnabled, setSumoTuningEnabled] = React.useState(true);
  const [sumoUseDefaults, setSumoUseDefaults] = React.useState(true);
  const [sumoTuningOpen, setSumoTuningOpen] = React.useState(false);
  const [scenarioTuning, setScenarioTuning] = React.useState<Record<ScenarioKey, ScenarioTuningState>>(globalScenarioTuning);
  const [autoPreset, setAutoPreset] = React.useState(true);
  const [baselineOverride, setBaselineOverride] = React.useState(false);
  const [scenarioOpen, setScenarioOpen] = React.useState<Record<ScenarioKey, boolean>>({
    baseline: false,
    safety: false,
    throughput: false,
    balanced: false,
  });
  const [regionLabel, setRegionLabel] = React.useState('Global');
  const [trafficSideOverride, setTrafficSideOverride] = React.useState<'auto' | 'left' | 'right'>('auto');
  const [includeLinkIdsInput, setIncludeLinkIdsInput] = React.useState('');
  const [excludeLinkIdsInput, setExcludeLinkIdsInput] = React.useState('');
  const [includeJunctionIdsInput, setIncludeJunctionIdsInput] = React.useState('');
  const [excludeJunctionIdsInput, setExcludeJunctionIdsInput] = React.useState('');
  const [previewLoading, setPreviewLoading] = React.useState(false);
  const [networkPreview, setNetworkPreview] = React.useState<NetworkPreviewData | null>(null);
  const [panelPinned, setPanelPinned] = React.useState(true);

  const MAX_POINTS = 5;
  const selectedPointCount = selectedPoints.length > 0 ? selectedPoints.length : (selectedPoint ? 1 : 0);

  const referencePoint = selectedPoint || selectedPoints[0] || null;
  const inferredIndia = referencePoint ? isIndiaLocation(referencePoint.lat, referencePoint.lng) : false;
  const inferredTrafficSide: 'left' | 'right' = inferredIndia ? 'left' : 'right';
  const effectiveTrafficSide: 'left' | 'right' = trafficSideOverride === 'auto' ? inferredTrafficSide : trafficSideOverride;
  const jurisdictionBadge = `${inferredIndia ? 'India' : 'Global'} (${effectiveTrafficSide === 'left' ? 'LHT' : 'RHT'})`;

  const parseNumericList = React.useCallback((value: string): number[] => {
    return value
      .split(',')
      .map((entry) => entry.trim())
      .filter((entry) => entry.length > 0)
      .map((entry) => Number(entry))
      .filter((entry) => Number.isFinite(entry));
  }, []);

  const updateSegmentOverrideInput = React.useCallback((
    key: keyof SegmentOverrides,
    rawValue: string,
  ) => {
    const ids = parseNumericList(rawValue);
    setSegmentOverrides({
      ...segmentOverrides,
      [key]: ids,
    });
  }, [parseNumericList, segmentOverrides, setSegmentOverrides]);

  React.useEffect(() => {
    if (!referencePoint) return;
    const inIndia = inferredIndia;
    setRegionLabel(inIndia ? 'India' : 'Global');
    if (autoPreset) {
      setScenarioTuning(inIndia ? indianScenarioTuning : globalScenarioTuning);
    }
  }, [referencePoint, inferredIndia, autoPreset]);

  React.useEffect(() => {
    setIncludeLinkIdsInput(segmentOverrides.include_link_ids.join(', '));
    setExcludeLinkIdsInput(segmentOverrides.exclude_link_ids.join(', '));
    setIncludeJunctionIdsInput(segmentOverrides.include_junction_ids.join(', '));
    setExcludeJunctionIdsInput(segmentOverrides.exclude_junction_ids.join(', '));
  }, [segmentOverrides]);

  React.useEffect(() => {
    let mounted = true;

    const fetchDocs = async () => {
      try {
        const response = await fetch('/api/v1/documents');
        if (!response.ok) return;
        const data = await response.json();
        if (mounted) {
          setDocuments(data || []);
        }
      } catch (_) {
        // Ignore transient document list failures.
      }
    };

    void fetchDocs();

    return () => {
      mounted = false;
    };
  }, []);

  React.useEffect(() => {
    if (!referencePoint) return;
    if (stateCode.trim()) return;

    let cancelled = false;
    const fillStateCode = async () => {
      try {
        const response = await fetch(`/api/v1/config/state-code?lat=${referencePoint.lat}&lon=${referencePoint.lng}`);
        if (!response.ok) return;
        const payload = await response.json();
        const inferred = typeof payload?.state_code === 'string' ? payload.state_code.trim().toUpperCase() : '';
        if (!cancelled && inferred) {
          setStateCode(inferred);
        }
      } catch (_) {
        // Ignore geocoding/autofill failures.
      }
    };

    void fillStateCode();
    return () => {
      cancelled = true;
    };
  }, [referencePoint, stateCode]);

  const toggleTiming = (time: string) => {
    setPeakTimings((prev) => (prev.includes(time) ? prev.filter((item) => item !== time) : [...prev, time]));
  };

  const addTimeRange = () => {
    const id = typeof crypto !== 'undefined' && 'randomUUID' in crypto ? crypto.randomUUID() : `${Date.now()}`;
    setPeakTimeRanges((prev) => [...prev, { id, start: '07:30', end: '09:00' }]);
  };

  const updateTimeRange = (id: string, field: 'start' | 'end', value: string) => {
    setPeakTimeRanges((prev) =>
      prev.map((range) => (range.id === id ? { ...range, [field]: value } : range)),
    );
  };

  const removeTimeRange = (id: string) => {
    setPeakTimeRanges((prev) => prev.filter((range) => range.id !== id));
  };

  const handleStartSelection = (mode: 'single' | 'multi') => {
    setSelectionMode(mode);
    setAnalysisError(null);
    setError(null);
    if (mode === 'single') {
      setSelectedPoint(null);
      setSelectedPoints([]);
      setSelectedPointMeta([]);
    }
  };

  const handleClearSelectedLocations = () => {
    setSelectionMode(null);
    setSelectedPoint(null);
    setSelectedPoints([]);
    setSelectedPointMeta([]);
    setAnalysisError(null);
  };

  const handleUpload = async (file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('trust_level', 'MEDIUM');

    try {
      const response = await fetch('/api/v1/documents/upload', {
        method: 'POST',
        body: formData,
      });
      if (!response.ok) {
        throw new Error('Upload failed');
      }
      const doc = await response.json();
      setDocuments((prev) => [doc, ...prev]);
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Document upload failed';
      setError(message);
    }
  };

  const updateGlobalScaling = (
    scenario: ScenarioKey,
    key: keyof ScenarioTuningState['global_scaling'],
    value: TuningValue,
  ) => {
    setAutoPreset(false);
    setScenarioTuning((prev) => ({
      ...prev,
      [scenario]: {
        ...prev[scenario],
        global_scaling: {
          ...prev[scenario].global_scaling,
          [key]: value,
        },
      },
    }));
  };

  const updateVTypeParam = (scenario: ScenarioKey, vtype: string, param: string, value: TuningValue) => {
    setAutoPreset(false);
    setScenarioTuning((prev) => ({
      ...prev,
      [scenario]: {
        ...prev[scenario],
        vtypes: {
          ...prev[scenario].vtypes,
          [vtype]: {
            ...prev[scenario].vtypes[vtype],
            [param]: value,
          },
        },
      },
    }));
  };

  const handleRunAnalysis = async () => {
    const activePoints = selectedPoints.length > 0
      ? selectedPoints.slice(0, MAX_POINTS)
      : (selectedPoint ? [selectedPoint] : []);

    if (activePoints.length === 0) {
      setError('Select a location on the map first.');
      return;
    }

    // Wipe all previous analysis results so the UI never shows stale data.
    clearAnalysisResults();

    setError(null);
    setAnalysisRunning(true);
    setAnalysisStatus('running');
    setAnalysisError(null);

    try {
      const commonInput = {
        selectedPoint: activePoints[0],
        selectedPoints: activePoints,
        selectedPointMeta,
        analysisRadius,
        roadType,
        userDescription,
        datasetMode,
        documentIds,
        notesDocumentIds,
        calibrationId,
        useCalibration,
        trafficSide: trafficSideOverride,
        peakTimings,
        peakTimeRanges,
        futureGrowth,
        stateCode,
        heavySplitEnabled,
        busShare,
        truckShare,
        heavyPolicyMode,
        truckDayFactor,
        sumoTuningEnabled,
        sumoUseDefaults,
        baselineOverride,
        scenarioTuning,
        roadClassFilters,
        segmentOverrides,
        maxPoints: MAX_POINTS,
      };

      if (activePoints.length > 1) {
        const payload = buildBatchAnalysisPayload(commonInput);
        const data = await submitBatchAnalysis(payload);
        const firstJob = data.jobs?.[0]?.job_id || null;
        setBatchJobIds(data.jobs || []);
        setBatchAggregateReportData({
          point_count: activePoints.length,
          summary: `Running synchronized analysis for ${activePoints.length} selected locations.`,
          metrics: {
            delay_reduction_pct: null,
            accident_reduction_pct: null,
            queue_reduction_pct: null,
            throughput_gain_pct: null,
          },
          periodic_traffic_generators: [],
          point_reports: [],
        });
        setActiveJobId(firstJob);
      } else {
        const payload = buildSingleAnalysisPayload(commonInput);
        const data = await submitSingleAnalysis(payload);
        setBatchJobIds([]);
        setBatchAggregateReportData(null);
        setConsolidatedReportMeta(null);
        setActiveJobId(data.job_id);
      }

      setAnalysisStatus('running');
      setError(null);
    } catch (err: unknown) {
      const errorMessage = err instanceof Error
        ? err.message
        : 'Failed to start analysis. Please check your network connection and try again.';
      setError(errorMessage);
      setAnalysisStatus('failed');
      setAnalysisError(errorMessage);
      setAnalysisRunning(false);
    }
  };

  const handleLoadNetworkPreview = async () => {
    const previewPoint = selectedPoint || selectedPoints[0];
    if (!previewPoint) {
      setError('Select at least one location before loading network preview.');
      return;
    }
    setPreviewLoading(true);
    setError(null);
    try {
      const response = await fetch('/api/v1/network/preview', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
        },
        body: JSON.stringify({
          lat: previewPoint.lat,
          lon: previewPoint.lng,
          radius_m: analysisRadius,
          road_type: roadType,
          road_class_filters: roadClassFilters,
        }),
      });
      if (!response.ok) {
        const text = await response.text();
        throw new Error(text || `Preview failed (${response.status})`);
      }
      const data = await response.json();
      setNetworkPreview({
        links: data.links || [],
        junctions: data.junctions || [],
        road_classes: data.road_classes || [],
      });
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Failed to load network preview.';
      setError(message);
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleBusShareChange = (value: number) => {
    const bounded = Math.max(0, Math.min(100, value));
    setBusShare(bounded);
    setTruckShare(Math.max(0, 100 - bounded));
  };

  const handleResetDetectedDefaults = () => {
    const referencePoint = selectedPoint || selectedPoints[0];
    if (!referencePoint) return;
    const inIndia = isIndiaLocation(referencePoint.lat, referencePoint.lng);
    setScenarioTuning(inIndia ? indianScenarioTuning : globalScenarioTuning);
    setAutoPreset(true);
  };

  const handleUploadPointGeoJson = async (pointIndex: number, file: File) => {
    try {
      const text = await file.text();
      const parsed = JSON.parse(text);
      if (!parsed || parsed.type !== 'FeatureCollection' || !Array.isArray(parsed.features)) {
        throw new Error('GeoJSON must be a FeatureCollection.');
      }
      if (parsed.features.length > 200) {
        throw new Error('GeoJSON supports up to 200 features.');
      }
      if (file.size > 5 * 1024 * 1024) {
        throw new Error('GeoJSON file exceeds 5 MB limit.');
      }

      const next = selectedPointMeta.map((meta, index) => {
        if (index !== pointIndex) return meta;
        return {
          ...meta,
          geometry_geojson: parsed,
          geometry_mode: 'geojson_exact' as const,
        };
      });
      setSelectedPointMeta(next);
      setError(null);
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Failed to parse GeoJSON.';
      setError(message);
    }
  };

  const handleClearPointGeoJson = (pointIndex: number) => {
    const next = selectedPointMeta.map((meta, index) => {
      if (index !== pointIndex) return meta;
      return {
        ...meta,
        geometry_geojson: undefined,
        geometry_mode: 'osm_radius' as const,
      };
    });
    setSelectedPointMeta(next);
  };

  return (
    <motion.div
      className="relative flex items-start"
      initial={false}
      animate={{ opacity: 1, x: 0 }}
      transition={{ type: 'spring', stiffness: 160, damping: 22 }}
    >
      <button
        type="button"
        onClick={() => setPanelPinned((prev) => !prev)}
        className="pointer-events-auto mr-2 mt-24 h-11 w-8 rounded-2xl border border-white/60 bg-white/70 text-slate-600 shadow-[0_10px_22px_rgba(15,23,42,0.15)] backdrop-blur-xl"
        aria-label={panelPinned ? 'Slide panel left' : 'Slide panel in'}
      >
        {panelPinned ? <ChevronLeft size={16} className="mx-auto" /> : <ChevronRight size={16} className="mx-auto" />}
      </button>
      <motion.div
        className={`surface-panel text-slate-900 w-[340px] max-w-[88vw] overflow-hidden min-h-0 ${isAnalyzing ? 'pointer-events-none opacity-90' : ''}`}
        initial={false}
        animate={{ x: panelPinned ? 0 : -300 }}
        transition={{ type: 'spring', stiffness: 180, damping: 24 }}
      >
        <div className="px-6 pt-5 pb-4 flex items-center justify-between border-b border-white/40">
          <div>
            <div className="text-xs uppercase tracking-[0.3em] text-slate-500 font-mono">Setup</div>
            <h2 className="text-lg font-display font-semibold text-slate-900">Scenario Input</h2>
            <div className="text-[11px] text-slate-500 mt-1">Fields marked * strongly improve accuracy.</div>
          </div>
          <div className="flex items-center gap-2">
            <div className="surface-chip text-primary">Live</div>
            <div className="surface-chip text-slate-500">{regionLabel} Preset</div>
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

        <AnimatePresence initial={false}>
          {!isCollapsed && (
            <motion.div
              className="p-6 space-y-6 overflow-y-auto panel-scroll max-h-[calc(100vh-210px)]"
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: 'auto', opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              transition={{ duration: 0.25 }}
            >
              <AnalysisSetupSection
                selectionMode={selectionMode}
                maxPoints={MAX_POINTS}
                selectedPoint={selectedPoint}
                selectedPoints={selectedPoints}
                selectedPointMeta={selectedPointMeta}
                onStartSelection={handleStartSelection}
                onClearSelectedLocations={handleClearSelectedLocations}
                analysisRadius={analysisRadius}
                onAnalysisRadiusChange={setAnalysisRadius}
                roadType={roadType}
                onRoadTypeChange={setRoadType}
                roadClassFilters={roadClassFilters}
                onRoadClassFiltersChange={setRoadClassFilters}
                includeLinkIdsInput={includeLinkIdsInput}
                onIncludeLinkIdsInputChange={(value) => {
                  setIncludeLinkIdsInput(value);
                  updateSegmentOverrideInput('include_link_ids', value);
                }}
                excludeLinkIdsInput={excludeLinkIdsInput}
                onExcludeLinkIdsInputChange={(value) => {
                  setExcludeLinkIdsInput(value);
                  updateSegmentOverrideInput('exclude_link_ids', value);
                }}
                includeJunctionIdsInput={includeJunctionIdsInput}
                onIncludeJunctionIdsInputChange={(value) => {
                  setIncludeJunctionIdsInput(value);
                  updateSegmentOverrideInput('include_junction_ids', value);
                }}
                excludeJunctionIdsInput={excludeJunctionIdsInput}
                onExcludeJunctionIdsInputChange={(value) => {
                  setExcludeJunctionIdsInput(value);
                  updateSegmentOverrideInput('exclude_junction_ids', value);
                }}
                previewLoading={previewLoading}
                networkPreview={networkPreview}
                onLoadNetworkPreview={handleLoadNetworkPreview}
                onUploadPointGeoJson={(pointIndex, file) => {
                  void handleUploadPointGeoJson(pointIndex, file);
                }}
                onClearPointGeoJson={handleClearPointGeoJson}
              />

              <DataIngestionSection
                selectedPoint={selectedPoint}
                analysisRadius={analysisRadius}
                datasetMode={datasetMode}
                onDatasetModeChange={setDatasetMode}
                documents={documents}
                documentIds={documentIds}
                onToggleDocumentId={(documentId) => {
                  setDocumentIds((prev) =>
                    prev.includes(documentId)
                      ? prev.filter((id) => id !== documentId)
                      : [...prev, documentId],
                  );
                }}
                onUpload={(file) => {
                  void handleUpload(file);
                }}
                peakTimings={peakTimings}
                onToggleTiming={toggleTiming}
                peakTimeRanges={peakTimeRanges}
                onAddTimeRange={addTimeRange}
                onUpdateTimeRange={updateTimeRange}
                onRemoveTimeRange={removeTimeRange}
                stateCode={stateCode}
                onStateCodeChange={(value) => setStateCode(value.toUpperCase())}
                heavySplitEnabled={heavySplitEnabled}
                onHeavySplitEnabledChange={setHeavySplitEnabled}
                busShare={busShare}
                truckShare={truckShare}
                onBusShareChange={handleBusShareChange}
                heavyPolicyMode={heavyPolicyMode}
                onHeavyPolicyModeChange={setHeavyPolicyMode}
                truckDayFactor={truckDayFactor}
                onTruckDayFactorChange={setTruckDayFactor}
                futureGrowth={futureGrowth}
                onFutureGrowthChange={setFutureGrowth}
                userDescription={userDescription}
                onUserDescriptionChange={setUserDescription}
                notesDocumentIds={notesDocumentIds}
                onToggleNotesDocumentId={(documentId) => {
                  setNotesDocumentIds((prev) =>
                    prev.includes(documentId)
                      ? prev.filter((id) => id !== documentId)
                      : [...prev, documentId],
                  );
                }}
                calibrationId={calibrationId}
                useCalibration={useCalibration}
                onCalibrationIdChange={setCalibrationId}
                onUseCalibrationChange={setUseCalibration}
              />

              <SumoTuningSection
                isOpen={sumoTuningOpen}
                onToggleOpen={() => setSumoTuningOpen((prev) => !prev)}
                sumoTuningEnabled={sumoTuningEnabled}
                onSumoTuningEnabledChange={(enabled) => {
                  setSumoTuningEnabled(enabled);
                  if (enabled) {
                    setAutoPreset(true);
                  }
                }}
                sumoUseDefaults={sumoUseDefaults}
                onSumoUseDefaultsChange={setSumoUseDefaults}
                baselineOverride={baselineOverride}
                onBaselineOverrideChange={setBaselineOverride}
                regionLabel={regionLabel}
                onResetDefaults={handleResetDetectedDefaults}
                scenarioTuning={scenarioTuning}
                scenarioOpen={scenarioOpen}
                onToggleScenarioOpen={(scenario) =>
                  setScenarioOpen((prev) => ({
                    ...prev,
                    [scenario]: !prev[scenario],
                  }))
                }
                onUpdateGlobalScaling={updateGlobalScaling}
                onUpdateVTypeParam={updateVTypeParam}
              />

              {error && (
                <div className="flex items-start gap-2 text-xs text-secondary">
                  <AlertCircle size={14} />
                  <span>{error}</span>
                </div>
              )}

              <HoverInfo
                title="Run Engineering Simulation"
                status={analysisRunning ? 'Status: Running' : 'Status: Ready'}
                description="Starts the full pipeline: OSM fetch, LWR physics, SUMO scenarios, and report generation."
                example="After selecting a junction + radius + peak timing, run to generate the 4-scenario comparison."
                positionClassName="top-full left-0 mt-2"
              >
                <div className="glass-panel p-3 mb-3 text-xs text-slate-700 space-y-2">
                  <div className="text-[11px] uppercase tracking-[0.3em] text-slate-400 font-mono">Jurisdiction</div>
                  <div className="flex items-center justify-between gap-2">
                    <div className="surface-chip text-slate-700">{jurisdictionBadge}</div>
                    <div className="text-[11px] text-slate-500">Driving Side Override</div>
                  </div>
                  <div className="grid grid-cols-3 gap-2">
                    {(['auto', 'left', 'right'] as const).map((option) => (
                      <button
                        key={option}
                        type="button"
                        onClick={() => setTrafficSideOverride(option)}
                        className={`px-3 py-2 rounded-xl text-[11px] font-semibold border transition-colors ${trafficSideOverride === option
                          ? 'border-primary bg-primary/10 text-primary'
                          : 'border-white/35 bg-white/10 text-slate-600 hover:border-white/60'
                          }`}
                      >
                        {option.toUpperCase()}
                      </button>
                    ))}
                  </div>
                </div>
                <GlassButton
                  onClick={handleRunAnalysis}
                  disabled={analysisRunning}
                  loading={analysisRunning}
                  variant="primary"
                  size="lg"
                  icon={!analysisRunning ? <Play size={16} /> : undefined}
                  className="w-full"
                >
                  {analysisRunning
                    ? 'Running Analysis...'
                    : selectedPointCount > 1
                      ? `Run Batch Simulation (${selectedPointCount})`
                      : 'Run Engineering Simulation'}
                </GlassButton>
              </HoverInfo>
            </motion.div>
          )}
        </AnimatePresence>
      </motion.div>
    </motion.div>
  );
};
