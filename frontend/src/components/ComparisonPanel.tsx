import { DesignComparisonPanel } from './DesignComparisonPanel'
import { ParetoChart } from './ParetoChart'

export function ComparisonPanel() {
  return (
    <div className="space-y-4">
      <DesignComparisonPanel />
      <ParetoChart title="Pareto Insights" />
    </div>
  )
}
