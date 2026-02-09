import { describe, expect, it } from 'vitest';
import { globalScenarioTuning } from '../../../components/dashboard/analysis-control/config';
import {
  buildBatchAnalysisPayload,
  buildSingleAnalysisPayload,
  summarizePeriodicTrafficGenerators,
} from '../../../components/dashboard/analysis-control/payloadBuilders';

const baseInput = {
  selectedPoint: { lat: 12.97, lng: 77.59 },
  selectedPoints: [{ lat: 12.97, lng: 77.59 }, { lat: 12.98, lng: 77.60 }],
  selectedPointMeta: [
    { id: 'p1', label: 'J1', lat: 12.97, lng: 77.59, source: 'map', addedAt: new Date().toISOString(), geometry_mode: 'osm_radius' as const },
    { id: 'p2', label: 'J2', lat: 12.98, lng: 77.6, source: 'map', addedAt: new Date().toISOString(), geometry_mode: 'osm_radius' as const },
  ],
  analysisRadius: 900,
  roadType: 'urban',
  userDescription: 'Peak hour corridor check',
  datasetMode: 'external' as const,
  documentIds: [],
  trafficSide: 'auto' as const,
  peakTimings: ['Morning Peak'],
  peakTimeRanges: [{ id: '1', start: '07:30', end: '09:00' }],
  futureGrowth: 5,
  stateCode: 'KA',
  heavySplitEnabled: true,
  busShare: 30,
  truckShare: 70,
  heavyPolicyMode: 'standard' as const,
  truckDayFactor: 0.25,
  sumoTuningEnabled: true,
  sumoUseDefaults: true,
  baselineOverride: false,
  scenarioTuning: globalScenarioTuning,
  roadClassFilters: {
    classes: ['primary', 'secondary'],
    include_service_roads: true,
  },
  segmentOverrides: {
    include_link_ids: [1, 2],
    exclude_link_ids: [],
    include_junction_ids: [9],
    exclude_junction_ids: [],
  },
  maxPoints: 5,
};

describe('analysis payload builders', () => {
  it('builds single analysis payload with overrides', () => {
    const payload = buildSingleAnalysisPayload(baseInput) as any;
    expect(payload.lat).toBe(12.97);
    expect(payload.lon).toBe(77.59);
    expect(payload.road_class_filters.classes).toEqual(['primary', 'secondary']);
    expect(payload.segment_overrides.include_link_ids).toEqual([1, 2]);
  });

  it('does not coerce blank tuning fields into zero-valued SUMO parameters', () => {
    const payload = buildSingleAnalysisPayload(baseInput) as any;
    const scenarios = payload.sumo_tuning?.scenarios ?? [];

    // Find any auto-rickshaw vtype params and ensure tau is not sent as 0.0
    // when the UI field is intentionally blank (meaning "use defaults").
    const autoEntries = scenarios
      .flatMap((scenario: any) => scenario?.vtypes ?? [])
      .filter((entry: any) => entry?.type_id === 'auto');

    expect(autoEntries.length).toBeGreaterThan(0);
    for (const entry of autoEntries) {
      expect(entry.params).toBeTruthy();
      expect(entry.params.tau).toBeUndefined();
    }
  });

  it('builds batch payload and caps points at maxPoints', () => {
    const payload = buildBatchAnalysisPayload({
      ...baseInput,
      maxPoints: 1,
    }) as any;

    expect(payload.points).toHaveLength(1);
    expect(payload.points[0].radius_m).toBe(900);
    expect(payload.shared_overrides.radius_m).toBeUndefined();
    expect(payload.shared_overrides.road_type).toBe('urban');
  });

  it('summarizes periodic traffic generators across point reports', () => {
    const merged = summarizePeriodicTrafficGenerators([
      { report_data: { poi_summary: { assumed_impacts: ['School-zone surges', 'Transit spikes'] } } },
      { report_data: { poi_summary: { assumed_impacts: ['Transit spikes', 'Retail weekend peaks'] } } },
    ]);
    expect(merged).toEqual([
      'School-zone surges',
      'Transit spikes',
      'Retail weekend peaks',
    ]);
  });
});
