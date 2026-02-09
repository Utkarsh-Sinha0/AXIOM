export type DesignAlternative = {
  id: number
  junction_type?: string
  label?: string
  tier: number
  composite_score?: number | null
  safety_score?: number | null
  throughput_score?: number | null
  cost_score?: number | null
  compliance_score?: number | null
  score?: number | null
  metrics?: Record<string, number | null>
  status: string
}

export type DesignComparison = {
  design_alternative_id: number
  metric_name: string
  baseline_value: number
  design_value: number
  delta_pct?: number | null
  improvement?: boolean | null
  sumo_delta_results?: Record<string, number> | null
}

export type BaselineMetrics = {
  baseline_id?: number
  job_id?: string
  baseline_los?: string | null
  delay_sec?: number | null
  queue_length_m?: number | null
  throughput_vph?: number | null
  safety_score?: number | null
  pedestrian_los?: string | null
  computed_at?: string | null
}

export type TrialPlan = {
  design_id?: number
  summary?: string
  estimated_cost?: string
  payback_period?: string
  risk_level?: string
  recommended_design_id?: number
  trial_plan?: Record<string, unknown>
  phases?: Array<{ step: string; action: string; status?: string; label?: string; focus?: string }>
  monitoring_plan?: Array<{ label: string; detail?: string }>
  reversion_cost?: string
}

/**
 * Normalizes a design alternative payload from the backend.
 *
 * Ensures both `composite_score` and `score` are populated regardless
 * of which variant the backend sends, preventing UI breakage when the
 * API schema evolves.
 */
export function normalizeDesignAlternative(raw: Record<string, unknown>): DesignAlternative {
  const composite = (raw.composite_score ?? raw.score ?? null) as number | null;
  const score = (raw.score ?? raw.composite_score ?? null) as number | null;
  return {
    ...(raw as unknown as DesignAlternative),
    composite_score: composite,
    score: score,
  };
}

export type ParetoDatum = {
  design_id: number
  junction_type?: string
  tier?: number
  scores?: {
    safety?: number | null
    throughput?: number | null
    cost?: number | null
    compliance?: number | null
  }
  pareto_optimal: boolean
}
