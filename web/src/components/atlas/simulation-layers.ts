export type SimulationLayerKey = "population" | "coverage" | "network";

export type SimulationLayers = Record<SimulationLayerKey, boolean>;

const STEP_LAYER_DEFAULTS: readonly SimulationLayers[] = [
  { population: true, coverage: false, network: false },
  { population: true, coverage: false, network: false },
  { population: true, coverage: true, network: false },
  { population: true, coverage: false, network: true },
];

export function simulationLayersForStep(step: number): SimulationLayers {
  const safeStep = Math.max(0, Math.min(STEP_LAYER_DEFAULTS.length - 1, step));
  return { ...STEP_LAYER_DEFAULTS[safeStep] };
}
