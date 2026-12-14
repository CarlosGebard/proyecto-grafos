"""Ejecutar con python -m src.pipeline --help."""

import argparse
import json
import logging
import math
import platform
import sys
import tomllib
from dataclasses import asdict, replace
from datetime import datetime, timezone
from importlib.metadata import version
from math import comb
from pathlib import Path
from time import perf_counter

import geopandas as gpd

from src.algorithms.connected import (
    greedy_conectado,
    min_antenas_para_objetivo,
    resolver,
)
from src.config import AntennaClass, PipelineConfig
from src.data.census2024 import prepare_census2024_population
from src.data.dem import copernicus_tiles, prepare_dem
from src.data.osm import OSM_ATTRIBUTION, roads_from_geopackage, roads_geojson
from src.data.population import load_population
from src.data.prepare import SUBDERE_PAGE, fingerprint, prepare_alos, prepare_population
from src.evaluation.metrics import coverage_status, metrics
from src.geo.area import project_geometry, study_area
from src.geo.candidates import generate_candidates
from src.geo.constraints import (
    apply_prc_constraints,
    apply_sensitive_constraints,
    apply_water_constraints,
    load_prc_constraints,
    load_sensitive_sites,
    load_water_constraints,
)
from src.geo.coverage import compute_connectivity, compute_coverage
from src.geo.elevation import ElevationModel
from src.graph.builder import build_graph
from src.visualization.map import export_map
from src.visualization.terrain import terrain_payload

LOG = logging.getLogger(__name__)


def asignar_radios(candidates, classes, default_radius_m: float):
    """Adjunta el radio efectivo por clase de potencia a cada candidato.

    Determinista: candidatos ordenados por id, clases en el orden declarado del
    TOML; los excedentes usan el radio por defecto (max_distance_m).
    """
    if not classes:
        return candidates, None
    resto = sorted(candidates, key=lambda candidate: candidate.id)
    radios = {}
    for clase in classes:
        if clase.count > len(resto):
            raise ValueError(
                f"Clase '{clase.name}' pide {clase.count} candidatos;"
                f" sólo quedan {len(resto)}"
            )
        for candidate in resto[: clase.count]:
            radios[candidate.id] = clase.radius_m
        resto = resto[clase.count :]
    for candidate in resto:
        radios[candidate.id] = default_radius_m
    audit = {
        "classes": {clase.name: clase.count for clase in classes},
        "default_radius_candidates": len(resto),
        "default_radius_m": default_radius_m,
    }
    return [
        replace(candidate, radius_m=radios[candidate.id]) for candidate in candidates
    ], audit


# Puntos descartados por filtros del DEM (pendiente / NoData), para la carta
# de restricciones del visor. Tope por razón: muestra determinista (paso
# constante sobre la lista ordenada por clave) si una instancia excede el
# cap; los conteos completos viven en el manifiesto (audit de candidatos).
REJECTIONS_FILENAME = "candidate_rejections.geojson"
MAX_EXPORTED_REJECTIONS = 5000


def write_candidate_rejections(path: Path, rejections: list[dict], metric_crs) -> int:
    """Exportar puntos descartados por pendiente/NoData como GeoJSON WGS84."""
    export = []
    for reason in sorted({item["reason"] for item in rejections}):
        rows = [item for item in rejections if item["reason"] == reason]
        step = max(1, math.ceil(len(rows) / MAX_EXPORTED_REJECTIONS))
        export.extend(rows[::step])
    frame = gpd.GeoDataFrame(export)
    frame.set_geometry("geometry", crs=metric_crs, inplace=True)
    frame.to_crs(4326).to_file(path, driver="GeoJSON")
    return len(export)


def write_json(path: Path, value, *, compact: bool = False) -> None:
    if compact:
        path.write_text(
            json.dumps(
                value, ensure_ascii=False, separators=(",", ":"), allow_nan=False
            )
            + "\n",
            encoding="utf-8",
        )
        return
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def run(config: PipelineConfig) -> dict:
    started = perf_counter()
    config.validate()
    area, crs = study_area(
        config.region,
        config.bbox,
        config.polygon,
        config.center,
        config.study_size_m,
    )
    output = Path(config.output)
    # No mezclar resultados de parámetros diferentes ni sobrescribir entradas.
    if output.exists() and any(output.iterdir()):
        raise ValueError(
            f"El directorio de salida no está vacío: {output}. Elegir otro --output"
        )
    output.mkdir(parents=True, exist_ok=True)
    data_dir = Path(config.data_dir)
    timings = {}
    step = perf_counter()
    census_audit = None
    if config.population:
        population_path = Path(config.population)
        population_field = config.population_field
        id_field = config.id_field
        layer = config.layer
        longitude_field = None
        latitude_field = None
    elif config.population_source == "ine_censo_2024":
        population_path, census_audit = prepare_census2024_population(data_dir, area)
        population_field = "n_per"
        id_field = "GEOM_ID"
        layer = "localidades"
        longitude_field = "label_longitude"
        latitude_field = "label_latitude"
    else:
        population_path = prepare_population(data_dir, config.download_population)
        population_field = config.population_field
        id_field = config.id_field
        layer = config.layer
        longitude_field = None
        latitude_field = None
    demands, population_audit = load_population(
        population_path,
        area,
        crs,
        population_field,
        id_field,
        layer,
        longitude_field,
        latitude_field,
    )
    timings["population"] = perf_counter() - step
    LOG.info(
        "1. %s localidades cargadas; %s excluidas por población desconocida",
        len(demands),
        population_audit["excluded_unknown_population"],
    )

    step = perf_counter()
    if config.dem:
        sources = [Path(config.dem)]
        dem_label = config.dem_label or "user_provided"
    elif config.dem_source == "copernicus":
        sources = copernicus_tiles(area.bounds, data_dir / "downloads/copernicus")
        dem_label = "Copernicus GLO-30 public 2021"
    else:
        if config.region != "biobio" and config.bbox is None and config.polygon is None:
            raise ValueError(
                "Sólo hay ALOS local de Biobío. Usar --dem para ALOS de otra región o --dem-source copernicus"
            )
        sources = [prepare_alos(data_dir)]
        dem_label = "ALOS PALSAR Biobío / CIREN-IDE Chile (archivo local)"
    dem_path = output / "dem.tif"
    dem_audit = prepare_dem(
        sources, area, crs, dem_path, config.dem_resolution_m, config.max_dem_pixels
    )
    dem = ElevationModel(dem_path)
    if config.sample_step_m is not None and config.sample_step_m > dem.resolution_m / 2:
        raise ValueError("sample_step_m no puede superar medio píxel del DEM")
    timings["dem"] = perf_counter() - step
    LOG.info(
        "2. DEM preparado en %s, resolución %.2f m", crs.to_string(), dem.resolution_m
    )

    step = perf_counter()
    metric_area = project_geometry(area, 4326, crs)
    generation_radii = sorted(
        {clase.radius_m for clase in config.antenna_classes} | {config.max_distance_m}
    )
    all_candidates, candidate_audit = generate_candidates(
        metric_area,
        dem,
        demands,
        generation_radii,
        max_candidates=config.max_candidates,
        highsite_window_m=config.highsite_window_m,
        max_slope_deg=config.max_slope_deg,
        separation_m=config.candidate_separation_m,
        collect_rejections=True,
    )
    rejected_points = candidate_audit.pop("_rejections", [])
    constraints = None
    prc_audit = None
    sensitive_audit = None
    water_audit = None
    candidates = all_candidates
    excluded_candidates = []
    if config.exclude_water:
        step = perf_counter()
        water_geometry, water_collection = load_water_constraints(
            config.water_file, area, crs
        )
        candidates, water_excluded, water_audit = apply_water_constraints(
            candidates, water_geometry
        )
        excluded_candidates.extend(water_excluded)
        write_json(output / "water.geojson", water_collection)
        water_audit["source"] = (
            f"instantánea {config.water_file}"
            if config.water_file
            else "OpenStreetMap via Overpass API"
        )
        water_audit["attribution"] = OSM_ATTRIBUTION
        water_audit["num_features"] = len(water_collection["features"])
        timings["water_constraints"] = perf_counter() - step
        for item in water_excluded:
            rejected_points.append(
                {
                    "reason": "agua",
                    "elevation_m": None,
                    "slope_deg": None,
                    "geometry": item.point,
                }
            )
        LOG.info(
            "3a. Agua (OSM natural=water): %s candidatos excluidos (%s polígonos)",
            len(water_excluded),
            water_audit["num_features"],
        )
    if rejected_points:
        exported = write_candidate_rejections(
            output / REJECTIONS_FILENAME, rejected_points, crs
        )
        candidate_audit["rejections_file"] = REJECTIONS_FILENAME
        candidate_audit["rejections_exported"] = exported
        LOG.info(
            "3. Puntos descartados por filtros del criterio: %s (%s exportados)",
            len(rejected_points),
            exported,
        )
    if config.prc_directory:
        constraints, excluded_geometry = load_prc_constraints(
            config.prc_directory, area, crs
        )
        # Encadenar los filtros sobre los candidatos que siguen vigentes. Usar
        # ``all_candidates`` aquí reintroducía puntos ya excluidos por agua y
        # podía exportar un mismo ID simultáneamente como válido y excluido.
        candidates, prc_excluded, prc_audit = apply_prc_constraints(
            candidates, constraints, excluded_geometry, config.prc_mode
        )
        excluded_candidates.extend(prc_excluded)
        constraints.to_crs(4326).to_file(
            output / "constraints.geojson", driver="GeoJSON"
        )
        LOG.info(
            "3. PRC: %s candidatos válidos; %s excluidos",
            len(candidates),
            len(prc_excluded),
        )
    if config.sensitive_directory:
        sensitive_geometry = load_sensitive_sites(config.sensitive_directory, area, crs)
        candidates, sensitive_excluded, sensitive_audit = apply_sensitive_constraints(
            candidates,
            sensitive_geometry,
            max(4 * config.antenna_height_m, 50.0),
        )
        excluded_candidates.extend(sensitive_excluded)
        LOG.info(
            "3b. Establecimientos sensibles: %s excluidos (buffer %.0f m)",
            len(sensitive_excluded),
            max(4 * config.antenna_height_m, 50.0),
        )
    all_candidates = [*candidates, *excluded_candidates]
    if not candidates:
        raise ValueError(
            "No hay candidatos válidos tras restricciones territoriales"
            " (PRC / establecimientos sensibles); revisar capas o modos"
        )
    timings["candidates"] = perf_counter() - step
    LOG.info("3. %s candidatos generados", len(candidates))
    candidates, radii_audit = asignar_radios(
        candidates, config.antenna_classes, config.max_distance_m
    )
    # El mapa exporta radius_m: debe ver los radios por clase, no los previos.
    all_candidates = [*candidates, *excluded_candidates]
    if radii_audit:
        LOG.info(
            "3b. Clases de potencia: %s; %s candidatos con radio por defecto",
            radii_audit["classes"],
            radii_audit["default_radius_candidates"],
        )
    step = perf_counter()
    coverage, coverage_audit = compute_coverage(
        candidates,
        demands,
        dem,
        config.max_distance_m,
        config.antenna_height_m,
        config.receiver_height_m,
        config.sample_step_m,
        config.max_pairs,
    )
    graph = build_graph(candidates, demands, coverage)
    timings["coverage_graph"] = perf_counter() - step
    LOG.info("4. Grafo calculado: %s aristas", coverage_audit["num_edges"])
    step = perf_counter()
    connectivity, connectivity_audit = compute_connectivity(
        candidates,
        dem,
        config.max_distance_m,
        config.antenna_height_m,
        config.sample_step_m,
        config.max_pairs,
    )
    timings["connectivity_graph"] = perf_counter() - step
    LOG.info("5. Enlaces entre antenas: %s", connectivity_audit["num_edges"])
    gateways = set(config.gateways) if config.gateways else None
    connected_solution = resolver(
        graph, connectivity, config.k, gateways=gateways, budget=config.max_evaluations
    )
    greedy_solution = greedy_conectado(graph, connectivity, config.k, gateways=gateways)
    n = len(graph.coverage)
    combinations_free = sum(comb(n, r) for r in range(1, min(config.k, n) + 1))
    results = []
    if config.free_variant:
        # Fuerza bruta: enumera las combinations_free combinaciones y domina
        # max_evaluations; por eso es opcional.
        exact_solution = resolver(graph, None, config.k, budget=config.max_evaluations)
        results.append(metrics(graph, exact_solution, config.k))
        LOG.info(
            "6. Exacto libre: %.0f habitantes cubiertos",
            exact_solution.population_covered,
        )
    else:
        LOG.info(
            "6. Variante libre omitida (Σ C(n,r≤k) = %s); --free-variant para correrla",
            combinations_free,
        )
    LOG.info(
        "7. Exacto conectado: %.0f habitantes cubiertos",
        connected_solution.population_covered,
    )
    LOG.info(
        "7b. Goloso conectado: %.0f habitantes (razón %.3f vs exacto)",
        greedy_solution.population_covered,
        greedy_solution.population_covered / connected_solution.population_covered
        if connected_solution.population_covered
        else 0.0,
    )
    report = {
        "results": [
            *results,
            metrics(graph, connected_solution, config.k),
            metrics(graph, greedy_solution, config.k),
        ],
        "exact": {
            "status": "completed" if config.free_variant else "skipped",
            "combinations_le_k": combinations_free,
        },
        "exact_connected": {"status": "completed"},
        "greedy_connected": {"status": "completed"},
    }
    if config.min_population is not None:
        decision = min_antenas_para_objetivo(
            graph,
            connectivity,
            config.k,
            config.min_population,
            gateways=gateways,
            budget=config.max_evaluations,
        )
        report["threshold"] = {
            "min_population": config.min_population,
            "min_antennas": decision[0] if decision else None,
            "solution": metrics(graph, decision[1], decision[0]) if decision else None,
        }
        LOG.info(
            "7c. Umbral %.0f habitantes: %s",
            config.min_population,
            f"{decision[0]} antenas" if decision else "inalcanzable con k antenas",
        )
    write_json(
        output / "graph.json",
        {
            "coverage": {a: sorted(d) for a, d in graph.coverage.items()},
            "population": graph.population,
        },
    )
    write_json(output / "metrics.json", report)
    write_json(
        output / "connectivity.json",
        {candidate: sorted(neighbors) for candidate, neighbors in connectivity.items()},
    )
    LOG.info("8. Métricas y conectividad exportadas")
    osm_audit = None
    if config.osm_roads or config.download_osm_roads:
        step = perf_counter()
        roads = (
            roads_from_geopackage(config.osm_roads, area.bounds)
            if config.osm_roads
            else roads_geojson(area.bounds)
        )
        write_json(output / "roads.geojson", roads)
        timings["osm_roads"] = perf_counter() - step
        osm_audit = {
            "source": (
                "OpenStreetMap Geofabrik GeoPackage"
                if config.osm_roads
                else "OpenStreetMap via Overpass API"
            ),
            "attribution": OSM_ATTRIBUTION,
            "num_features": len(roads["features"]),
        }
        LOG.info("9. Caminos OSM exportados: %s", osm_audit["num_features"])
    step = perf_counter()
    # El mapa muestra la solución conectada, la misma del visor (ADR 0014).
    export_map(
        demands,
        all_candidates,
        connected_solution,
        crs,
        metric_area,
        output,
        dem_path,
        config.hypsometric_palette,
        excluded_candidates,
        default_radius_m=config.max_distance_m,
        status=coverage_status(graph, connected_solution),
    )
    timings["visualization"] = perf_counter() - step
    step = perf_counter()
    write_json(
        output / "terrain.json",
        terrain_payload(dem_path, config.hypsometric_palette),
        compact=True,
    )
    timings["terrain_export"] = perf_counter() - step
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "config": asdict(config),
        "study_bounds_wgs84": list(area.bounds),
        "metric_crs": crs.to_string(),
        "timings_seconds": timings,
        "population": {
            "source": (
                census_audit["results_page"]
                if census_audit is not None
                else SUBDERE_PAGE
                if config.population is None
                else "user_provided"
            ),
            "census": census_audit,
            **population_audit,
            **fingerprint(population_path),
        },
        "dem": {
            "dataset": dem_label,
            **dem_audit,
            "inputs": [fingerprint(path) for path in sources],
        },
        "candidates": candidate_audit,
        "antenna_classes": radii_audit,
        "prc_constraints": prc_audit,
        "sensitive_sites": sensitive_audit,
        "water_constraints": water_audit,
        "coverage": coverage_audit,
        "connectivity": connectivity_audit,
        "osm_roads": osm_audit,
        "model": {
            "name": "distance_and_sampled_los",
            "sample_step_m": config.sample_step_m or dem.resolution_m / 2,
            "nodata_policy": "no_coverage",
            "map_algorithm": "exact",
            "limitations": [
                "One interior point represents each full locality",
                "No curvature, Fresnel, diffraction or radio link budget",
                "Connected antennas do not imply Internet access or network capacity",
                "Unknown population excluded, not estimated",
            ],
        },
        "versions": {
            name: version(name)
            for name in [
                "numpy",
                "geopandas",
                "rasterio",
                "shapely",
                "pyproj",
                "matplotlib",
            ]
        },
        "python": platform.python_version(),
    }
    manifest["pipeline_runtime_seconds"] = perf_counter() - started
    write_json(output / "manifest.json", manifest)
    LOG.info("10. Mapa y resultados: %s", output)
    return report


def parse_config(argv=None) -> PipelineConfig:
    parser = argparse.ArgumentParser(
        description="Pipeline de la propuesta: DEM + población → grafo → maximum coverage"
    )
    parser.add_argument(
        "--config", type=Path, help="Archivo TOML; los argumentos CLI tienen prioridad"
    )
    parser.add_argument(
        "--region",
        choices=["biobio", "metropolitana"],
        help="Ventana piloto pequeña, no región administrativa completa",
    )
    area = parser.add_mutually_exclusive_group()
    area.add_argument(
        "--bbox", type=float, nargs=4, metavar=("WEST", "SOUTH", "EAST", "NORTH")
    )
    area.add_argument(
        "--polygon", help="Archivo vectorial con CRS y polígono de estudio"
    )
    parser.add_argument("--k", type=int)
    parser.add_argument("--min-population", type=float, help="Umbral t de población")
    parser.add_argument(
        "--gateways", nargs="+", help="Ids de candidatos con salida a Internet"
    )
    for flag, dest in [
        ("max-distance", "max_distance_m"),
        ("antenna-height", "antenna_height_m"),
        ("receiver-height", "receiver_height_m"),
        ("sample-step", "sample_step_m"),
        ("dem-resolution", "dem_resolution_m"),
        ("max-slope-deg", "max_slope_deg"),
        ("highsite-window", "highsite_window_m"),
        ("candidate-separation", "candidate_separation_m"),
    ]:
        parser.add_argument(f"--{flag}", dest=dest, type=float)
    parser.add_argument("--dem-source", choices=["alos", "copernicus"])
    parser.add_argument(
        "--population-source", choices=["subdere_2017", "ine_censo_2024"]
    )
    for flag in [
        "dem",
        "dem-label",
        "population",
        "osm-roads",
        "prc-directory",
        "sensitive-directory",
        "water-file",
        "population-field",
        "id-field",
        "layer",
        "data-dir",
        "output",
    ]:
        parser.add_argument(f"--{flag}")
    parser.add_argument("--center", nargs=2, type=float, metavar=("LON", "LAT"))
    parser.add_argument("--study-size-m", type=float)
    parser.add_argument("--prc-mode", choices=["screening", "strict"])
    parser.add_argument(
        "--no-exclude-water",
        dest="exclude_water",
        action="store_false",
        default=None,
        help="Desactivar la restricción de antenas sobre agua (OSM natural=water)",
    )
    parser.add_argument(
        "--free-variant",
        dest="free_variant",
        action="store_true",
        default=None,
        help="Correr también la cobertura libre (fuerza bruta)",
    )
    parser.add_argument("--download-population", action="store_true", default=None)
    parser.add_argument("--download-osm-roads", action="store_true", default=None)
    for flag in ["max-evaluations", "max-candidates", "max-pairs", "max-dem-pixels"]:
        parser.add_argument(f"--{flag}", type=int)
    args = vars(parser.parse_args(argv))
    config_path = args.pop("config")
    values = {}
    if config_path:
        with config_path.open("rb") as stream:
            values = tomllib.load(stream)
        if "antenna_class" in values:
            values["antenna_classes"] = tuple(
                AntennaClass(**tabla) for tabla in values.pop("antenna_class")
            )
    if args.get("polygon") is not None:
        values.pop("bbox", None)
    if args.get("bbox") is not None:
        values.pop("polygon", None)
    values.update({key: value for key, value in args.items() if value is not None})
    if "bbox" in values:
        values["bbox"] = tuple(values["bbox"])
    if "center" in values:
        values["center"] = tuple(values["center"])
    return PipelineConfig(**values)


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        run(parse_config(argv))
    except (ValueError, TypeError, OSError, RuntimeError) as error:
        LOG.error("Error: %s", error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
