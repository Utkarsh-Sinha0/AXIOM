import React, { useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import { AlertCircle, CheckCircle, DollarSign, Activity, Shield, Scale, Zap } from 'lucide-react'
import { useCorridorStore } from '../stores/useCorridorStore'

type TabKey = 'trial' | 'safety' | 'balanced' | 'efficiency'

export const DesignReport: React.FC = () => {
  const {
    trialPlan,
    designAlternatives,
    selectedDesignAlternativeId,
    baselineMetrics,
  } = useCorridorStore()
  const [activeTab, setActiveTab] = useState<TabKey>('trial')

  const selectedDesign = useMemo(() => {
    if (selectedDesignAlternativeId) {
      return designAlternatives.find((alt) => alt.id === selectedDesignAlternativeId)
    }
    return designAlternatives[0]
  }, [designAlternatives, selectedDesignAlternativeId])

  const score = selectedDesign?.compliance_score ?? selectedDesign?.composite_score ?? 0
  const trialPhases = trialPlan?.phases ?? []

  return (
    <motion.div
      className="fixed right-8 top-24 bottom-24 w-96 glass-panel z-40 overflow-hidden flex flex-col"
      initial={{ x: 400 }}
      animate={{ x: 0 }}
      transition={{ type: 'spring', damping: 25 }}
    >
      <div className="p-6 border-b border-gray-100 bg-white/50 backdrop-blur-sm">
        <h2 className="text-xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-primary to-secondary">
          Engineering Report
        </h2>
        <div className="flex items-center space-x-2 mt-1">
          <span className="text-xs font-bold text-gray-400 uppercase tracking-wider">Confidence Score</span>
          <div className="flex-1 h-2 bg-gray-200 rounded-full overflow-hidden">
            <motion.div
              className="h-full bg-success"
              initial={{ width: 0 }}
              animate={{ width: `${Math.min(100, Math.max(0, score))}%` }}
              transition={{ duration: 1, delay: 0.5 }}
            />
          </div>
          <span className="text-xs font-bold text-success">{Math.round(score)}%</span>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        <div className="flex bg-surface p-1 rounded-xl gap-1">
          <button
            onClick={() => setActiveTab('trial')}
            className={`flex-1 py-2 rounded-lg flex flex-col items-center transition-all ${activeTab === 'trial' ? 'bg-white shadow-card text-accent' : 'text-gray-400'
              }`}
          >
            <div className="bg-accent/10 p-1 rounded-full">
              <AlertCircle size={14} className="text-accent" />
            </div>
            <span className="text-[10px] font-bold mt-1">Trial Phase</span>
          </button>
          <button
            onClick={() => setActiveTab('safety')}
            className={`flex-1 py-1 rounded-lg flex flex-col items-center transition-all ${activeTab === 'safety' ? 'bg-white shadow-card text-success' : 'text-gray-400'
              }`}
          >
            <Shield size={16} />
            <span className="text-[10px] font-bold mt-1">Safety</span>
          </button>
          <button
            onClick={() => setActiveTab('balanced')}
            className={`flex-1 py-1 rounded-lg flex flex-col items-center transition-all ${activeTab === 'balanced' ? 'bg-white shadow-card text-primary' : 'text-gray-400'
              }`}
          >
            <Scale size={16} />
            <span className="text-[10px] font-bold mt-1">Balanced</span>
          </button>
          <button
            onClick={() => setActiveTab('efficiency')}
            className={`flex-1 py-1 rounded-lg flex flex-col items-center transition-all ${activeTab === 'efficiency' ? 'bg-white shadow-card text-secondary' : 'text-gray-400'
              }`}
          >
            <Zap size={16} />
            <span className="text-[10px] font-bold mt-1">Flow</span>
          </button>
        </div>

        <motion.div
          key={activeTab}
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="physics-card bg-white border border-gray-100"
        >
          <h3 className="font-bold text-lg text-gray-800 mb-2">
            {selectedDesign ? `Recommended: ${selectedDesign.junction_type}` : 'Awaiting recommendations'}
          </h3>
          <p className="text-sm text-gray-600 leading-relaxed">
            {baselineMetrics
              ? `Baseline delay ${baselineMetrics.delay_sec ?? 'N/A'} sec with throughput ${baselineMetrics.throughput_vph ?? 'N/A'
              } vph.`
              : 'Baseline metrics will appear once the analysis completes.'}
          </p>
        </motion.div>

        <div className="grid grid-cols-2 gap-4">
          <div className="p-4 rounded-2xl bg-blue-50 border border-blue-100">
            <div className="text-blue-500 mb-2">
              <DollarSign size={20} />
            </div>
            <div className="text-2xl font-bold text-blue-700">{trialPlan?.estimated_cost ?? 'TBD'}</div>
            <div className="text-xs text-blue-600 font-medium">Est. Cost</div>
          </div>
          <div className="p-4 rounded-2xl bg-green-50 border border-green-100">
            <div className="text-green-500 mb-2">
              <Activity size={20} />
            </div>
            <div className="text-2xl font-bold text-green-700">{trialPlan?.payback_period ?? 'TBD'}</div>
            <div className="text-xs text-green-600 font-medium">Payback Period</div>
          </div>
        </div>

        <div>
          <h4 className="font-bold text-gray-800 mb-3 flex items-center">
            <CheckCircle size={16} className="mr-2 text-primary" /> Implementation Plan
          </h4>
          <div className="space-y-3 relative pl-4 border-l-2 border-dashed border-gray-200">
            {(trialPhases.length ? trialPhases : []).map((phase: any, index: number) => (
              <div key={index} className="relative">
                <div className="absolute -left-[21px] top-1 w-3 h-3 rounded-full bg-white border-2 border-primary" />
                <div className="text-xs font-bold text-gray-500">{phase.step ?? phase.label ?? `Phase ${index + 1}`}</div>
                <div className="text-sm font-medium text-gray-800">{phase.action ?? phase.focus ?? 'Pending'}</div>
                {phase.status && (
                  <div className="text-[10px] inline-block px-2 py-0.5 rounded-full bg-gray-100 text-gray-500 mt-1">
                    {phase.status}
                  </div>
                )}
              </div>
            ))}
            {!trialPhases.length && (
              <div className="text-xs text-gray-400">Trial plan will appear after evaluation.</div>
            )}
          </div>
        </div>
      </div>

      <div className="p-4 border-t border-gray-100 bg-gray-50">
        <button className="w-full glass-button bg-primary text-white hover:bg-primary/90">
          Download Detailed PDF
        </button>
      </div>
    </motion.div>
  )
}
