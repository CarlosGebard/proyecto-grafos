"use client";

import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  ChevronLeft,
  ChevronRight,
  CircleDot,
  Building2,
  Grid2X2,
  Layers3,
  ListChecks,
  Minus,
  Plus,
  RotateCcw,
  Route,
  RadioTower,
  Scan,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  formatCoord,
  formatNumber,
  type Pilot,
  type SimulationBundle,
} from "@/lib/pilots";
import type {
  AntennaInspection,
  MapZoomApi,
} from "@/components/atlas/chile-map";
import {
  simulationLayersForStep,
  type SimulationLayerKey,
  type SimulationLayers,
} from "@/components/atlas/simulation-layers";

type SimulationViewProps = {
  pilot: Pilot;
  bundle: SimulationBundle;
  onExit: () => void;
  /** notifica al mapa el paso actual de la secuencia */
  onStepChange: (step: number) => void;
  /** API de zoom del mapa MapLibre real */
  zoomApi: { current: MapZoomApi };
  /** nivel de zoom actual del mapa (para la lectura del panel) */
  zoomLevel: number | null;
  /** evita interrumpir el vuelo inicial con controles prematuros */
  mapSettled: boolean;
  /** capas analíticas visibles sobre el mapa */
  layerVisibility: SimulationLayers;
  onLayerVisibilityChange: (layers: SimulationLayers) => void;
  antennaInspection: AntennaInspection;
};

const LAYER_CONTROLS: readonly {
  key: SimulationLayerKey;
  label: string;
  icon: typeof CircleDot;
  availableFrom: number;
  description?: string;
}[] = [
  { key: "population", label: "Población", icon: CircleDot, availableFrom: 0 },
  {
    key: "populationDensity",
    label: "Densidad 100 m",
    icon: Grid2X2,
    availableFrom: 0,
    description: "Celdas GHS-POP con población, recortadas a la ventana piloto",
  },
  { key: "nominalRange", label: "Alcance nominal", icon: Scan, availableFrom: 1 },
  { key: "losCoverage", label: "Cobertura LOS", icon: Scan, availableFrom: 2 },
  { key: "buildings", label: "Edificaciones", icon: Building2, availableFrom: 2 },
  { key: "network", label: "Antenas y red", icon: RadioTower, availableFrom: 3 },
];

const STEP_TITLES = [
  {
    title: "¿Dónde vive la población que buscamos cubrir?",
    copy: "Cada punto es una localidad rural del piloto y su tamaño representa la población censada.",
  },
  {
    title: "¿Dónde podrían instalarse las antenas?",
    copy: "El criterio territorial propone anclas, intersecciones de cobertura y sitios altos; luego elimina ubicaciones incompatibles.",
  },
  {
    title: "¿Hasta dónde llega realmente una antena?",
    copy: "Para las antenas de la solución, el anillo discontinuo muestra el radio nominal y la superficie verde lo que permanece visible después de considerar el relieve.",
  },
  {
    title: "¿Qué combinación cubre más sin desconectar la red?",
    copy: "El mapa responde con las antenas elegidas, sus radios nominales, la cobertura LOS y los enlaces mínimos que las mantienen conectadas.",
  },
  {
    title: "¿Por qué se fijó un máximo de cinco antenas?",
    copy: "Cinco es el presupuesto experimental común, no una cantidad calculada. La curva muestra cuánta población adicional aporta permitir de una a cinco antenas.",
  },
] as const;

const MAX_STEP = STEP_TITLES.length - 1;

export function SimulationView({
  pilot,
  bundle,
  onExit,
  onStepChange,
  zoomApi,
  zoomLevel,
  mapSettled,
  layerVisibility,
  onLayerVisibilityChange,
  antennaInspection,
}: SimulationViewProps) {
  const [step, setStep] = useState(0);
  const [showRestrictions, setShowRestrictions] = useState(false);

  /* notificar al mapa el paso actual */
  useEffect(() => {
    onStepChange(step);
  }, [step, onStepChange]);

  const reset = () => {
    setStep(0);
    setShowRestrictions(false);
    onLayerVisibilityChange(simulationLayersForStep(0));
  };
  const next = () => setStep((s) => Math.min(MAX_STEP, s + 1));
  const prev = () => setStep((s) => Math.max(0, s - 1));

  const m = bundle.metrics;
  const showSolution = step >= 3;
  const showBudgetCurve = step === MAX_STEP;
  const curve = bundle.budgetCurve;
  const finalCurvePoint = curve[curve.length - 1];
  const minimumAtFinal = finalCurvePoint
    ? curve.find((point) => point.population === finalCurvePoint.population)?.antennas
    : null;
  const selectedRangeLabel = m.selectedRangeCounts
    .map(({ antennas, rangeKm }) => `${antennas} × ${rangeKm} km`)
    .join(" · ");
  const zoomLabel = mapSettled ? (zoomApi.current?.label() ?? "NIVEL 1 DE 1") : "ENCUADRANDO ZONA";
  const canZoomOut = mapSettled && (zoomApi.current?.canZoomOut() ?? false);
  const canZoomIn = mapSettled && (zoomApi.current?.canZoomIn() ?? false);
  const defaultLayers = simulationLayersForStep(step);
  const layersCustomized = LAYER_CONTROLS.some(
    ({ key }) => layerVisibility[key] !== defaultLayers[key],
  );
  const showCandidateLegend = step >= 1 && !showSolution;
  const showCoverageLegend = step >= 2 && layerVisibility.losCoverage;
  const showNetworkLegend = showSolution && layerVisibility.network;
  const hasVisibleLegend =
    layerVisibility.population ||
    layerVisibility.populationDensity ||
    layerVisibility.nominalRange ||
    layerVisibility.losCoverage ||
    layerVisibility.buildings ||
    showCandidateLegend ||
    showCoverageLegend ||
    showNetworkLegend;

  const toggleLayer = (key: SimulationLayerKey) => {
    onLayerVisibilityChange({
      ...layerVisibility,
      [key]: !layerVisibility[key],
    });
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.5, ease: "easeOut" }}
      className="pointer-events-none absolute inset-0 z-50"
      role="region"
      aria-label={`Simulación del piloto ${pilot.name}`}
    >
      {/* ── columna izquierda: control, restricciones y leyenda ── */}
      <div className="thin-scroll pointer-events-none absolute left-4 right-4 top-16 flex max-h-[40dvh] w-auto flex-col gap-3 overflow-y-auto sm:inset-y-4 sm:right-auto sm:max-h-none sm:w-[min(92vw,320px)] sm:overflow-visible">
        {/* panel de control */}
        <div className="pointer-events-auto shrink-0 rounded-lg border border-white/10 bg-night-2/90 p-4 backdrop-blur-sm">
        <p
          className="text-[10px] tracking-[0.2em] text-signal"
          style={{ fontFamily: "var(--font-carto)" }}
        >
          {formatCoord(pilot.center[1], pilot.center[0])}
        </p>
        <h2
          className="mt-1 text-xl font-medium text-white"
          style={{ fontFamily: "var(--font-display)" }}
        >
          {pilot.name}
        </h2>
        <p className="mb-3 text-xs text-white/55">
          {pilot.subtitle} · SUBDERE / Censo 2017 · motor exacto
        </p>

        <div className="grid grid-cols-2 gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={prev}
            disabled={!mapSettled || step === 0}
            aria-label="Paso anterior"
            className="map-focus border-white/20 bg-transparent text-white hover:bg-white/10 hover:text-white"
          >
            <ChevronLeft className="h-3.5 w-3.5" aria-hidden />
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={next}
            disabled={!mapSettled || step === MAX_STEP}
            aria-label="Paso siguiente"
            className="map-focus border-white/20 bg-transparent text-white hover:bg-white/10 hover:text-white"
          >
            <ChevronRight className="h-3.5 w-3.5" aria-hidden />
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={reset}
            className="map-focus border-white/20 bg-transparent text-white hover:bg-white/10 hover:text-white"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden /> Reinicio
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setShowRestrictions((s) => !s)}
            aria-expanded={showRestrictions}
            className="map-focus border-white/20 bg-transparent text-white hover:bg-white/10 hover:text-white"
          >
            <ListChecks className="h-3.5 w-3.5" aria-hidden /> Restricciones
          </Button>
          <div
            className="col-span-2 flex items-center gap-1.5 rounded-md border border-white/20 px-1.5"
            role="group"
            aria-label="Zoom del mapa"
          >
            <button
              onClick={() => zoomApi.current?.zoomOut()}
              aria-label="Alejar zoom"
              disabled={!canZoomOut}
              className="map-focus rounded p-1.5 text-white/80 transition-colors hover:bg-white/10 hover:text-white disabled:cursor-not-allowed disabled:opacity-25"
            >
              <Minus className="h-3.5 w-3.5" aria-hidden />
            </button>
            <span
              className="flex-1 text-center text-[11px] text-white/60"
              style={{ fontFamily: "var(--font-carto)" }}
            >
              {zoomLevel != null ? zoomLabel : "ENCUADRANDO ZONA"}
            </span>
            <button
              onClick={() => zoomApi.current?.zoomIn()}
              aria-label="Acercar zoom"
              disabled={!canZoomIn}
              className="map-focus rounded p-1.5 text-white/80 transition-colors hover:bg-white/10 hover:text-white disabled:cursor-not-allowed disabled:opacity-25"
            >
              <Plus className="h-3.5 w-3.5" aria-hidden />
            </button>
          </div>

          <div
            className="col-span-2 mt-1 border-t border-white/10 pt-2"
            role="group"
            aria-label="Capas visibles"
          >
            <div className="mb-1.5 flex items-center justify-between gap-2">
              <p
                className="flex items-center gap-1.5 text-[10px] tracking-[0.16em] text-white/50"
                style={{ fontFamily: "var(--font-carto)" }}
              >
                <Layers3 className="h-3 w-3" aria-hidden /> CAPAS VISIBLES
              </p>
              <button
                type="button"
                onClick={() => onLayerVisibilityChange(defaultLayers)}
                disabled={!layersCustomized}
                className="map-focus text-[10px] text-signal transition-colors hover:text-signal-hot disabled:cursor-default disabled:text-white/25"
              >
                Restaurar
              </button>
            </div>
            <div className="grid grid-cols-2 gap-1.5">
              {LAYER_CONTROLS.map(
                ({ key, label, icon: Icon, availableFrom, description }) => {
                  const available = mapSettled && step >= availableFrom;
                  const active = available && layerVisibility[key];
                  return (
                    <button
                      key={key}
                      type="button"
                      onClick={() => toggleLayer(key)}
                      disabled={!available}
                      aria-pressed={active}
                      title={description}
                      className={`map-focus flex min-w-0 items-center justify-center gap-1 rounded border px-1.5 py-2 text-[10px] transition-[background-color,border-color,color,transform] active:translate-y-px ${
                        active
                          ? "border-signal/60 bg-signal/15 text-signal-hot"
                          : "border-white/15 bg-white/[0.03] text-white/55 hover:border-white/30 hover:bg-white/[0.07] hover:text-white"
                      } disabled:cursor-not-allowed disabled:border-white/10 disabled:bg-transparent disabled:text-white/20`}
                    >
                      <Icon className="h-3 w-3 shrink-0" aria-hidden />
                      <span className="truncate">{label}</span>
                    </button>
                  );
                },
              )}
            </div>
          </div>
        </div>

        {/* paso actual */}
        <div className="mt-3 border-t border-white/10 pt-3">
          <p
            className="text-[10px] tracking-[0.2em] text-white/45"
            style={{ fontFamily: "var(--font-carto)" }}
          >
            PASO {step + 1} DE {STEP_TITLES.length}
          </p>
          <p
            className="mt-2 text-[9px] tracking-[0.18em] text-signal"
            style={{ fontFamily: "var(--font-carto)" }}
          >
            PREGUNTA
          </p>
          <p className="mt-1 text-sm font-medium text-white/90">
            {STEP_TITLES[step].title}
          </p>
          <p className="mt-1 text-xs leading-relaxed text-white/55">
            {STEP_TITLES[step].copy}
          </p>
          {step === 2 && (
            <div className="mt-3 border-l-2 border-signal/60 pl-2">
              <p className="text-[11px] leading-relaxed text-white/75">
                Radios configurados: {m.configuredRangesKm.map((radius) => `${radius} km`).join(" · ")}. La solución usa {selectedRangeLabel}.
              </p>
              <div className="mt-2 grid grid-cols-[auto_1fr] items-center gap-x-2 gap-y-1 text-[9px] text-white/45" aria-label="Comparación entre alcance nominal y cobertura efectiva">
                <span>Nominal</span>
                <span className="relative h-2 border-x border-dashed border-white/65">
                  <span className="absolute inset-x-0 top-1 border-t border-dashed border-white/65" />
                </span>
                <span>LOS real</span>
                <span className="h-2 bg-[repeating-linear-gradient(90deg,rgba(16,185,129,.85)_0_18%,transparent_18%_24%)]" />
              </div>
              <p className="mt-1 text-[9px] leading-relaxed text-white/40">
                El relieve fragmenta el alcance; por eso LOS no equivale a un círculo menor.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* ── leyenda (anclada al pie de la columna) ── */}
      <div className="thin-scroll pointer-events-auto mt-auto hidden w-full shrink-0 overflow-y-auto rounded-lg border border-white/10 bg-night-2/90 px-4 py-3 backdrop-blur-sm sm:block">
        <p
          className="mb-2 text-[10px] uppercase tracking-[0.2em] text-white/50"
          style={{ fontFamily: "var(--font-carto)" }}
        >
          Leyenda
        </p>
        <ul className="grid grid-cols-1 gap-y-1.5">
          {!showSolution && layerVisibility.population && (
            <li className="flex items-center gap-2 text-xs text-white/75">
              <span className="inline-block h-2.5 w-2.5 rounded-full bg-white/60" />
              Localidad (tamaño ∝ √población)
            </li>
          )}
          {showSolution && layerVisibility.population && (
            <>
              <li className="flex items-center gap-2 text-xs text-white/75">
                <span className="inline-block h-2.5 w-2.5 rounded-full bg-signal-hot shadow-[0_0_8px_2px_var(--signal-deep)]" />
                Población cubierta ({formatNumber(m.populationCovered)} hab)
              </li>
              <li className="flex items-center gap-2 text-xs text-white/75">
                <span className="inline-block h-2.5 w-2.5 rounded-full border-2 border-signal-deep bg-transparent" />
                Alcanzable · sin antena ({formatNumber(m.populationReachable)} hab)
              </li>
              <li className="flex items-center gap-2 text-xs text-white/75">
                <span className="inline-block h-2 w-2 rounded-full bg-white/25" />
                Sin alcance ({formatNumber(m.populationUnreachable)} hab)
              </li>
            </>
          )}
          {layerVisibility.populationDensity && (
            <li className="flex items-center gap-2 text-xs text-white/75">
              <span className="inline-block h-2.5 w-3.5 border border-amber-200/40 bg-amber-400/60" />
              Densidad GHS-POP 100 m · recorte de la ventana piloto
            </li>
          )}
          {showCandidateLegend && (
            <li className="flex items-center gap-2 text-xs text-white/75">
              <span className="inline-block h-2.5 w-3.5 [clip-path:polygon(50%_0,100%_100%,0_100%)] bg-white/50" />
              {step === 2 ? "Antena seleccionada para comparar" : "Antena candidata (criterio territorial)"}
            </li>
          )}
          {showNetworkLegend && (
            <>
              <li className="flex items-center gap-2 text-xs text-white/75">
                <span className="flex h-5 w-5 items-center justify-center border border-rose-200 bg-rose-700 text-rose-50">
                  <RadioTower className="h-3.5 w-3.5" aria-hidden />
                </span>
                Antena de la solución (k = {m.k})
              </li>
              <li className="flex items-center gap-2 text-xs text-white/75">
                <span
                  className="inline-block h-0.5 w-4"
                  style={{
                    backgroundImage:
                      "repeating-linear-gradient(90deg, currentColor 0 3px, transparent 3px 6px)",
                  }}
                />
                Enlace de la red conectada
              </li>
            </>
          )}
          {showCoverageLegend && (
            <li className="flex items-center gap-2 text-xs text-white/75">
              <span className="relative inline-block h-3 w-3">
                <span className="absolute inset-0 rounded-full border border-signal/70" />
                <span className="absolute inset-0 scale-150 rounded-full border border-signal/30" />
              </span>
              Cobertura efectiva con línea de vista
            </li>
          )}
          {layerVisibility.nominalRange && (
            <li className="flex items-center gap-2 text-xs text-white/75">
              <span className="inline-block h-3 w-3 rounded-full border border-dashed border-white/70" />
              Alcance nominal ρ(a), sin relieve
            </li>
          )}
          {!hasVisibleLegend && (
            <li className="text-xs leading-relaxed text-white/45">
              Activa una capa para volver a mostrar datos sobre el mapa.
            </li>
          )}
        </ul>
      </div>
      </div>

      {/* ── resultados del motor exacto (paso final, fuera de la columna) ── */}
      <AnimatePresence>
        {showSolution && (
          <motion.div
            key="engine-results"
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 16 }}
            transition={{ duration: 0.4, ease: "easeOut" }}
            className="thin-scroll pointer-events-auto absolute bottom-4 left-4 right-4 max-h-[25dvh] w-auto overflow-y-auto rounded-lg border border-white/10 bg-night-2/95 p-4 backdrop-blur-sm sm:bottom-auto sm:left-auto sm:right-4 sm:top-16 sm:max-h-none sm:w-[min(92vw,300px)]"
            role="status"
            aria-label="Resultados del motor exacto"
          >
            <p
              className="text-[10px] tracking-[0.2em] text-signal"
              style={{ fontFamily: "var(--font-carto)" }}
            >
              MOTOR EXACTO · EXACT_CONNECTED
            </p>
            {showBudgetCurve && curve.length > 0 && (
              <section className="mt-3 border-y border-white/10 py-3" aria-label="Cobertura según presupuesto de antenas">
                <div className="flex items-end justify-between gap-3">
                  <div>
                    <p className="text-[9px] tracking-[0.16em] text-signal">
                      RESPUESTA VISUAL
                    </p>
                    <p className="mt-1 text-xs leading-relaxed text-white/75">
                      Cobertura óptima al permitir hasta cada cantidad de antenas.
                    </p>
                  </div>
                  <p className="shrink-0 text-[10px] text-white/45">presupuesto k</p>
                </div>
                <ol className="mt-3 space-y-2">
                  {curve.map((point) => (
                    <li key={point.antennas} className="grid grid-cols-[18px_1fr_auto] items-center gap-2">
                      <span className="text-[10px] text-white/55">{point.antennas}</span>
                      <span className="relative h-2 overflow-hidden bg-white/8">
                        <span
                          className="absolute inset-y-0 left-0 bg-emerald-400/75"
                          style={{ width: `${Math.max(2, point.coveragePct)}%` }}
                        />
                      </span>
                      <span className="min-w-[88px] text-right text-[10px] text-white/75">
                        {formatNumber(point.population)}
                        <span className="ml-1 text-white/35">
                          (+{formatNumber(point.marginalPopulation)})
                        </span>
                      </span>
                    </li>
                  ))}
                </ol>
                <p className="mt-3 border-l-2 border-emerald-400/60 pl-2 text-[11px] leading-relaxed text-white/80">
                  {minimumAtFinal != null && minimumAtFinal < m.k
                    ? `Con ${minimumAtFinal} antenas ya se alcanza la misma cobertura máxima; las antenas posteriores no agregan población en este piloto.`
                    : `La quinta antena agrega ${formatNumber(finalCurvePoint?.marginalPopulation ?? 0)} habitantes. k = 5 sigue siendo el límite del escenario, no una recomendación de costo.`}
                </p>
              </section>
            )}
            {!showBudgetCurve && antennaInspection && (
              <div className="mt-3 rounded border border-rose-300/25 bg-rose-400/10 p-3">
                <p className="text-[10px] tracking-[0.15em] text-rose-200">
                  ANTENA SELECCIONADA
                </p>
                <p className="mt-1 truncate text-xs font-medium text-white">
                  {antennaInspection.id}
                </p>
                <dl className="mt-2 grid grid-cols-2 gap-2 text-[11px]">
                  <div>
                    <dt className="text-white/45">Población servida</dt>
                    <dd className="text-white/90">
                      {formatNumber(antennaInspection.population)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-white/45">Aporte único</dt>
                    <dd className="text-white/90">
                      {formatNumber(antennaInspection.uniquePopulation)}
                    </dd>
                  </div>
                  <div className="col-span-2">
                    <dt className="text-white/45">Enlaces conectados</dt>
                    <dd className="text-white/90">
                      {antennaInspection.connectedLinks}
                    </dd>
                  </div>
                </dl>
              </div>
            )}
            <dl className="mt-2 grid grid-cols-2 gap-2 text-xs">
              <div>
                <dt className="text-white/45">Población cubierta</dt>
                <dd className="mt-0.5 text-base text-signal-hot">
                  {formatNumber(m.populationCovered)}
                </dd>
              </div>
              <div>
                <dt className="text-white/45">Cobertura</dt>
                <dd className="mt-0.5 text-base text-signal-hot">
                  {m.coveragePct.toFixed(1).replace(".", ",")} %
                </dd>
              </div>
              <div>
                <dt className="text-white/45">Antenas</dt>
                <dd className="mt-0.5 text-sm text-white/85">
                  {m.k} de {m.numCandidates} candidatas
                </dd>
                <dd className="mt-0.5 text-[10px] text-white/45">
                  Radios: {selectedRangeLabel}
                </dd>
              </div>
              <div>
                <dt className="text-white/45">Red conectada</dt>
                <dd className="mt-0.5 text-sm text-white/85">Sí · un componente</dd>
              </div>
              <div className="col-span-2 border-t border-white/10 pt-2">
                <dt className="text-white/45">Dónde queda la población cubierta</dt>
                <dd className="mt-0.5 text-sm text-white/85">
                  {formatNumber(m.byStatus.covered)} de {formatNumber(m.numDemandNodes)} localidades
                  luminosas en el mapa
                </dd>
              </div>
              <div>
                <dt className="text-white/45">Alcanzable no cubierta</dt>
                <dd className="mt-0.5 text-sm text-white/70">
                  {formatNumber(m.populationReachable)} hab
                </dd>
              </div>
              <div>
                <dt className="text-white/45">Sin alcance</dt>
                <dd className="mt-0.5 text-sm text-white/70">
                  {formatNumber(m.populationUnreachable)} hab
                </dd>
              </div>
            </dl>
            {m.evaluations != null && (
              <p className="mt-2 border-t border-white/10 pt-2 text-[10px] leading-relaxed text-white/40">
                {formatNumber(m.evaluations)} evaluaciones ·{" "}
                {m.runtimeSeconds != null
                  ? `${m.runtimeSeconds.toFixed(1).replace(".", ",")} s de cómputo`
                  : "cómputo exacto"}
              </p>
            )}
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── panel de restricciones (flyout junto a la columna) ── */}
      <AnimatePresence>
        {showRestrictions && (
          <motion.div
            initial={{ opacity: 0, x: -24 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -24 }}
            transition={{ duration: 0.3, ease: "easeOut" }}
            className="thin-scroll pointer-events-auto absolute bottom-4 left-4 top-4 w-[min(92vw,340px)] overflow-y-auto rounded-lg border border-white/10 bg-night-2/95 p-4 backdrop-blur-sm lg:left-[352px]"
            role="complementary"
            aria-label="Restricciones aplicadas por el modelo"
          >
            <div className="mb-2 flex items-center justify-between">
              <p
                className="text-xs uppercase tracking-[0.18em] text-signal"
                style={{ fontFamily: "var(--font-carto)" }}
              >
                Restricciones aplicadas
              </p>
              <button
                onClick={() => setShowRestrictions(false)}
                aria-label="Cerrar restricciones"
                className="map-focus rounded p-1 text-white/60 hover:bg-white/10 hover:text-white"
              >
                <X className="h-3.5 w-3.5" aria-hidden />
              </button>
            </div>
            <ul className="space-y-3">
              {bundle.restrictions.map((r) => (
                <li key={r.title} className="border-l-2 border-signal/50 pl-3">
                  <div className="flex items-baseline justify-between gap-2">
                    <p className="text-sm font-medium text-white/90">{r.title}</p>
                    <span
                      className="shrink-0 rounded border border-signal/30 px-1.5 py-0.5 text-[10px] text-signal"
                      style={{ fontFamily: "var(--font-carto)" }}
                    >
                      {r.value}
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs leading-relaxed text-white/60">
                    {r.body}
                  </p>
                  <p
                    className="mt-1 rounded bg-white/5 px-2 py-1 text-[11px] text-white/50"
                    style={{ fontFamily: "var(--font-carto)" }}
                  >
                    {r.count}
                  </p>
                </li>
              ))}
            </ul>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── volver al atlas (superior derecho) ── */}
      <Button
        onClick={onExit}
        variant="outline"
        size="sm"
        className="map-focus pointer-events-auto absolute right-4 top-4 border-white/20 bg-night-2/90 text-white backdrop-blur-sm hover:bg-white/10 hover:text-white"
      >
        <X className="h-4 w-4" aria-hidden /> Volver al atlas
      </Button>
    </motion.div>
  );
}
