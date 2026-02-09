import type { PointSelectionMeta, RoadClassFilters, SegmentOverrides } from '../../../types/dashboard';
import type { ScenarioKey, ScenarioTuningState, TuningValue } from './config';
import { scenarioOrder } from './config';

interface TimeRangeInput {
  start: string;
  end: string;
}

type DatasetMode = 'synthetic' | 'observed' | 'external';
type HeavyPolicyMode = 'standard' | 'night_only' | 'peak_restricted';
type TrafficSide = 'auto' | 'left' | 'right';

export interface AnalysisControlPayloadInput {
  selectedPoint: { lat: number; lng: number };
  selectedPoints: Array<{ lat: number; lng: number }>;
  selectedPointMeta: PointSelectionMeta[];
  analysisRadius: number;
  roadType: string;
  userDescription: string;
  datasetMode: DatasetMode;
  documentIds: string[];
  notesDocumentIds: string[];
  calibrationId: string | null;
  useCalibration: boolean;
  trafficSide: TrafficSide;
  peakTimings: string[];
  peakTimeRanges: TimeRangeInput[];
  futureGrowth: number;
  stateCode: string;
  heavySplitEnabled: boolean;
  busShare: number;
  truckShare: number;
  heavyPolicyMode: HeavyPolicyMode;
  truckDayFactor: number;
  sumoTuningEnabled: boolean;
  sumoUseDefaults: boolean;
  baselineOverride: boolean;
  scenarioTuning: Record<ScenarioKey, ScenarioTuningState>;
  roadClassFilters: RoadClassFilters;
  segmentOverrides: SegmentOverrides;
  maxPoints: number;
}

const cleanNumericValue = (value: TuningValue): number | null => {
  // Treat "blank" tuning fields as unset. Important: Number("") === 0, which can
  // generate invalid SUMO parameters (e.g., tau=0.0) and crash the simulation.
  if (value === '') {
    return null;
  }
  const numeric = typeof value === 'number' ? value : Number(value);
  return Number.isFinite(numeric) ? numeric : null;
};

const cleanSegmentOverrides = (segmentOverrides: SegmentOverrides): SegmentOverrides | undefined => {
  const cleaned: SegmentOverrides = {
    include_link_ids: segmentOverrides.include_link_ids.filter((id) => Number.isFinite(id)),
    exclude_link_ids: segmentOverrides.exclude_link_ids.filter((id) => Number.isFinite(id)),
    include_junction_ids: segmentOverrides.include_junction_ids.filter((id) => Number.isFinite(id)),
    exclude_junction_ids: segmentOverrides.exclude_junction_ids.filter((id) => Number.isFinite(id)),
  };

  const total =
    cleaned.include_link_ids.length +
    cleaned.exclude_link_ids.length +
    cleaned.include_junction_ids.length +
    cleaned.exclude_junction_ids.length;

  return total > 0 ? cleaned : undefined;
};

const cleanRoadClassFilters = (roadClassFilters: RoadClassFilters): RoadClassFilters | undefined => {
  const classes = roadClassFilters.classes
    .map((value) => value.trim().toLowerCase())
    .filter(Boolean);

  if (classes.length === 0 && roadClassFilters.include_service_roads) {
    return undefined;
  }

  return {
    classes,
    include_service_roads: roadClassFilters.include_service_roads,
  };
};

export const buildSumoTuningPayload = ({
  sumoTuningEnabled,
  sumoUseDefaults,
  baselineOverride,
  scenarioTuning,
}: Pick<
  AnalysisControlPayloadInput,
  'sumoTuningEnabled' | 'sumoUseDefaults' | 'baselineOverride' | 'scenarioTuning'
>) => {
  const scenarios = scenarioOrder.map((scenario) => {
    if (!sumoTuningEnabled) {
      return { scenario };
    }

    if (scenario === 'baseline' && !baselineOverride) {
      return { scenario };
    }

    const config = scenarioTuning[scenario];
    const global_scaling: Record<string, number> = {};
    (Object.entries(config.global_scaling) as [keyof ScenarioTuningState['global_scaling'], TuningValue][]).forEach(([key, value]) => {
      const numeric = cleanNumericValue(value);
      if (numeric !== null) {
        global_scaling[key] = numeric;
      }
    });

    const vtypes: Array<{ type_id: string; params: Record<string, number> }> = [];
    Object.entries(config.vtypes).forEach(([type_id, params]) => {
      const cleaned: Record<string, number> = {};
      Object.entries(params).forEach(([paramKey, paramValue]) => {
        const numeric = cleanNumericValue(paramValue);
        if (numeric !== null) {
          cleaned[paramKey] = numeric;
        }
      });
      if (Object.keys(cleaned).length > 0) {
        vtypes.push({ type_id, params: cleaned });
      }
    });

    return {
      scenario,
      global_scaling: Object.keys(global_scaling).length ? global_scaling : undefined,
      vtypes: vtypes.length ? vtypes : undefined,
    };
  });

  return {
    enabled: sumoTuningEnabled,
    use_defaults: sumoUseDefaults || !sumoTuningEnabled,
    scenarios,
  };
};

const buildSharedPayload = (
  input: AnalysisControlPayloadInput,
  options?: { includeRadius?: boolean },
): Record<string, unknown> => {
  const roadClassFilters = cleanRoadClassFilters(input.roadClassFilters);
  const segmentOverrides = cleanSegmentOverrides(input.segmentOverrides);
  const includeRadius = options?.includeRadius ?? true;

  return {
    ...(includeRadius ? { radius_m: input.analysisRadius } : {}),
    road_type: input.roadType,
    traffic_side: input.trafficSide,
    peak_timings: input.peakTimings,
    peak_time_ranges: input.peakTimeRanges
      .filter((range) => range.start && range.end)
      .map((range) => ({ start: range.start, end: range.end })),
    future_growth_pct: input.futureGrowth,
    analysis_notes: input.userDescription,
    dataset_mode: input.datasetMode,
    document_ids: input.datasetMode === 'observed' ? input.documentIds : [],
    notes_document_ids: input.notesDocumentIds.length ? input.notesDocumentIds : undefined,
    calibration_id: input.useCalibration && input.calibrationId ? input.calibrationId : undefined,
    state_code: input.stateCode.trim() || undefined,
    heavy_vehicle_split: input.heavySplitEnabled
      ? {
        bus_pct: input.busShare,
        truck_pct: input.truckShare,
      }
      : undefined,
    heavy_vehicle_policy: input.heavyPolicyMode !== 'standard' || input.truckDayFactor !== 0.25
      ? {
        mode: input.heavyPolicyMode,
        truck_daytime_factor: input.truckDayFactor,
      }
      : undefined,
    sumo_tuning: buildSumoTuningPayload(input),
    road_class_filters: roadClassFilters,
    segment_overrides: segmentOverrides,
  };
};

export const buildSingleAnalysisPayload = (
  input: AnalysisControlPayloadInput,
): Record<string, unknown> => {
  const shared = buildSharedPayload(input, { includeRadius: true });
  const pointMeta = input.selectedPointMeta[0];
  const geometryMode = pointMeta?.geometry_mode || 'osm_radius';
  return {
    lat: input.selectedPoint.lat,
    lon: input.selectedPoint.lng,
    location_label: pointMeta?.label || 'J1',
    geometry_mode: geometryMode,
    geometry_geojson: geometryMode === 'geojson_exact' ? pointMeta?.geometry_geojson : undefined,
    ...shared,
  };
};

export const buildBatchAnalysisPayload = (
  input: AnalysisControlPayloadInput,
): Record<string, unknown> => {
  const points = input.selectedPoints.slice(0, Math.max(1, input.maxPoints)).map((point, index) => {
    const pointMeta = input.selectedPointMeta[index];
    const geometryMode = pointMeta?.geometry_mode || 'osm_radius';
    return {
      lat: point.lat,
      lon: point.lng,
      radius_m: input.analysisRadius,
      location_label: pointMeta?.label || `J${index + 1}`,
      geometry_mode: geometryMode,
      geometry_geojson: geometryMode === 'geojson_exact' ? pointMeta?.geometry_geojson : undefined,
    };
  });

  const shared = buildSharedPayload(input, { includeRadius: false });

  return {
    points,
    shared_overrides: shared,
  };
};

export const summarizePeriodicTrafficGenerators = (reports: Array<any>): string[] => {
  const generated = new Set<string>();
  reports.forEach((report) => {
    const impacts = report?.report_data?.poi_summary?.assumed_impacts;
    if (Array.isArray(impacts)) {
      impacts.forEach((impact) => {
        const normalized = String(impact || '').trim();
        if (normalized) {
          generated.add(normalized);
        }
      });
    }
  });
  return Array.from(generated);
};
