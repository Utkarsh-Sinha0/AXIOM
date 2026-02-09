export type MapDimensionMode = '2d' | '3d';

export type SelectionSource = 'map' | 'search' | 'manual';

export interface PointSelectionMeta {
  id: string;
  label: string;
  lat: number;
  lng: number;
  source: SelectionSource;
  addedAt: string;
  geometry_geojson?: {
    type: 'FeatureCollection';
    features: any[];
  };
  geometry_mode?: 'geojson_exact' | 'osm_radius';
}

export interface PeakTimeRangeInput {
  start: string;
  end: string;
}

export interface SegmentOverrides {
  include_link_ids: number[];
  exclude_link_ids: number[];
  include_junction_ids: number[];
  exclude_junction_ids: number[];
}

export interface RoadClassFilters {
  classes: string[];
  include_service_roads: boolean;
}

export interface AnalysisIngestionState {
  dataset_mode: 'synthetic' | 'observed' | 'external';
  document_ids: string[];
  peak_timings: string[];
  peak_time_ranges: PeakTimeRangeInput[];
  state_code?: string;
}

export interface BatchAggregateMetrics {
  delay_reduction_pct: number | null;
  accident_reduction_pct: number | null;
  queue_reduction_pct: number | null;
  throughput_gain_pct: number | null;
}

export interface BatchPointReport {
  point_index: number;
  job_id: string;
  location_label: string;
  report_data: any | null;
  report_meta: any | null;
}

export interface ConsolidatedReportMeta {
  report_id: string;
  pdf_url: string;
  point_count: number;
  summary: string;
}

export interface BatchAggregateReportData {
  point_count: number;
  summary: string;
  metrics: BatchAggregateMetrics;
  periodic_traffic_generators: string[];
  point_reports: BatchPointReport[];
}

export interface AnalysisBatchJob {
  job_id: string;
  status: string;
  created_at: string;
  point_index: number;
  location_label?: string;
}
