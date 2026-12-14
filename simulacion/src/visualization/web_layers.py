"""Artefactos geoespaciales derivados para el atlas web.

Este módulo sólo lee salidas terminadas del solver. Ninguna función vuelve a
resolver cobertura ni modifica ``graph.json``, ``connectivity.json`` o
``metrics.json``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
import urllib.request
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import rasterio
from pyproj import Geod, Transformer
from rasterio.features import shapes
from rasterio.windows import from_bounds
from shapely import from_wkt, make_valid, union_all
from shapely.geometry import LineString, MultiPolygon, Polygon, box, shape
from shapely.ops import transform

PILOTS = {
    "biobio": "biobio",
    "metropolitana": "metropolitana",
    "yumbel": "yumbel-criterio",
}
OPEN_BUILDINGS_INDEX_URL = (
    "https://openbuildings-public-dot-gweb-research.uw.r.appspot.com/"
    "public/tiles.geojson"
)
OPEN_BUILDINGS_TILE_URL = (
    "https://storage.googleapis.com/open-buildings-data/v3/"
    "polygons_s2_level_4_gzip/{tile_id}_buildings.csv.gz"
)
STATUS_MAP = {
    "covered": "covered",
    "reachable": "reachable_uncovered",
    "unreachable": "out_of_reach",
}
GEOD = Geod(ellps="WGS84")


def _read_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_geojson(frame: gpd.GeoDataFrame, path: Path) -> None:
    frame.to_file(
        path,
        driver="GeoJSON",
        layer_options={"COORDINATE_PRECISION": "6", "RFC7946": "YES"},
    )


def _solution(output: Path) -> dict:
    metrics = _read_json(output / "metrics.json")
    return next(
        result
        for result in metrics["results"]
        if result["algorithm"] == "exact_connected"
    )


def export_localities(output: Path, destination: Path) -> gpd.GeoDataFrame:
    """Normaliza los polígonos SUBDERE ya recortados por la corrida."""
    frame = gpd.read_file(output / "demand.geojson").to_crs(4326)
    selected = set(map(str, _solution(output)["selected"]))
    coverage = _read_json(output / "graph.json")["coverage"]
    serving: dict[str, list[str]] = {}
    for antenna_id in sorted(selected):
        for locality_id in coverage.get(antenna_id, []):
            serving.setdefault(str(locality_id), []).append(antenna_id)
    props = frame.rename(columns={"id": "locality_id", "population": "pop_count"})[
        ["locality_id", "pop_count", "status", "geometry"]
    ].copy()
    props["locality_id"] = props["locality_id"].astype(str)
    props["pop_count"] = props["pop_count"].fillna(0).round().astype(int)
    props["coverage_status"] = props["status"].map(STATUS_MAP).fillna("unknown")
    props["serving_antennas"] = props["locality_id"].map(
        lambda value: ",".join(serving.get(value, []))
    )
    props["serving_count"] = props["locality_id"].map(
        lambda value: len(serving.get(value, []))
    )
    props = props.drop(columns="status")
    _write_geojson(props, destination)
    return props


def _geodesic_circle(lon: float, lat: float, radius_m: float) -> Polygon:
    azimuths = np.linspace(0, 360, 145)
    lons, lats, _ = GEOD.fwd(
        np.full_like(azimuths, lon),
        np.full_like(azimuths, lat),
        azimuths,
        np.full_like(azimuths, radius_m),
    )
    return Polygon(zip(lons, lats, strict=True))


def valid_candidates(output: Path) -> gpd.GeoDataFrame:
    frame = gpd.read_file(output / "candidates.geojson").to_crs(4326)
    if "constraint_status" in frame:
        frame = frame[frame["constraint_status"] != "excluded"].copy()
    frame["id"] = frame["id"].astype(str)
    return frame


def export_nominal_radii(output: Path, destination: Path) -> gpd.GeoDataFrame:
    candidates = valid_candidates(output)
    selected = set(map(str, _solution(output)["selected"]))
    records = []
    for row in candidates.itertuples():
        records.append(
            {
                "antenna_id": row.id,
                "radius_m": float(row.radius_m),
                "selected": row.id in selected,
                "geometry": _geodesic_circle(
                    row.geometry.x, row.geometry.y, float(row.radius_m)
                ),
            }
        )
    frame = gpd.GeoDataFrame(records, crs=4326)
    _write_geojson(frame, destination)
    return frame


class _DisjointSet:
    def __init__(self, values: Iterable[str]) -> None:
        self.parent = {value: value for value in values}

    def find(self, value: str) -> str:
        while self.parent[value] != value:
            self.parent[value] = self.parent[self.parent[value]]
            value = self.parent[value]
        return value

    def union(self, left: str, right: str) -> bool:
        a, b = self.find(left), self.find(right)
        if a == b:
            return False
        self.parent[max(a, b)] = min(a, b)
        return True


def export_solution_network(output: Path, destination: Path) -> gpd.GeoDataFrame:
    """Exporta nodos, MST determinista y enlaces redundantes de la solución."""
    solution = _solution(output)
    selected = set(map(str, solution["selected"]))
    candidates = valid_candidates(output)
    candidates = candidates[candidates["id"].isin(selected)].copy()
    candidates_metric = candidates.to_crs(
        _read_json(output / "manifest.json")["metric_crs"]
    )
    points = dict(zip(candidates_metric["id"], candidates_metric.geometry, strict=True))
    lonlat = dict(zip(candidates["id"], candidates.geometry, strict=True))
    connectivity = _read_json(output / "connectivity.json")
    graph = _read_json(output / "graph.json")

    edges: list[tuple[float, str, str]] = []
    for left in sorted(selected):
        for right in connectivity.get(left, []):
            right = str(right)
            if right in selected and left < right:
                edges.append((points[left].distance(points[right]), left, right))
    edges.sort(key=lambda item: (item[0], item[1], item[2]))
    sets = _DisjointSet(selected)
    mst: set[tuple[str, str]] = set()
    for _, left, right in edges:
        if sets.union(left, right):
            mst.add((left, right))

    coverage = {key: set(map(str, value)) for key, value in graph["coverage"].items()}
    populations = {str(key): float(value) for key, value in graph["population"].items()}
    selected_coverage = {key: coverage.get(key, set()) for key in selected}
    cover_count: dict[str, int] = {}
    for demands in selected_coverage.values():
        for demand in demands:
            cover_count[demand] = cover_count.get(demand, 0) + 1

    records = []
    for antenna_id in sorted(selected):
        demands = selected_coverage[antenna_id]
        records.append(
            {
                "feature_type": "antenna",
                "antenna_id": antenna_id,
                "is_mst": -1,
                "distance_m": None,
                "population": round(sum(populations.get(d, 0) for d in demands)),
                "unique_population": round(
                    sum(
                        populations.get(d, 0)
                        for d in demands
                        if cover_count.get(d) == 1
                    )
                ),
                "connected_links": sum(
                    antenna_id in (left, right) for _, left, right in edges
                ),
                "geometry": lonlat[antenna_id],
            }
        )
    for distance, left, right in edges:
        records.append(
            {
                "feature_type": "link",
                "antenna_id": f"{left}|{right}",
                "is_mst": int((left, right) in mst),
                "distance_m": round(distance, 2),
                "population": None,
                "unique_population": None,
                "connected_links": None,
                "geometry": LineString([lonlat[left], lonlat[right]]),
            }
        )
    frame = gpd.GeoDataFrame(records, crs=4326)
    _write_geojson(frame, destination)
    return frame


def _run_viewshed(
    dem: Path,
    candidate: pd.Series,
    target: Path,
    observer_height: float,
    receiver_height: float,
) -> None:
    with rasterio.open(dem) as dataset:
        transformer = Transformer.from_crs(4326, dataset.crs, always_xy=True)
        x, y = transformer.transform(candidate.geometry.x, candidate.geometry.y)
    command = [
        "gdal_viewshed",
        "-q",
        "-ox",
        str(x),
        "-oy",
        str(y),
        "-oz",
        str(observer_height),
        "-tz",
        str(receiver_height),
        "-md",
        str(float(candidate.radius_m)),
        "-cc",
        "0",
        "-vv",
        "255",
        "-iv",
        "0",
        "-ov",
        "0",
        str(dem),
        str(target),
    ]
    subprocess.run(command, check=True, capture_output=True, text=True)


def _remove_subpixel_fragments(geometry, minimum_area_m2: float):
    parts = list(geometry.geoms) if isinstance(geometry, MultiPolygon) else [geometry]
    kept = []
    for polygon in parts:
        if not isinstance(polygon, Polygon) or polygon.area < minimum_area_m2:
            continue
        holes = [
            ring.coords
            for ring in polygon.interiors
            if Polygon(ring).area >= minimum_area_m2
        ]
        kept.append(Polygon(polygon.exterior.coords, holes))
    if not kept:
        return Polygon()
    return kept[0] if len(kept) == 1 else MultiPolygon(kept)


def _vectorize_viewshed(path: Path, simplify_m: float):
    with rasterio.open(path) as dataset:
        raster = dataset.read(1)
        mask = raster == 255
        polygons = [
            shape(geometry)
            for geometry, value in shapes(
                raster, mask=mask, transform=dataset.transform
            )
            if value == 255
        ]
        source_crs = dataset.crs
        minimum_area_m2 = abs(dataset.transform.a * dataset.transform.e) * 4
    if not polygons:
        return None
    geometry = _remove_subpixel_fragments(
        make_valid(union_all(polygons)), minimum_area_m2
    ).simplify(simplify_m, preserve_topology=True)
    transformer = Transformer.from_crs(source_crs, 4326, always_xy=True)
    return transform(transformer.transform, geometry)


def export_viewsheds(
    output: Path,
    destination: Path,
    *,
    selected_only: bool = False,
    simplify_m: float = 60,
) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    if shutil.which("gdal_viewshed") is None:
        raise RuntimeError("gdal_viewshed no está disponible en PATH")
    manifest = _read_json(output / "manifest.json")
    config = manifest["config"]
    selected = set(map(str, _solution(output)["selected"]))
    candidates = valid_candidates(output)
    if selected_only:
        candidates = candidates[candidates["id"].isin(selected)]
    records = []
    with tempfile.TemporaryDirectory(prefix="grafos-viewshed-") as directory:
        temporary = Path(directory)
        for _, candidate in candidates.sort_values("id").iterrows():
            raster = temporary / f"{candidate['id']}.tif"
            _run_viewshed(
                output / "dem.tif",
                candidate,
                raster,
                float(config.get("antenna_height_m", 30)),
                float(config.get("receiver_height_m", 1.5)),
            )
            geometry = _vectorize_viewshed(raster, simplify_m)
            if geometry is not None and not geometry.is_empty:
                records.append(
                    {
                        "antenna_id": candidate["id"],
                        "radius_m": float(candidate["radius_m"]),
                        "selected": candidate["id"] in selected,
                        "geometry": geometry,
                    }
                )
    frame = gpd.GeoDataFrame(records, crs=4326)
    _write_geojson(frame, destination / "viewsheds_individual.geojson")
    chosen = frame[frame["selected"]]
    _write_geojson(chosen, destination / "viewsheds_solution_individual.geojson")
    union = gpd.GeoDataFrame(
        [
            {
                "selected_count": len(chosen),
                "geometry": make_valid(union_all(chosen.geometry)),
            }
        ],
        crs=4326,
    )
    _write_geojson(union, destination / "viewshed_solution_union.geojson")
    return frame, union


def export_ghs_population(
    output: Path, source: Path, destination: Path
) -> gpd.GeoDataFrame:
    """Vectoriza celdas GHS-POP no nulas recortadas a la ventana del piloto."""
    localities = gpd.read_file(destination / "localities.geojson").to_crs(4326)
    bounds = _read_json(output / "manifest.json")["study_bounds_wgs84"]
    with rasterio.open(source) as dataset:
        to_source = Transformer.from_crs(4326, dataset.crs, always_xy=True)
        west, south = to_source.transform(bounds[0], bounds[1])
        east, north = to_source.transform(bounds[2], bounds[3])
        window = (
            from_bounds(
                min(west, east),
                min(south, north),
                max(west, east),
                max(south, north),
                dataset.transform,
            )
            .round_offsets()
            .round_lengths()
        )
        values = dataset.read(1, window=window, masked=True)
        affine = dataset.window_transform(window)
        mask = (~values.mask) & (values.filled(0) > 0)
        records = [
            {"pop_count": float(value), "geometry": shape(geometry)}
            for geometry, value in shapes(
                values.filled(0).astype("float32"), mask=mask, transform=affine
            )
            if value > 0
        ]
        frame = gpd.GeoDataFrame(records, crs=dataset.crs).to_crs(4326)
    metric_crs = _read_json(output / "manifest.json")["metric_crs"]
    centroids = frame.copy()
    centroids.geometry = frame.to_crs(metric_crs).centroid.to_crs(4326)
    joined = gpd.sjoin(
        centroids,
        localities[["locality_id", "coverage_status", "geometry"]],
        how="left",
        predicate="within",
    )
    joined = joined[~joined.index.duplicated(keep="first")].reindex(frame.index)
    frame["locality_id"] = joined["locality_id"].values
    frame["coverage_status"] = joined["coverage_status"].fillna("unknown").values
    _write_geojson(frame, destination / "ghs_pop.geojson")
    return frame


def _download(url: str, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        return destination
    partial = destination.with_suffix(destination.suffix + ".part")
    with urllib.request.urlopen(url) as response, partial.open("wb") as stream:
        shutil.copyfileobj(response, stream)
    partial.replace(destination)
    return destination


def open_building_tiles(cache: Path, bounds: list[float]) -> list[str]:
    index = _download(OPEN_BUILDINGS_INDEX_URL, cache / "tiles.geojson")
    tiles = gpd.read_file(index).to_crs(4326)
    matches = tiles[tiles.intersects(box(*bounds))]
    field = next(name for name in ("tile_id", "tileid", "id") if name in matches)
    return sorted(matches[field].astype(str).tolist())


def export_open_buildings(
    output: Path,
    cache: Path,
    destination: Path,
    confidence: float = 0.70,
) -> int:
    """Extrae huellas por bloques, las enriquece y escribe PMTiles."""
    bounds = _read_json(output / "manifest.json")["study_bounds_wgs84"]
    clip = box(*bounds)
    chunks = []
    for tile_id in open_building_tiles(cache, bounds):
        archive = _download(
            OPEN_BUILDINGS_TILE_URL.format(tile_id=tile_id),
            cache / f"{tile_id}_buildings.csv.gz",
        )
        for chunk in pd.read_csv(archive, compression="gzip", chunksize=100_000):
            chunk = chunk[
                (chunk["confidence"] >= confidence)
                & chunk["longitude"].between(bounds[0], bounds[2])
                & chunk["latitude"].between(bounds[1], bounds[3])
            ].copy()
            if not chunk.empty:
                chunk["geometry"] = from_wkt(
                    chunk["geometry"].to_numpy(), on_invalid="ignore"
                )
                chunks.append(chunk)
    if not chunks:
        raise RuntimeError("Open Buildings no produjo huellas dentro de la ventana")
    buildings = gpd.GeoDataFrame(pd.concat(chunks, ignore_index=True), crs=4326)
    buildings.geometry = buildings.geometry.intersection(clip)
    buildings = buildings[~buildings.geometry.is_empty].reset_index(drop=True)

    localities = gpd.read_file(destination / "localities.geojson").to_crs(4326)
    metric_crs = _read_json(output / "manifest.json")["metric_crs"]
    centroids = buildings.copy()
    centroids.geometry = buildings.to_crs(metric_crs).centroid.to_crs(4326)
    joined = gpd.sjoin(
        centroids,
        localities[["locality_id", "coverage_status", "geometry"]],
        how="left",
        predicate="within",
    )
    joined = joined[~joined.index.duplicated(keep="first")].reindex(buildings.index)
    buildings["coverage_status"] = joined["coverage_status"].fillna("unknown").values
    buildings["locality_id"] = joined["locality_id"].values

    selected_viewsheds = destination / "viewsheds_solution_individual.geojson"
    viewsheds = gpd.read_file(
        selected_viewsheds
        if selected_viewsheds.exists()
        else destination / "viewsheds_individual.geojson"
    )
    viewsheds = viewsheds[viewsheds["selected"]].copy()
    serving: list[list[str]] = [[] for _ in range(len(buildings))]
    spatial = gpd.sjoin(
        centroids[["geometry"]],
        viewsheds[["antenna_id", "geometry"]],
        how="inner",
        predicate="within",
    )
    for index, group in spatial.groupby(level=0):
        serving[index] = sorted(set(group["antenna_id"].astype(str)))
    buildings["has_los"] = [bool(value) for value in serving]
    buildings["serving_antennas"] = [",".join(value) for value in serving]
    buildings["serving_count"] = [len(value) for value in serving]
    buildings = buildings[
        [
            "confidence",
            "area_in_meters",
            "coverage_status",
            "has_los",
            "serving_antennas",
            "serving_count",
            "geometry",
        ]
    ]
    target = destination / "buildings.pmtiles"
    pyogrio.write_dataframe(
        buildings,
        target,
        driver="PMTiles",
        layer="buildings",
        layer_options={"MINZOOM": "12", "MAXZOOM": "16"},
    )
    return len(buildings)


def _artifact_manifest(destination: Path, metadata: dict) -> dict:
    artifacts = {}
    for path in sorted(destination.iterdir()):
        if path.is_file() and path.name != "viz-manifest.json":
            artifacts[path.name] = {
                "bytes": path.stat().st_size,
                "sha256": _sha256(path),
            }
    return {
        "schema_version": 1,
        "created_utc": datetime.now(UTC).isoformat(),
        "derivation": "visualization_only",
        "parameters": metadata,
        "artifacts": artifacts,
    }


def build_pilot(
    output: Path,
    *,
    include_viewsheds: bool,
    selected_only: bool,
    ghs: Path | None,
    buildings: bool,
    cache: Path,
) -> dict:
    destination = output / "viz"
    destination.mkdir(parents=True, exist_ok=True)
    previous_path = destination / "viz-manifest.json"
    previous_parameters = (
        _read_json(previous_path).get("parameters", {})
        if previous_path.exists()
        else {}
    )
    export_localities(output, destination / "localities.geojson")
    export_nominal_radii(output, destination / "nominal_radii.geojson")
    export_solution_network(output, destination / "solution_network.geojson")
    if include_viewsheds:
        export_viewsheds(output, destination, selected_only=selected_only)
    if ghs:
        export_ghs_population(output, ghs, destination)
    building_count = None
    if buildings:
        if not (destination / "viewsheds_individual.geojson").exists():
            raise RuntimeError("Open Buildings requiere generar viewsheds primero")
        building_count = export_open_buildings(output, cache, destination)
    cached_building_tiles = [
        {
            "tile_id": path.name.removesuffix("_buildings.csv.gz"),
            "bytes": path.stat().st_size,
            "sha256": _sha256(path),
        }
        for path in sorted(cache.glob("*_buildings.csv.gz"))
    ]
    metadata = {
        "observer_height_m": 30,
        "receiver_height_m": 1.5,
        "viewshed_curvature_coefficient": 0,
        "viewshed_simplify_m": 60,
        "viewshed_minimum_fragment_pixels": 4,
        "viewsheds_selected_only": (
            selected_only
            if include_viewsheds
            else previous_parameters.get("viewsheds_selected_only")
        ),
        "open_buildings_confidence_min": 0.70,
        "open_buildings_count": (
            building_count
            if buildings
            else previous_parameters.get("open_buildings_count")
        ),
        "open_buildings_source": OPEN_BUILDINGS_TILE_URL.format(tile_id="{tile_id}"),
        "open_buildings_license": "CC-BY-4.0",
        "open_buildings_tiles": (
            cached_building_tiles
            if cached_building_tiles
            else previous_parameters.get("open_buildings_tiles", [])
        ),
        "ghs_source": (str(ghs) if ghs else previous_parameters.get("ghs_source")),
        "ghs_sha256": (_sha256(ghs) if ghs else previous_parameters.get("ghs_sha256")),
    }
    manifest = _artifact_manifest(destination, metadata)
    _write_json(destination / "viz-manifest.json", manifest)
    run_manifest = _read_json(output / "manifest.json")
    run_manifest["visualization"] = {
        "manifest": "viz/viz-manifest.json",
        "schema_version": 1,
        "derivation": "visualization_only",
    }
    _write_json(output / "manifest.json", run_manifest)
    return manifest


def sync_web(output: Path, web_id: str, web_public: Path) -> None:
    source = output / "viz"
    target = web_public / "data" / "pilots" / web_id / "viz"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(source, target)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", choices=(*PILOTS, "all"), default="all")
    parser.add_argument("--outputs", type=Path, default=Path("outputs"))
    parser.add_argument("--web-public", type=Path, default=Path("../web/public"))
    parser.add_argument(
        "--cache", type=Path, default=Path("data/downloads/open_buildings")
    )
    parser.add_argument("--viewsheds", action="store_true")
    parser.add_argument("--selected-only", action="store_true")
    parser.add_argument("--ghs", type=Path)
    parser.add_argument("--buildings", action="store_true")
    parser.add_argument("--no-sync", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    pilots = PILOTS if args.pilot == "all" else {args.pilot: PILOTS[args.pilot]}
    for web_id, output_id in pilots.items():
        output = args.outputs / output_id
        manifest = build_pilot(
            output,
            include_viewsheds=args.viewsheds,
            selected_only=args.selected_only,
            ghs=args.ghs,
            buildings=args.buildings,
            cache=args.cache,
        )
        if not args.no_sync:
            sync_web(output, web_id, args.web_public)
        print(f"{web_id}: {len(manifest['artifacts'])} artefactos")


if __name__ == "__main__":
    main()
