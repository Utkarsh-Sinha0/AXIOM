export interface DocumentMeta {
  id: string;
  filename: string;
  uploaded_at: string;
  trust_level: string;
}

export type ScenarioKey = 'baseline' | 'safety' | 'throughput' | 'balanced';
export type TuningValue = number | '';

export interface ScenarioTuningState {
  global_scaling: {
    tau_factor: TuningValue;
    minGap_factor: TuningValue;
    accel_factor: TuningValue;
  };
  vtypes: Record<string, Record<string, TuningValue>>;
}

export const scenarioLabels: Record<ScenarioKey, string> = {
  baseline: 'Baseline',
  safety: 'Safety',
  throughput: 'Throughput',
  balanced: 'Balanced',
};

export const scenarioOrder: ScenarioKey[] = ['baseline', 'safety', 'throughput', 'balanced'];

export const vtypeLabels: Record<string, string> = {
  moto: 'Motorcycle',
  auto: 'Auto-rickshaw',
  erick: 'E-rickshaw',
  car: 'Car',
  bus: 'Bus',
  truck: 'Truck',
};

export const vtypeOrder = ['moto', 'auto', 'erick', 'car', 'bus', 'truck'];

export const isIndiaLocation = (lat: number, lon: number) => lat >= 6 && lat <= 37.5 && lon >= 68 && lon <= 98.5;

export const roadTypeDescriptions: Record<string, { description: string; example: string }> = {
  urban: {
    description: 'Dense city streets with frequent crossings, parking friction, and pedestrian conflicts.',
    example: 'CBD grids, market streets, or mixed-use corridors.',
  },
  highway: {
    description: 'High-speed arterials or express corridors with high throughput focus.',
    example: 'Ring roads, expressways, or primary arterials.',
  },
  rural: {
    description: 'Lower-density roads with longer sight distances and fewer conflicts.',
    example: 'Village connectors or peri-urban feeder roads.',
  },
  junction: {
    description: 'Intersection-focused analysis with stronger weight on turning conflicts.',
    example: 'A 4-way signalized junction or a roundabout candidate.',
  },
};

export const datasetModeInfo: Record<string, { description: string; example: string }> = {
  synthetic: {
    description: 'Uses modeled demand with corridor class + radius. Best for early-stage feasibility.',
    example: 'Use when no traffic counts are available yet.',
  },
  observed: {
    description: 'Uses uploaded datasets (CSV/GTFS/OSM/PDF OCR) to calibrate demand.',
    example: 'Upload survey counts or a GTFS bundle to ground the model.',
  },
  external: {
    description: 'Pulls live traffic/weather snapshots and merges with OSM geometry.',
    example: 'Use for quick situational checks before full surveys arrive.',
  },
};

export const tuningFields = [
  { key: 'tau', label: 'Tau' },
  { key: 'minGap', label: 'Min Gap' },
  { key: 'accel', label: 'Accel' },
  { key: 'minGapLat', label: 'Min Gap Lat' },
  { key: 'lcPushy', label: 'LC Pushy' },
  { key: 'lcSpeedGain', label: 'LC Speed Gain' },
  { key: 'lcAssertive', label: 'LC Assertive' },
  { key: 'lcImpatience', label: 'LC Impatience' },
  { key: 'speedFactor', label: 'Speed Factor' },
  { key: 'speedDev', label: 'Speed Dev' },
];

const indianBaseVtypeDefaults: Record<string, Record<string, TuningValue>> = {
  moto: {
    tau: 0.8,
    minGap: 0.2,
    accel: 3.5,
    minGapLat: 0.1,
    lcPushy: 1.0,
    lcSpeedGain: 10.0,
    lcAssertive: '',
    lcImpatience: '',
    speedFactor: '',
    speedDev: '',
  },
  auto: {
    tau: '',
    minGap: 0.5,
    accel: 2.0,
    minGapLat: 0.15,
    lcPushy: '',
    lcSpeedGain: '',
    lcAssertive: 2.5,
    lcImpatience: 0.8,
    speedFactor: '',
    speedDev: '',
  },
  bus: {
    tau: '',
    minGap: 1.5,
    accel: 1.2,
    minGapLat: 0.5,
    lcPushy: 0.8,
    lcSpeedGain: '',
    lcAssertive: '',
    lcImpatience: '',
    speedFactor: '',
    speedDev: '',
  },
  truck: {
    tau: 1.2,
    minGap: 1.6,
    accel: 1.1,
    minGapLat: 0.5,
    lcPushy: 0.6,
    lcSpeedGain: 3.0,
    lcAssertive: '',
    lcImpatience: '',
    speedFactor: '',
    speedDev: '',
  },
  erick: {
    tau: '',
    minGap: 0.5,
    accel: 1.5,
    minGapLat: '',
    lcPushy: '',
    lcSpeedGain: '',
    lcAssertive: '',
    lcImpatience: '',
    speedFactor: '',
    speedDev: '',
  },
  car: {
    tau: 0.8,
    minGap: 0.8,
    accel: 2.6,
    minGapLat: 0.2,
    lcPushy: 0.8,
    lcSpeedGain: 10.0,
    lcAssertive: 2.5,
    lcImpatience: '',
    speedFactor: '',
    speedDev: '',
  },
};

export const indianScenarioTuning: Record<ScenarioKey, ScenarioTuningState> = {
  baseline: {
    global_scaling: { tau_factor: 1.0, minGap_factor: 1.0, accel_factor: 1.0 },
    vtypes: {
      moto: { ...indianBaseVtypeDefaults.moto },
      auto: { ...indianBaseVtypeDefaults.auto },
      bus: { ...indianBaseVtypeDefaults.bus },
      truck: { ...indianBaseVtypeDefaults.truck },
      erick: { ...indianBaseVtypeDefaults.erick },
      car: { ...indianBaseVtypeDefaults.car },
    },
  },
  safety: {
    global_scaling: { tau_factor: 1.2, minGap_factor: 1.2, accel_factor: 0.9 },
    vtypes: {
      moto: { ...indianBaseVtypeDefaults.moto, speedFactor: 0.9, speedDev: 0.04, lcPushy: 0.6, lcSpeedGain: 6.0 },
      auto: { ...indianBaseVtypeDefaults.auto, speedFactor: 0.9, speedDev: 0.04, lcAssertive: 2.0, lcImpatience: 0.5 },
      bus: { ...indianBaseVtypeDefaults.bus, speedFactor: 0.9, speedDev: 0.03, lcPushy: 0.6 },
      truck: { ...indianBaseVtypeDefaults.truck, speedFactor: 0.88, speedDev: 0.03, lcPushy: 0.5 },
      erick: { ...indianBaseVtypeDefaults.erick, speedFactor: 0.9, speedDev: 0.04 },
      car: { ...indianBaseVtypeDefaults.car, speedFactor: 0.92, speedDev: 0.04, lcPushy: 0.6 },
    },
  },
  throughput: {
    global_scaling: { tau_factor: 0.85, minGap_factor: 0.85, accel_factor: 1.15 },
    vtypes: {
      moto: { ...indianBaseVtypeDefaults.moto, speedFactor: 1.1, speedDev: 0.08, lcPushy: 1.1, lcSpeedGain: 12.0 },
      auto: { ...indianBaseVtypeDefaults.auto, speedFactor: 1.06, speedDev: 0.06, lcAssertive: 2.7, lcImpatience: 0.9 },
      bus: { ...indianBaseVtypeDefaults.bus, speedFactor: 1.03, speedDev: 0.05, lcPushy: 0.9 },
      truck: { ...indianBaseVtypeDefaults.truck, speedFactor: 1.02, speedDev: 0.05, lcPushy: 0.7 },
      erick: { ...indianBaseVtypeDefaults.erick, speedFactor: 1.02, speedDev: 0.05 },
      car: { ...indianBaseVtypeDefaults.car, speedFactor: 1.06, speedDev: 0.06, lcPushy: 0.9 },
    },
  },
  balanced: {
    global_scaling: { tau_factor: 1.0, minGap_factor: 1.0, accel_factor: 1.0 },
    vtypes: {
      moto: { ...indianBaseVtypeDefaults.moto, speedFactor: 0.98, speedDev: 0.05 },
      auto: { ...indianBaseVtypeDefaults.auto, speedFactor: 0.98, speedDev: 0.05, lcAssertive: 2.5 },
      bus: { ...indianBaseVtypeDefaults.bus, speedFactor: 0.97, speedDev: 0.04 },
      truck: { ...indianBaseVtypeDefaults.truck, speedFactor: 0.96, speedDev: 0.04 },
      erick: { ...indianBaseVtypeDefaults.erick, speedFactor: 0.97, speedDev: 0.05 },
      car: { ...indianBaseVtypeDefaults.car, speedFactor: 0.98, speedDev: 0.05 },
    },
  },
};

const globalBaseVtypeDefaults: Record<string, Record<string, TuningValue>> = {
  moto: {
    tau: 1.0,
    minGap: 1.0,
    accel: 2.5,
    minGapLat: 0.5,
    lcPushy: 0.3,
    lcSpeedGain: 2.0,
    lcAssertive: '',
    lcImpatience: '',
    speedFactor: '',
    speedDev: '',
  },
  auto: {
    tau: 1.0,
    minGap: 1.2,
    accel: 1.8,
    minGapLat: 0.6,
    lcPushy: 0.2,
    lcSpeedGain: 1.5,
    lcAssertive: 1.2,
    lcImpatience: 0.2,
    speedFactor: '',
    speedDev: '',
  },
  bus: {
    tau: 1.2,
    minGap: 2.0,
    accel: 1.2,
    minGapLat: 0.8,
    lcPushy: 0.2,
    lcSpeedGain: 1.0,
    lcAssertive: '',
    lcImpatience: '',
    speedFactor: '',
    speedDev: '',
  },
  truck: {
    tau: 1.3,
    minGap: 2.2,
    accel: 1.1,
    minGapLat: 0.9,
    lcPushy: 0.2,
    lcSpeedGain: 1.0,
    lcAssertive: '',
    lcImpatience: '',
    speedFactor: '',
    speedDev: '',
  },
  erick: {
    tau: 1.0,
    minGap: 1.0,
    accel: 1.5,
    minGapLat: 0.6,
    lcPushy: 0.2,
    lcSpeedGain: 1.0,
    lcAssertive: '',
    lcImpatience: '',
    speedFactor: '',
    speedDev: '',
  },
  car: {
    tau: 1.0,
    minGap: 2.0,
    accel: 2.6,
    minGapLat: 0.7,
    lcPushy: 0.3,
    lcSpeedGain: 2.0,
    lcAssertive: 1.2,
    lcImpatience: 0.2,
    speedFactor: '',
    speedDev: '',
  },
};

export const globalScenarioTuning: Record<ScenarioKey, ScenarioTuningState> = {
  baseline: {
    global_scaling: { tau_factor: 1.0, minGap_factor: 1.0, accel_factor: 1.0 },
    vtypes: {
      moto: { ...globalBaseVtypeDefaults.moto },
      auto: { ...globalBaseVtypeDefaults.auto },
      bus: { ...globalBaseVtypeDefaults.bus },
      truck: { ...globalBaseVtypeDefaults.truck },
      erick: { ...globalBaseVtypeDefaults.erick },
      car: { ...globalBaseVtypeDefaults.car },
    },
  },
  safety: {
    global_scaling: { tau_factor: 1.15, minGap_factor: 1.15, accel_factor: 0.9 },
    vtypes: {
      moto: { ...globalBaseVtypeDefaults.moto, speedFactor: 0.95, speedDev: 0.05 },
      auto: { ...globalBaseVtypeDefaults.auto, speedFactor: 0.95, speedDev: 0.05 },
      bus: { ...globalBaseVtypeDefaults.bus, speedFactor: 0.92, speedDev: 0.04 },
      truck: { ...globalBaseVtypeDefaults.truck, speedFactor: 0.9, speedDev: 0.04 },
      erick: { ...globalBaseVtypeDefaults.erick, speedFactor: 0.95, speedDev: 0.05 },
      car: { ...globalBaseVtypeDefaults.car, speedFactor: 0.94, speedDev: 0.05 },
    },
  },
  throughput: {
    global_scaling: { tau_factor: 0.9, minGap_factor: 0.9, accel_factor: 1.1 },
    vtypes: {
      moto: { ...globalBaseVtypeDefaults.moto, speedFactor: 1.05, speedDev: 0.07 },
      auto: { ...globalBaseVtypeDefaults.auto, speedFactor: 1.03, speedDev: 0.06 },
      bus: { ...globalBaseVtypeDefaults.bus, speedFactor: 1.02, speedDev: 0.05 },
      truck: { ...globalBaseVtypeDefaults.truck, speedFactor: 1.01, speedDev: 0.05 },
      erick: { ...globalBaseVtypeDefaults.erick, speedFactor: 1.02, speedDev: 0.06 },
      car: { ...globalBaseVtypeDefaults.car, speedFactor: 1.04, speedDev: 0.06 },
    },
  },
  balanced: {
    global_scaling: { tau_factor: 1.0, minGap_factor: 1.0, accel_factor: 1.0 },
    vtypes: {
      moto: { ...globalBaseVtypeDefaults.moto, speedFactor: 1.0, speedDev: 0.06 },
      auto: { ...globalBaseVtypeDefaults.auto, speedFactor: 1.0, speedDev: 0.06 },
      bus: { ...globalBaseVtypeDefaults.bus, speedFactor: 0.98, speedDev: 0.05 },
      truck: { ...globalBaseVtypeDefaults.truck, speedFactor: 0.98, speedDev: 0.05 },
      erick: { ...globalBaseVtypeDefaults.erick, speedFactor: 1.0, speedDev: 0.06 },
      car: { ...globalBaseVtypeDefaults.car, speedFactor: 1.0, speedDev: 0.06 },
    },
  },
};
