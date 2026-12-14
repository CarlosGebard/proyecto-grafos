"""Recortes reproducibles de localidades rurales del Censo 2024 (INE)."""

from __future__ import annotations

import gzip
import hashlib
import json
import math
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import geopandas as gpd
import mapbox_vector_tile
from pmtiles.reader import Reader
from pmtiles.tile import Compression
from shapely import make_valid, union_all
from shapely.geometry import shape

from src.data.prepare import download, fingerprint

CENSUS_2024_RESULTS_PAGE = "https://censo2024.ine.gob.cl/resultados/"
CENSUS_2024_VIEWER = "https://visualizador.ine.gob.cl/"
CENSUS_2024_PM_TILES = (
    "https://visualizador.ine.gob.cl/Datos_Procesados/Zonas_Localidades_CPV24.pmtiles"
)
CENSUS_2024_LABELS = (
    "https://visualizador.ine.gob.cl/Datos_Procesados/"
    "Zonas_Localidades_CPV24_labels.geojson?v=4"
)
CENSUS_2024_LAYER = "Zonas_Localidades_CPV24"
CENSUS_2024_ZOOM = 12
MVT_EXTENT = 4096


def _tile_xy(longitude: float, latitude: float, zoom: int) -> tuple[int, int]:
    scale = 2**zoom
    x = math.floor((longitude + 180.0) / 360.0 * scale)
    latitude = max(-85.05112878, min(85.05112878, latitude))
    y = math.floor(
        (1.0 - math.asinh(math.tan(math.radians(latitude))) / math.pi) / 2.0 * scale
    )
    return x, y


def _tile_transformer(zoom: int, tile_x: int, tile_y: int):
    scale = 2**zoom

    def transform(x: float, y: float) -> tuple[float, float]:
        longitude = (tile_x + x / MVT_EXTENT) / scale * 360.0 - 180.0
        mercator_y = math.pi * (1.0 - 2.0 * (tile_y + y / MVT_EXTENT) / scale)
        latitude = math.degrees(math.atan(math.sinh(mercator_y)))
        return longitude, latitude

    return transform


class CachedRangeSource:
    """Fuente HTTP Range persistente para no repetir descargas del INE."""

    def __init__(self, url: str, cache: Path):
        self.url = url
        self.cache = cache
        self.cache.mkdir(parents=True, exist_ok=True)
        self._memory: dict[tuple[int, int], bytes] = {}
        self.etag, self.last_modified = self._head()

    def _head(self) -> tuple[str | None, str | None]:
        request = Request(
            self.url,
            method="HEAD",
            headers={"User-Agent": "RedAustral-Censo2024/1.0"},
        )
        with urlopen(request, timeout=60) as response:
            return response.headers.get("ETag"), response.headers.get("Last-Modified")

    def __call__(self, offset: int, length: int) -> bytes:
        key = (offset, length)
        if key in self._memory:
            return self._memory[key]
        target = self.cache / f"{offset}-{length}.bin"
        if target.exists() and target.stat().st_size == length:
            data = target.read_bytes()
            self._memory[key] = data
            return data

        request = Request(
            self.url,
            headers={
                "Range": f"bytes={offset}-{offset + length - 1}",
                "User-Agent": "RedAustral-Censo2024/1.0",
            },
        )
        last_error: Exception | None = None
        for attempt in range(4):
            try:
                with urlopen(request, timeout=60) as response:
                    data = response.read()
                if len(data) != length:
                    raise OSError(
                        f"Rango INE incompleto: se esperaban {length} bytes y llegaron "
                        f"{len(data)}"
                    )
                temporary = target.with_suffix(".part")
                temporary.write_bytes(data)
                temporary.replace(target)
                self._memory[key] = data
                time.sleep(0.08)
                return data
            except (HTTPError, URLError, TimeoutError, OSError) as error:
                last_error = error
                if attempt < 3:
                    time.sleep(0.5 * 2**attempt)
        raise RuntimeError(f"No se pudo leer {self.url}: {last_error}")


def _decode_tile(
    reader: Reader,
    header: dict,
    zoom: int,
    tile_x: int,
    tile_y: int,
) -> list[dict]:
    payload = reader.get(zoom, tile_x, tile_y)
    if payload is None:
        return []
    if header["tile_compression"] == Compression.GZIP:
        payload = gzip.decompress(payload)
    decoded = mapbox_vector_tile.decode(
        payload,
        default_options={
            "geojson": True,
            "y_coord_down": True,
            "transformer": _tile_transformer(zoom, tile_x, tile_y),
        },
    )
    return decoded.get(CENSUS_2024_LAYER, {}).get("features", [])


def _prepared_key(area_wgs84) -> str:
    return hashlib.sha256(area_wgs84.wkb).hexdigest()[:16]


def prepare_census2024_population(data_dir: Path, area_wgs84) -> tuple[Path, dict]:
    """Materializa localidades cuyo punto oficial cae dentro del estudio."""
    key = _prepared_key(area_wgs84)
    directory = data_dir / "prepared/censo2024"
    target = directory / f"localidades-{key}.gpkg"
    audit_path = directory / f"localidades-{key}.json"
    if target.exists() and audit_path.exists():
        return target, json.loads(audit_path.read_text(encoding="utf-8"))

    downloads = data_dir / "downloads/censo2024"
    labels_path = download(CENSUS_2024_LABELS, downloads / "localidades-labels.geojson")
    labels = gpd.read_file(labels_path).to_crs(4326)
    required = {"GEOM_ID", "TIPO_LOC", "LOCALIDAD"}
    if not required <= set(labels.columns):
        raise ValueError(f"Etiquetas Censo 2024 sin campos {sorted(required)}")
    labels = labels.loc[
        (labels["TIPO_LOC"] == "LOCALIDAD") & labels.geometry.map(area_wgs84.covers)
    ].copy()
    if labels.empty:
        raise ValueError("No hay localidades rurales Censo 2024 en el área")
    if labels["GEOM_ID"].isna().any() or labels["GEOM_ID"].duplicated().any():
        raise ValueError("GEOM_ID nulo o duplicado en etiquetas Censo 2024")

    selected = {int(value) for value in labels["GEOM_ID"]}
    source = CachedRangeSource(CENSUS_2024_PM_TILES, downloads / "ranges")
    reader = Reader(source)
    header = reader.header()
    if header["max_zoom"] < CENSUS_2024_ZOOM:
        raise ValueError("El PMTiles oficial no contiene el nivel esperado")

    west, south, east, north = area_wgs84.bounds
    x_min, y_max = _tile_xy(west, south, CENSUS_2024_ZOOM)
    x_max, y_min = _tile_xy(east, north, CENSUS_2024_ZOOM)
    fragments: dict[int, list] = {identifier: [] for identifier in selected}
    properties: dict[int, dict] = {}
    tile_count = 0
    for tile_x in range(x_min, x_max + 1):
        for tile_y in range(y_min, y_max + 1):
            tile_count += 1
            for feature in _decode_tile(
                reader, header, CENSUS_2024_ZOOM, tile_x, tile_y
            ):
                props = feature["properties"]
                identifier = props.get("GEOM_ID")
                if identifier is None or int(identifier) not in selected:
                    continue
                identifier = int(identifier)
                properties.setdefault(identifier, props)
                fragments[identifier].append(shape(feature["geometry"]))

    missing = sorted(identifier for identifier, parts in fragments.items() if not parts)
    if missing:
        raise ValueError(f"Localidades sin geometría en PMTiles: {missing}")

    labels_by_id = labels.set_index(labels["GEOM_ID"].astype(int))
    rows = []
    suppressed = []
    for identifier in sorted(selected):
        props = properties[identifier]
        population = props.get("n_per")
        if population is None:
            suppressed.append(identifier)
            continue
        try:
            population = float(population)
        except (TypeError, ValueError):
            suppressed.append(identifier)
            continue
        if not math.isfinite(population) or population < 0:
            suppressed.append(identifier)
            continue
        geometry = make_valid(union_all(fragments[identifier])).intersection(area_wgs84)
        if geometry.is_empty:
            raise ValueError(
                f"Localidad {identifier} quedó sin geometría en el recorte"
            )
        label = labels_by_id.loc[identifier]
        rows.append(
            {
                "GEOM_ID": str(identifier),
                "LOCALIDAD": str(label["LOCALIDAD"]),
                "TIPO_LOC": "LOCALIDAD",
                "CUT": int(label["CUT"]),
                "COD_REGION": int(label["COD_REGION"]),
                "n_per": population,
                "label_longitude": float(label.geometry.x),
                "label_latitude": float(label.geometry.y),
                "geometry": geometry,
            }
        )

    if not rows:
        raise ValueError("Censo 2024 no dejó localidades con población publicable")
    frame = gpd.GeoDataFrame(rows, crs=4326)
    directory.mkdir(parents=True, exist_ok=True)
    frame.to_file(target, layer="localidades", driver="GPKG")
    audit = {
        "dataset": "Censo de Población y Vivienda 2024",
        "publisher": "Instituto Nacional de Estadísticas de Chile (INE)",
        "results_page": CENSUS_2024_RESULTS_PAGE,
        "viewer": CENSUS_2024_VIEWER,
        "pmtiles_url": CENSUS_2024_PM_TILES,
        "labels_url": CENSUS_2024_LABELS,
        "etag": source.etag,
        "last_modified": source.last_modified,
        "layer": CENSUS_2024_LAYER,
        "tile_zoom": CENSUS_2024_ZOOM,
        "tile_count": tile_count,
        "selection_rule": "TIPO_LOC=LOCALIDAD; official label point inside study area",
        "geometry_rule": "tile fragments dissolved by GEOM_ID and clipped to study area",
        "population_rule": "full official n_per for each selected locality",
        "records": len(frame),
        "population_total": float(frame["n_per"].sum()),
        "excluded_suppressed_or_invalid": len(suppressed),
        "excluded_geom_ids": suppressed,
        "labels_input": fingerprint(labels_path),
    }
    audit_path.write_text(
        json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return target, audit
