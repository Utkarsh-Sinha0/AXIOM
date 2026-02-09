import { useMemo, useState } from 'react'
import { useCorridorStore } from '../stores/useCorridorStore'
import type { DesignAlternative } from '../types/analysis'

type SortKey =
  | 'tier'
  | 'composite_score'
  | 'safety_score'
  | 'throughput_score'
  | 'cost_score'
  | 'compliance_score'
  | 'status'
  | 'improvements'

const formatScore = (value?: number | null) => {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—'
  }
  return value.toFixed(1)
}

export function DesignComparisonPanel() {
  const alternatives = useCorridorStore((state) => state.designAlternatives)
  const comparisons = useCorridorStore((state) => state.designComparisons)
  const [sortKey, setSortKey] = useState<SortKey>('composite_score')
  const [sortDirection, setSortDirection] = useState<'asc' | 'desc'>('desc')

  const comparisonCounts = useMemo(() => {
    return comparisons.reduce<Record<number, number>>((acc, comparison) => {
      if (comparison.improvement) {
        acc[comparison.design_alternative_id] = (acc[comparison.design_alternative_id] ?? 0) + 1
      }
      return acc
    }, {})
  }, [comparisons])

  const sortedAlternatives = useMemo(() => {
    const list = [...alternatives]
    const getValue = (alt: DesignAlternative) => {
      switch (sortKey) {
        case 'tier':
          return alt.tier
        case 'composite_score':
          return alt.composite_score
        case 'safety_score':
          return alt.safety_score
        case 'throughput_score':
          return alt.throughput_score
        case 'cost_score':
          return alt.cost_score
        case 'compliance_score':
          return alt.compliance_score
        case 'status':
          return alt.status
        case 'improvements':
          return comparisonCounts[alt.id] ?? 0
        default:
          return null
      }
    }

    const direction = sortDirection === 'asc' ? 1 : -1

    return list.sort((a, b) => {
      const valueA = getValue(a)
      const valueB = getValue(b)

      if (valueA === valueB) {
        return a.id - b.id
      }

      if (typeof valueA === 'string' || typeof valueB === 'string') {
        return String(valueA).localeCompare(String(valueB)) * direction
      }

      const numberA = valueA ?? Number.NEGATIVE_INFINITY
      const numberB = valueB ?? Number.NEGATIVE_INFINITY

      if (numberA < numberB) return -1 * direction
      if (numberA > numberB) return 1 * direction
      return 0
    })
  }, [alternatives, sortKey, sortDirection, comparisonCounts])

  const handleSort = (key: SortKey) => {
    if (key === sortKey) {
      setSortDirection((prev) => (prev === 'asc' ? 'desc' : 'asc'))
      return
    }
    setSortKey(key)
    setSortDirection('desc')
  }

  return (
    <section className="glass-panel p-5 space-y-4">
      <header className="flex items-start justify-between gap-4">
        <div>
          <h3 className="text-xs uppercase tracking-widest text-white/60">Design Alternatives</h3>
          <p className="text-[10px] text-white/50 mt-1">
            Compare tiered options, scores, and evaluation status at a glance.
          </p>
        </div>
        <div className="text-[10px] text-white/50">Sorted by {sortKey.replace('_', ' ')}</div>
      </header>

      {sortedAlternatives.length === 0 ? (
        <p className="text-xs text-white/40">No alternatives available yet. Run a design screen to populate options.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-white/70">
            <thead className="text-[10px] uppercase tracking-widest text-white/40">
              <tr>
                <th className="text-left py-2 pr-3">Alternative</th>
                <th className="text-left py-2 pr-3">
                  <button type="button" className="hover:text-white" onClick={() => handleSort('tier')}>
                    Tier
                  </button>
                </th>
                <th className="text-left py-2 pr-3">
                  <button type="button" className="hover:text-white" onClick={() => handleSort('composite_score')}>
                    Composite
                  </button>
                </th>
                <th className="text-left py-2 pr-3">
                  <button type="button" className="hover:text-white" onClick={() => handleSort('safety_score')}>
                    Safety
                  </button>
                </th>
                <th className="text-left py-2 pr-3">
                  <button type="button" className="hover:text-white" onClick={() => handleSort('throughput_score')}>
                    Throughput
                  </button>
                </th>
                <th className="text-left py-2 pr-3">
                  <button type="button" className="hover:text-white" onClick={() => handleSort('cost_score')}>
                    Cost
                  </button>
                </th>
                <th className="text-left py-2 pr-3">
                  <button type="button" className="hover:text-white" onClick={() => handleSort('compliance_score')}>
                    Compliance
                  </button>
                </th>
                <th className="text-left py-2 pr-3">
                  <button type="button" className="hover:text-white" onClick={() => handleSort('improvements')}>
                    Improvements
                  </button>
                </th>
                <th className="text-left py-2">
                  <button type="button" className="hover:text-white" onClick={() => handleSort('status')}>
                    Status
                  </button>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/10">
              {sortedAlternatives.map((alternative) => {
                const improvements = comparisonCounts[alternative.id] ?? 0
                return (
                  <tr key={alternative.id} data-testid="comparison-row" className="hover:bg-white/5">
                    <td className="py-3 pr-3">
                      <div className="text-white/90 font-medium">Alt {alternative.id}</div>
                      <div className="text-[10px] text-white/40">{alternative.junction_type ?? 'General'}</div>
                    </td>
                    <td className="py-3 pr-3">Tier {alternative.tier}</td>
                    <td className="py-3 pr-3 text-white/90">{formatScore(alternative.composite_score)}</td>
                    <td className="py-3 pr-3">{formatScore(alternative.safety_score)}</td>
                    <td className="py-3 pr-3">{formatScore(alternative.throughput_score)}</td>
                    <td className="py-3 pr-3">{formatScore(alternative.cost_score)}</td>
                    <td className="py-3 pr-3">{formatScore(alternative.compliance_score)}</td>
                    <td className="py-3 pr-3">
                      <span className="inline-flex items-center justify-center rounded-full bg-white/10 px-2 py-1 text-[10px] text-white/70">
                        {improvements} improved
                      </span>
                    </td>
                    <td className="py-3">
                      <span className="inline-flex items-center rounded-full bg-primary/20 px-2 py-1 text-[10px] text-primary">
                        {alternative.status}
                      </span>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
