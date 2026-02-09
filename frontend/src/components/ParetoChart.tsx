import { useMemo } from 'react'
import { useCorridorStore } from '../stores/useCorridorStore'

type ParetoPoint = {
  id: number
  safety: number
  throughput: number
  isPareto: boolean
}

const computeParetoFront = (points: Omit<ParetoPoint, 'isPareto'>[]): ParetoPoint[] => {
  return points.map((point, _, list) => {
    const dominated = list.some((other) => {
      const betterOrEqualSafety = other.safety >= point.safety
      const betterOrEqualThroughput = other.throughput >= point.throughput
      const strictlyBetter = other.safety > point.safety || other.throughput > point.throughput
      return other.id !== point.id && betterOrEqualSafety && betterOrEqualThroughput && strictlyBetter
    })
    return { ...point, isPareto: !dominated }
  })
}

const DEFAULT_AXIS_MAX = 100
const DEFAULT_AXIS_MIN = 0

type ParetoChartProps = {
  title?: string
}

export function ParetoChart({ title = 'Pareto Insights' }: ParetoChartProps) {
  const alternatives = useCorridorStore((state) => state.designAlternatives)
  const comparisons = useCorridorStore((state) => state.designComparisons)
  const paretoData = useCorridorStore((state) => state.paretoData)
  const points = useMemo(() => {
    if (paretoData.length) {
      return paretoData
        .map((item) => ({
          id: item.design_id,
          safety: item.scores?.safety ?? null,
          throughput: item.scores?.throughput ?? null,
          isPareto: item.pareto_optimal,
        }))
        .filter((alt): alt is ParetoPoint =>
          Number.isFinite(alt.safety) && Number.isFinite(alt.throughput)
        )
    }
    const valid = alternatives
      .map((alt) => ({
        id: alt.id,
        safety: alt.safety_score ?? null,
        throughput: alt.throughput_score ?? null,
      }))
      .filter((alt): alt is { id: number; safety: number; throughput: number } =>
        Number.isFinite(alt.safety) && Number.isFinite(alt.throughput)
      )

    return computeParetoFront(valid)
  }, [alternatives, paretoData])

  const comparisonCount = comparisons.length
  const totalAlternatives = alternatives.length
  const scoredAlternatives = points.length
  const hasPartialData = totalAlternatives > 0 && scoredAlternatives < totalAlternatives

  const bounds = useMemo(() => {
    if (points.length === 0) {
      return { minX: DEFAULT_AXIS_MIN, maxX: DEFAULT_AXIS_MAX, minY: DEFAULT_AXIS_MIN, maxY: DEFAULT_AXIS_MAX }
    }
    const safetyValues = points.map((point) => point.safety)
    const throughputValues = points.map((point) => point.throughput)
    return {
      minX: Math.min(DEFAULT_AXIS_MIN, ...safetyValues),
      maxX: Math.max(DEFAULT_AXIS_MAX, ...safetyValues),
      minY: Math.min(DEFAULT_AXIS_MIN, ...throughputValues),
      maxY: Math.max(DEFAULT_AXIS_MAX, ...throughputValues),
    }
  }, [points])

  const scale = (value: number, min: number, max: number) => {
    if (max === min) {
      return 0.5
    }
    return (value - min) / (max - min)
  }

  return (
    <section className="glass-panel p-5 space-y-4">
      <header>
        <h3 className="text-xs uppercase tracking-widest text-white/60">{title}</h3>
        <p className="text-[10px] text-white/50 mt-1">
          Highlights alternatives that balance safety with throughput or delay outcomes. {comparisonCount} comparisons
          loaded.
        </p>
        {hasPartialData && (
          <p className="text-[10px] text-white/40 mt-1">
            Showing {scoredAlternatives} of {totalAlternatives} alternatives with safety and throughput scores.
          </p>
        )}
      </header>

      {points.length === 0 ? (
        <p className="text-xs text-white/40">No scored alternatives yet. Safety and throughput scores will appear here.</p>
      ) : (
        <div className="space-y-3">
          <div className="relative h-[240px] w-full rounded-xl bg-white/5 p-4">
            <svg viewBox="0 0 360 200" className="h-full w-full">
              <line x1="40" y1="20" x2="40" y2="180" stroke="rgba(255,255,255,0.2)" strokeWidth="1" />
              <line x1="40" y1="180" x2="330" y2="180" stroke="rgba(255,255,255,0.2)" strokeWidth="1" />
              {[0.25, 0.5, 0.75].map((tick) => (
                <g key={tick}>
                  <line
                    x1={40 + tick * 290}
                    y1={180}
                    x2={40 + tick * 290}
                    y2={176}
                    stroke="rgba(255,255,255,0.2)"
                    strokeWidth="1"
                  />
                  <line
                    x1={40}
                    y1={180 - tick * 160}
                    x2={44}
                    y2={180 - tick * 160}
                    stroke="rgba(255,255,255,0.2)"
                    strokeWidth="1"
                  />
                </g>
              ))}

              {points.map((point) => {
                const x = 40 + scale(point.safety, bounds.minX, bounds.maxX) * 290
                const y = 180 - scale(point.throughput, bounds.minY, bounds.maxY) * 160
                return (
                  <g key={point.id}>
                    <circle
                      data-testid={point.isPareto ? 'pareto-point' : 'standard-point'}
                      cx={x}
                      cy={y}
                      r={point.isPareto ? 6 : 4}
                      fill={point.isPareto ? 'rgb(138,180,248)' : 'rgba(255,255,255,0.6)'}
                      stroke="rgba(15,15,15,0.6)"
                      strokeWidth="1"
                    />
                    <text x={x + 8} y={y - 6} fill="rgba(255,255,255,0.6)" fontSize="10">
                      A{point.id}
                    </text>
                  </g>
                )
              })}

              <text x="40" y="195" fill="rgba(255,255,255,0.5)" fontSize="10">
                Safety Score
              </text>
              <text x="5" y="20" fill="rgba(255,255,255,0.5)" fontSize="10" transform="rotate(-90 10,20)">
                Throughput / Delay Score
              </text>
            </svg>
          </div>

          <div className="flex items-center gap-3 text-[10px] text-white/60">
            <span className="inline-flex h-2 w-2 rounded-full bg-primary" />
            <span>Pareto-optimal designs</span>
            <span className="inline-flex h-2 w-2 rounded-full bg-white/60" />
            <span>Other alternatives</span>
          </div>
        </div>
      )}
    </section>
  )
}
