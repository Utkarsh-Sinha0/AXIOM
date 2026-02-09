import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import { normalizeDesignAlternative } from '../types/analysis';
import type {
  AnalysisBatchJob,
  BatchAggregateReportData,
  ConsolidatedReportMeta,
  MapDimensionMode,
  PointSelectionMeta,
  RoadClassFilters,
  SegmentOverrides,
} from '../types/dashboard';

export const CURRENT_STATE_VERSION = 5;

interface GeoJSON {
  type: 'FeatureCollection';
  features: any[];
}

interface CorridorState {
  analysisRunning: boolean;
  analysisStatus: 'idle' | 'running' | 'completed' | 'failed';
  analysisError: string | null;
  selectedJunctionId: number | null;
  corridorGeoJSON: GeoJSON | null;
  activeJobId: string | null;
  reportData: any | null;
  reportMeta: any | null;
  beforeAfterMode: 'before' | 'after';
  mapStyleMode: 'light' | 'satellite';
  mapDimensionMode: MapDimensionMode;
  mapSearchTarget: { lat: number; lng: number; zoom?: number } | null;
  mapProvider: 'mapbox' | 'maplibre';

  designAlternatives: any[];
  designComparisons: any[];
  paretoData: any[];

  selectionMode: 'single' | 'multi' | null;
  selectedPoint: { lat: number; lng: number } | null;
  selectedPoints: { lat: number; lng: number }[];
  selectedPointMeta: PointSelectionMeta[];
  analysisRadius: number;
  roadType: string;
  userDescription: string;
  roadClassFilters: RoadClassFilters;
  segmentOverrides: SegmentOverrides;
  calibrationId: string | null;
  useCalibration: boolean;

  baselineMetrics: any | null;
  trialPlan: any | null;
  selectedDesignAlternativeId: string | null;
  batchJobIds: AnalysisBatchJob[];
  batchAggregateReportData: BatchAggregateReportData | null;
  consolidatedReportMeta: ConsolidatedReportMeta | null;

  setAnalysisRunning: (isRunning: boolean) => void;
  setAnalysisStatus: (status: CorridorState['analysisStatus']) => void;
  setAnalysisError: (error: string | null) => void;
  setSelectedJunctionId: (id: number | null) => void;
  setActiveJobId: (id: string | null) => void;
  setReportData: (data: any | null) => void;
  setReportMeta: (data: any | null) => void;
  setBeforeAfterMode: (mode: CorridorState['beforeAfterMode']) => void;
  setMapStyleMode: (mode: CorridorState['mapStyleMode']) => void;
  setMapDimensionMode: (mode: CorridorState['mapDimensionMode']) => void;
  setMapSearchTarget: (target: { lat: number; lng: number; zoom?: number } | null) => void;
  setMapProvider: (provider: CorridorState['mapProvider']) => void;
  setDesignAlternatives: (data: any[]) => void;
  setDesignComparisons: (data: any[]) => void;
  setParetoData: (data: any[]) => void;
  setBatchJobIds: (jobs: AnalysisBatchJob[]) => void;
  setBatchAggregateReportData: (data: BatchAggregateReportData | null) => void;
  setConsolidatedReportMeta: (meta: ConsolidatedReportMeta | null) => void;

  setSelectionMode: (mode: 'single' | 'multi' | null) => void;
  setSelectedPoint: (point: { lat: number; lng: number } | null) => void;
  setSelectedPoints: (points: { lat: number; lng: number }[]) => void;
  setSelectedPointMeta: (points: PointSelectionMeta[]) => void;
  setAnalysisRadius: (radius: number) => void;
  setRoadType: (type: string) => void;
  setRoadClassFilters: (filters: RoadClassFilters) => void;
  setSegmentOverrides: (overrides: SegmentOverrides) => void;
  setUserDescription: (desc: string) => void;
  setCalibrationId: (id: string | null) => void;
  setUseCalibration: (enabled: boolean) => void;
  setBaselineMetrics: (data: any | null) => void;
  setTrialPlan: (data: any | null) => void;
  setSelectedDesignAlternativeId: (id: string | null) => void;
  addDesignAlternative: (alt: any) => void;
  updateDesignTier: (designId: string, tier: any) => void;
  selectDesign: (designId: string) => void;

  clearAnalysisResults: () => void;
  fetchCorridorData: (jobId: string) => Promise<void>;
  reset: () => void;
}

const initialState = {
  analysisRunning: false,
  analysisStatus: 'idle' as const,
  analysisError: null as string | null,
  selectedJunctionId: null as number | null,
  corridorGeoJSON: null as GeoJSON | null,
  activeJobId: null as string | null,
  reportData: null as any,
  reportMeta: null as any,
  beforeAfterMode: 'before' as const,
  mapStyleMode: 'light' as const,
  mapDimensionMode: '3d' as const,
  mapSearchTarget: null as { lat: number; lng: number; zoom?: number } | null,
  mapProvider: 'mapbox' as const,

  designAlternatives: [] as any[],
  designComparisons: [] as any[],
  paretoData: [] as any[],

  selectionMode: null as 'single' | 'multi' | null,
  selectedPoint: null as { lat: number; lng: number } | null,
  selectedPoints: [] as { lat: number; lng: number }[],
  selectedPointMeta: [] as PointSelectionMeta[],
  analysisRadius: 500,
  roadType: 'urban',
  userDescription: '',
  calibrationId: null as string | null,
  useCalibration: false,
  roadClassFilters: {
    classes: ['primary', 'secondary', 'tertiary', 'residential'],
    include_service_roads: true,
  } as RoadClassFilters,
  segmentOverrides: {
    include_link_ids: [],
    exclude_link_ids: [],
    include_junction_ids: [],
    exclude_junction_ids: [],
  } as SegmentOverrides,

  baselineMetrics: null as any,
  trialPlan: null as any,
  selectedDesignAlternativeId: null as string | null,
  batchJobIds: [] as AnalysisBatchJob[],
  batchAggregateReportData: null as BatchAggregateReportData | null,
  consolidatedReportMeta: null as ConsolidatedReportMeta | null,
};

export function migratePersistedState(
  persisted: Record<string, unknown>,
  version: number,
): Record<string, unknown> {
  const state: Record<string, unknown> = { ...persisted };

  const applyVersionOneDefaults = () => {
    if (state.mapDimensionMode === undefined) {
      state.mapDimensionMode = '3d';
    }
    if (!Array.isArray(state.selectedPointMeta)) {
      state.selectedPointMeta = [];
    }
    if (!Array.isArray(state.batchJobIds)) {
      state.batchJobIds = [];
    }
    if (state.batchAggregateReportData === undefined) {
      state.batchAggregateReportData = null;
    }
    if (state.consolidatedReportMeta === undefined) {
      state.consolidatedReportMeta = null;
    }
    if (!state.roadClassFilters || typeof state.roadClassFilters !== 'object') {
      state.roadClassFilters = {
        classes: ['primary', 'secondary', 'tertiary', 'residential'],
        include_service_roads: true,
      };
    }
    if (!state.segmentOverrides || typeof state.segmentOverrides !== 'object') {
      state.segmentOverrides = {
        include_link_ids: [],
        exclude_link_ids: [],
        include_junction_ids: [],
        exclude_junction_ids: [],
      };
    }
    if (state.mapProvider === undefined) {
      state.mapProvider = 'mapbox';
    }
    if (state.calibrationId === undefined) {
      state.calibrationId = null;
    }
    if (state.useCalibration === undefined) {
      state.useCalibration = false;
    }
  };

  switch (version) {
    case 0: {
      if (Array.isArray(state.designAlternatives)) {
        state.designAlternatives = (state.designAlternatives as any[]).map((alt: any) => {
          const composite = alt.composite_score ?? alt.score ?? null;
          const score = alt.score ?? alt.composite_score ?? null;
          return { ...alt, composite_score: composite, score };
        });
      }

      if (!Array.isArray(state.selectedPoints)) {
        const legacyPoint = state.selectedPoint as { lat: number; lng: number } | null;
        state.selectedPoints = legacyPoint ? [legacyPoint] : [];
      }

      if (typeof state.selectionMode === 'boolean') {
        state.selectionMode = state.selectionMode ? 'single' : null;
      }

      if (state.analysisStatus === undefined) {
        state.analysisStatus = 'idle';
      }
      if (state.analysisError === undefined) {
        state.analysisError = null;
      }
      if (!Array.isArray(state.designComparisons)) {
        state.designComparisons = [];
      }
      if (!Array.isArray(state.paretoData)) {
        state.paretoData = [];
      }
      if (state.baselineMetrics === undefined) {
        state.baselineMetrics = null;
      }
      if (state.trialPlan === undefined) {
        state.trialPlan = null;
      }
      if (state.selectedDesignAlternativeId === undefined) {
        state.selectedDesignAlternativeId = null;
      }
      applyVersionOneDefaults();
      break;
    }
    case 1: {
      applyVersionOneDefaults();
      break;
    }
    case 2: {
      applyVersionOneDefaults();
      break;
    }
    case 4: {
      // V5 migration: volatile analysis data is no longer persisted.
      // Strip it so stale results never survive a reload.
      delete state.reportData;
      delete state.reportMeta;
      delete state.corridorGeoJSON;
      delete state.activeJobId;
      delete state.batchJobIds;
      delete state.batchAggregateReportData;
      delete state.consolidatedReportMeta;
      delete state.designAlternatives;
      delete state.designComparisons;
      delete state.paretoData;
      delete state.baselineMetrics;
      delete state.trialPlan;
      delete state.selectedDesignAlternativeId;
      delete state.selectedJunctionId;
      break;
    }
    default:
      break;
  }

  return state;
}

export const useCorridorStore = create<CorridorState>()(
  persist(
    (set) => ({
      ...initialState,

      setAnalysisRunning: (isRunning) => set({ analysisRunning: isRunning }),
      setAnalysisStatus: (status) => set({ analysisStatus: status }),
      setAnalysisError: (error) => set({ analysisError: error }),
      setSelectedJunctionId: (id) => set({ selectedJunctionId: id }),
      setActiveJobId: (id) => set({ activeJobId: id }),
      setReportData: (data) => set({ reportData: data }),
      setReportMeta: (data) => set({ reportMeta: data }),
      setBeforeAfterMode: (mode) => set({ beforeAfterMode: mode }),
      setMapStyleMode: (mode) => set({ mapStyleMode: mode }),
      setMapDimensionMode: (mode) => set({ mapDimensionMode: mode }),
      setMapSearchTarget: (target) => set({ mapSearchTarget: target }),
      setMapProvider: (provider) => set({ mapProvider: provider }),
      setDesignAlternatives: (data) =>
        set({ designAlternatives: data.map((d: any) => normalizeDesignAlternative(d)) }),
      setDesignComparisons: (data) => set({ designComparisons: data }),
      setParetoData: (data) => set({ paretoData: data }),
      setBatchJobIds: (jobs) => set({ batchJobIds: jobs }),
      setBatchAggregateReportData: (data) => set({ batchAggregateReportData: data }),
      setConsolidatedReportMeta: (meta) => set({ consolidatedReportMeta: meta }),

      setSelectionMode: (mode) => set({ selectionMode: mode }),
      setSelectedPoint: (point) => set({ selectedPoint: point }),
      setSelectedPoints: (points) => set({ selectedPoints: points }),
      setSelectedPointMeta: (points) => set({ selectedPointMeta: points }),
      setAnalysisRadius: (radius) => set({ analysisRadius: radius }),
      setRoadType: (type) => set({ roadType: type }),
      setRoadClassFilters: (filters) => set({ roadClassFilters: filters }),
      setSegmentOverrides: (overrides) => set({ segmentOverrides: overrides }),
      setUserDescription: (desc) => set({ userDescription: desc }),
      setCalibrationId: (id) => set({ calibrationId: id }),
      setUseCalibration: (enabled) => set({ useCalibration: enabled }),
      setBaselineMetrics: (data) => set({ baselineMetrics: data }),
      setTrialPlan: (data) => set({ trialPlan: data }),
      setSelectedDesignAlternativeId: (id) => set({ selectedDesignAlternativeId: id }),
      addDesignAlternative: (alt) =>
        set((state) => ({ designAlternatives: [...state.designAlternatives, normalizeDesignAlternative(alt)] })),
      updateDesignTier: (designId, tier) =>
        set((state) => ({
          designAlternatives: state.designAlternatives.map((a) => (a.id === designId ? { ...a, tier } : a)),
        })),
      selectDesign: (designId) => set({ selectedDesignAlternativeId: designId }),

      clearAnalysisResults: () =>
        set({
          analysisRunning: false,
          analysisStatus: 'idle',
          analysisError: null,
          corridorGeoJSON: null,
          activeJobId: null,
          reportData: null,
          reportMeta: null,
          designAlternatives: [],
          designComparisons: [],
          paretoData: [],
          baselineMetrics: null,
          trialPlan: null,
          selectedDesignAlternativeId: null,
          selectedJunctionId: null,
          batchJobIds: [],
          batchAggregateReportData: null,
          consolidatedReportMeta: null,
        }),

      fetchCorridorData: async (jobId) => {
        try {
          const response = await fetch(`/api/v1/analysis/${jobId}/geojson`);
          if (!response.ok) throw new Error('Failed to fetch data');
          const data = await response.json();
          set({ corridorGeoJSON: data, activeJobId: jobId });
        } catch (error) {
          console.error('Fetch error:', error);
        }
      },

      reset: () => set({ ...initialState }),
    }),
    {
      name: 'axiom-corridor-store',
      version: CURRENT_STATE_VERSION,
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        // Only persist UI preferences -- volatile analysis data is NOT
        // persisted so every page reload starts with a clean slate.
        beforeAfterMode: state.beforeAfterMode,
        mapStyleMode: state.mapStyleMode,
        mapDimensionMode: state.mapDimensionMode,
        mapProvider: state.mapProvider,
        selectionMode: state.selectionMode,
        selectedPoint: state.selectedPoint,
        selectedPoints: state.selectedPoints,
        selectedPointMeta: state.selectedPointMeta,
        analysisRadius: state.analysisRadius,
        roadType: state.roadType,
        roadClassFilters: state.roadClassFilters,
        segmentOverrides: state.segmentOverrides,
        userDescription: state.userDescription,
        calibrationId: state.calibrationId,
        useCalibration: state.useCalibration,
      }),
      migrate: (persisted, persistedVersion) =>
        migratePersistedState(
          persisted as Record<string, unknown>,
          persistedVersion as number,
        ) as unknown as CorridorState,
    },
  ),
);
