export type SimulationLayerKey =
  | "population"
  | "populationDensity"
  | "nominalRange"
  | "losCoverage"
  | "buildings"
  | "network";

export type SimulationLayers = Record<SimulationLayerKey, boolean>;

const STEP_LAYER_DEFAULTS: readonly SimulationLayers[] = [
  {
    population: true,
    populationDensity: false,
    nominalRange: false,
    losCoverage: false,
    buildings: false,
    network: false,
  },
  {
    population: true,
    populationDensity: false,
    nominalRange: true,
    losCoverage: false,
    buildings: false,
    network: false,
  },
  {
    population: true,
    populationDensity: false,
    nominalRange: true,
    losCoverage: true,
    buildings: false,
    network: false,
  },
  {
    population: true,
    populationDensity: false,
    // En la solución final el mapa filtra esta capa a las k antenas elegidas,
    // de modo que los anillos comparan alcance teórico con cobertura LOS sin
    // mostrar los radios de todas las candidatas.
    nominalRange: true,
    losCoverage: true,
    buildings: false,
    network: true,
  },
  {
    population: true,
    populationDensity: false,
    nominalRange: true,
    losCoverage: true,
    buildings: false,
    network: true,
  },
];

export function simulationLayersForStep(step: number): SimulationLayers {
  const safeStep = Math.max(0, Math.min(STEP_LAYER_DEFAULTS.length - 1, step));
  return { ...STEP_LAYER_DEFAULTS[safeStep] };
}
