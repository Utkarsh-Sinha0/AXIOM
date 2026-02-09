import React from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { ChevronDown } from 'lucide-react';
import { HoverInfo } from '../../../shared/HoverInfo';
import {
  scenarioLabels,
  scenarioOrder,
  tuningFields,
  vtypeLabels,
  vtypeOrder,
} from '../config';
import type {
  ScenarioKey,
  ScenarioTuningState,
  TuningValue,
} from '../config';

interface SumoTuningSectionProps {
  isOpen: boolean;
  onToggleOpen: () => void;
  sumoTuningEnabled: boolean;
  onSumoTuningEnabledChange: (value: boolean) => void;
  sumoUseDefaults: boolean;
  onSumoUseDefaultsChange: (value: boolean) => void;
  baselineOverride: boolean;
  onBaselineOverrideChange: (value: boolean) => void;
  regionLabel: string;
  onResetDefaults: () => void;
  scenarioTuning: Record<ScenarioKey, ScenarioTuningState>;
  scenarioOpen: Record<ScenarioKey, boolean>;
  onToggleScenarioOpen: (scenario: ScenarioKey) => void;
  onUpdateGlobalScaling: (
    scenario: ScenarioKey,
    key: keyof ScenarioTuningState['global_scaling'],
    value: TuningValue,
  ) => void;
  onUpdateVTypeParam: (
    scenario: ScenarioKey,
    vtype: string,
    param: string,
    value: TuningValue,
  ) => void;
}

export const SumoTuningSection: React.FC<SumoTuningSectionProps> = ({
  isOpen,
  onToggleOpen,
  sumoTuningEnabled,
  onSumoTuningEnabledChange,
  sumoUseDefaults,
  onSumoUseDefaultsChange,
  baselineOverride,
  onBaselineOverrideChange,
  regionLabel,
  onResetDefaults,
  scenarioTuning,
  scenarioOpen,
  onToggleScenarioOpen,
  onUpdateGlobalScaling,
  onUpdateVTypeParam,
}) => {
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <div>
          <label className="text-xs font-semibold text-slate-500 uppercase tracking-widest">SUMO Tuning (Advanced)</label>
          <p className="text-[11px] text-slate-400">Override per-vehicle parameters for each scenario.</p>
        </div>
        <button
          type="button"
          onClick={onToggleOpen}
          className="h-8 w-8 rounded-full border border-white/60 bg-white/60 text-slate-500 hover:text-slate-700 transition"
          aria-label={isOpen ? 'Collapse SUMO tuning' : 'Expand SUMO tuning'}
        >
          <motion.span
            className="flex items-center justify-center"
            animate={{ rotate: isOpen ? 0 : -90 }}
            transition={{ type: 'spring', stiffness: 240, damping: 22 }}
          >
            <ChevronDown size={16} />
          </motion.span>
        </button>
      </div>

      <div className="space-y-2">
        <HoverInfo
          title="SUMO overrides"
          status={sumoTuningEnabled ? 'Current: Enabled' : 'Current: Disabled'}
          description="Turns on per-vehicle and global tuning for each scenario. Use when you have calibrated values."
          example="Enable to override tau/minGap for motorcycles during peak hours."
          positionClassName="top-full left-0 mt-2"
        >
          <label className="flex items-center gap-2 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={sumoTuningEnabled}
              onChange={(event) => onSumoTuningEnabledChange(event.target.checked)}
            />
            Enable custom SUMO overrides
          </label>
        </HoverInfo>
        <HoverInfo
          title="Standards fallback"
          status={sumoUseDefaults ? 'Current: On' : 'Current: Off'}
          description="Applies regional default vType parameters when custom fields are blank."
          example="Leave on for safety so SUMO never runs with missing parameters."
          positionClassName="top-full left-0 mt-2"
        >
          <label className="flex items-center gap-2 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={sumoUseDefaults}
              onChange={(event) => onSumoUseDefaultsChange(event.target.checked)}
              disabled={!sumoTuningEnabled}
            />
            Use global standards as fallback
          </label>
        </HoverInfo>
        <HoverInfo
          title="Baseline overrides"
          status={baselineOverride ? 'Current: Enabled' : 'Current: Disabled'}
          description="Allows the baseline scenario to use custom tuning instead of fixed defaults."
          example="Turn on if the existing site already uses aggressive signal timing."
          positionClassName="top-full left-0 mt-2"
        >
          <label className="flex items-center gap-2 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={baselineOverride}
              onChange={(event) => onBaselineOverrideChange(event.target.checked)}
              disabled={!sumoTuningEnabled}
            />
            Allow baseline overrides
          </label>
        </HoverInfo>
        <div className="text-[11px] text-slate-400">
          Detected region: <span className="text-slate-600 font-semibold">{regionLabel}</span>. Presets auto-refine when location changes.
        </div>
        <button
          type="button"
          onClick={onResetDefaults}
          className="text-[11px] text-primary underline underline-offset-4"
        >
          Reset to detected defaults
        </button>
      </div>

      <AnimatePresence initial={false}>
        {isOpen && sumoTuningEnabled && (
          <motion.div
            className="space-y-4"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.25 }}
          >
            {scenarioOrder.map((scenarioKey) => {
              const baselineDisabled = scenarioKey === 'baseline' && !baselineOverride;
              return (
                <div
                  key={scenarioKey}
                  className={`rounded-2xl border border-white/40 bg-white/10 p-3 ${baselineDisabled ? 'opacity-60 pointer-events-none' : ''}`}
                >
                  <button
                    type="button"
                    onClick={() => onToggleScenarioOpen(scenarioKey)}
                    className="w-full flex items-center justify-between text-sm font-semibold text-slate-700"
                  >
                    {scenarioLabels[scenarioKey]}
                    <motion.span
                      animate={{ rotate: scenarioOpen[scenarioKey] ? 0 : -90 }}
                      transition={{ type: 'spring', stiffness: 240, damping: 22 }}
                    >
                      <ChevronDown size={16} />
                    </motion.span>
                  </button>

                  <AnimatePresence initial={false}>
                    {scenarioOpen[scenarioKey] && (
                      <motion.div
                        className="mt-3 space-y-4"
                        initial={{ height: 0, opacity: 0 }}
                        animate={{ height: 'auto', opacity: 1 }}
                        exit={{ height: 0, opacity: 0 }}
                        transition={{ duration: 0.2 }}
                      >
                        <div className="grid grid-cols-3 gap-2">
                          {(['tau_factor', 'minGap_factor', 'accel_factor'] as const).map((key) => (
                            <div key={key} className="space-y-1">
                              <label className="text-[10px] uppercase tracking-widest text-slate-400">{key.replace('_', ' ')}</label>
                              <input
                                type="number"
                                step="0.01"
                                value={scenarioTuning[scenarioKey].global_scaling[key]}
                                onChange={(event) =>
                                  onUpdateGlobalScaling(
                                    scenarioKey,
                                    key,
                                    event.target.value === '' ? '' : Number(event.target.value),
                                  )
                                }
                                className="floating-input text-xs text-center"
                              />
                            </div>
                          ))}
                        </div>

                        <div className="space-y-3">
                          {vtypeOrder.map((vtype) => (
                            <div key={vtype} className="rounded-xl border border-white/30 bg-white/5 p-3">
                              <div className="text-xs font-semibold text-slate-600 mb-2">{vtypeLabels[vtype]}</div>
                              <div className="grid grid-cols-3 gap-2">
                                {tuningFields.map((field) => (
                                  <div key={`${vtype}-${field.key}`} className="space-y-1">
                                    <label className="text-[10px] uppercase tracking-widest text-slate-400">
                                      {field.label}
                                    </label>
                                    <input
                                      type="number"
                                      step="0.01"
                                      value={scenarioTuning[scenarioKey].vtypes[vtype][field.key] ?? ''}
                                      onChange={(event) =>
                                        onUpdateVTypeParam(
                                          scenarioKey,
                                          vtype,
                                          field.key,
                                          event.target.value === '' ? '' : Number(event.target.value),
                                        )
                                      }
                                      className="floating-input text-xs text-center"
                                    />
                                  </div>
                                ))}
                              </div>
                            </div>
                          ))}
                        </div>
                      </motion.div>
                    )}
                  </AnimatePresence>
                </div>
              );
            })}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};
