export type SchemaStageKey =
  | 'ingestion'
  | 'extract_harmonize'
  | 'validation'
  | 'fast_screening'
  | 'stress_testing'
  | 'sumo_simulation'
  | 'financial_analysis'
  | 'trial_planning'
  | 'report_generation'
  | 'feedback_loop';

export interface SchemaStage {
  key: SchemaStageKey;
  title: string;
  aliases: string[];
}

export const SCHEMA_STAGE_ORDER: SchemaStage[] = [
  {
    key: 'ingestion',
    title: 'Data Ingestion',
    aliases: ['initialize', 'ingest', 'upload', 'fetching road network', 'fetch_osm_topology'],
  },
  {
    key: 'extract_harmonize',
    title: 'Extract & Harmonize',
    aliases: ['extract', 'harmonize', 'fusion', 'data_fusion'],
  },
  {
    key: 'validation',
    title: 'Validation',
    aliases: ['validate', 'compliance', 'verify', 'verification'],
  },
  {
    key: 'fast_screening',
    title: 'Fast Screening',
    aliases: ['screen', 'baseline', 'physics baseline', 'calculate_lwr_shockwaves', 'paradox'],
  },
  {
    key: 'stress_testing',
    title: 'Stress Testing',
    aliases: ['stress', 'scenario', 'max safety', 'max throughput', 'balanced'],
  },
  {
    key: 'sumo_simulation',
    title: 'SUMO Simulation',
    aliases: ['sumo', 'simulation', 'microsimulation'],
  },
  {
    key: 'financial_analysis',
    title: 'Financial Analysis',
    aliases: ['economics', 'cost', 'benefit', 'payback'],
  },
  {
    key: 'trial_planning',
    title: 'Trial Planning',
    aliases: ['trial', 'validation plan', 'phasing'],
  },
  {
    key: 'report_generation',
    title: 'Report Generation',
    aliases: ['report', 'pdf', 'summary', 'output'],
  },
  {
    key: 'feedback_loop',
    title: 'Feedback Loop',
    aliases: ['reject', 'rescreen', 'knowledge', 'feedback'],
  },
];

export const mapBackendStageToSchemaStage = (
  stage: string | null | undefined,
): SchemaStage => {
  const normalized = (stage || '').toLowerCase();
  if (!normalized) {
    return SCHEMA_STAGE_ORDER[0];
  }

  const matched = SCHEMA_STAGE_ORDER.find((item) =>
    item.aliases.some((alias) => normalized.includes(alias)),
  );

  return matched || SCHEMA_STAGE_ORDER[0];
};

export interface SchemaTimelineItemInput {
  id: string;
  stage: string;
  text: string;
  timestamp: string;
}

export interface SchemaTimelineItem extends SchemaTimelineItemInput {
  schema_stage_key: SchemaStageKey;
  schema_stage_title: string;
}

export const toSchemaTimelineItem = (
  item: SchemaTimelineItemInput,
): SchemaTimelineItem => {
  const mapped = mapBackendStageToSchemaStage(item.stage);
  return {
    ...item,
    schema_stage_key: mapped.key,
    schema_stage_title: mapped.title,
  };
};
