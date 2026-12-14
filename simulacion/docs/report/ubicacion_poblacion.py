"""¿Dónde están realmente las personas respecto del punto de demanda?

El modelo evalúa toda la población de una localidad en un único punto interior
de su polígono (``representative_point`` de SUBDERE/Censo 2017). Este script
revisa, antes de cualquier contacto con el usuario, si ese punto representa el
lugar donde vive la gente. Para cada piloto:

- mide el tamaño de los polígonos de localidad y qué proporción de la población
  vive en polígonos grandes (un punto por polígono es tanto más grueso cuanto
  más grande el polígono);
- contrasta los puntos con una fuente independiente: la malla de población
  GHS-POP R2023A (Comisión Europea, JRC), de 100 m, que reparte los conteos
  censales entre celdas según la superficie construida detectada por satélite.
  Calcula, por localidad, el centro de gravedad de esa malla y la fracción de
  su población que cae cerca del punto de demanda (250 m a 2 km);
- experimento de sensibilidad: repite la corrida del piloto moviendo cada punto
  de demanda al centro de gravedad de GHS-POP dentro de su polígono (misma
  población, mismos candidatos, mismo DEM y LOS) y compara el óptimo.

La cobertura con los puntos originales se recalcula y se exige idéntica a
``graph.json``: la reconstrucción de la instancia es fiel antes de mover nada.

Uso (desde ``simulacion/``)::

    uv run python docs/report/ubicacion_poblacion.py --ghs <malla.tif> \\
        outputs/biobio outputs/metropolitana outputs/yumbel-criterio

La malla R14_C12 (1000 km x 1000 km, cubre las tres ventanas) se descarga de
``jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_POP_GLOBE_R2023A/
GHS_POP_E2020_GLOBE_R2023A_54009_100/V1-0/tiles/`` y se guarda bajo
``data/downloads/ghs/`` (no versionada). Escribe ``ubicacion.json`` en cada
directorio medido. GHS-POP es un modelo, no un catastro: sirve como contraste
independiente, no como verdad de terreno.
"""

import argparse
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import geopandas as gpd  # noqa: E402
import numpy as np  # noqa: E402
import rasterio  # noqa: E402
from pyproj import Transformer  # noqa: E402
from rasterio.windows import from_bounds  # noqa: E402
from shapely.geometry import Point  # noqa: E402

from src.algorithms.connected import greedy_conectado, resolver  # noqa: E402
from src.geo.coverage import compute_coverage  # noqa: E402
from src.geo.elevation import ElevationModel  # noqa: E402
from src.graph.builder import build_graph  # noqa: E402
from src.graph.models import AntennaCandidate, DemandNode  # noqa: E402

UMBRALES_M = (250, 500, 1000, 2000)
AREAS_KM2 = (1, 5, 10)


def _celdas_ghs(ruta: Path, bounds: tuple, crs_metrico) -> tuple[np.ndarray, ...]:
    """Centros (CRS métrico) y población de las celdas GHS-POP con población."""
    west, south, east, north = bounds
    with rasterio.open(ruta) as fuente:
        a_malla = Transformer.from_crs("EPSG:4326", fuente.crs, always_xy=True)
        # La envolvente en la proyección de la malla, muestreando el borde.
        lon = np.linspace(west, east, 60)
        lat = np.linspace(south, north, 60)
        borde = np.array(
            [a_malla.transform(x, y) for x in lon for y in lat], dtype=float
        )
        ventana = from_bounds(
            borde[:, 0].min(),
            borde[:, 1].min(),
            borde[:, 0].max(),
            borde[:, 1].max(),
            transform=fuente.transform,
        )
        datos = fuente.read(1, window=ventana, masked=True).astype(float)
        transformada = fuente.window_transform(ventana)
        crs_malla = fuente.crs
    datos = datos.filled(0.0)
    filas, columnas = np.nonzero(datos > 0)
    x = transformada.c + (columnas + 0.5) * transformada.a
    y = transformada.f + (filas + 0.5) * transformada.e
    a_metrico = Transformer.from_crs(crs_malla, crs_metrico, always_xy=True)
    x_metrico, y_metrico = a_metrico.transform(x, y)
    return x_metrico, y_metrico, datos[filas, columnas]


def _candidatos(salida: Path, dem, ids: set[str]) -> list:
    features = json.loads((salida / "candidates.geojson").read_text())["features"]
    a_dem = Transformer.from_crs("EPSG:4326", dem.crs, always_xy=True)
    candidatos = []
    for feature in features:
        propiedades = feature["properties"]
        if propiedades["id"] not in ids:
            continue
        lon, lat = feature["geometry"]["coordinates"]
        x, y = a_dem.transform(lon, lat)
        candidatos.append(
            AntennaCandidate(
                propiedades["id"],
                lat,
                lon,
                propiedades["elevation"],
                Point(x, y),
                radius_m=propiedades.get("radius_m") or None,
            )
        )
    return sorted(candidatos, key=lambda c: c.id)


def _demandas(salida: Path, dem) -> list[DemandNode]:
    """Localidades con su punto original, tal como las carga el pipeline."""
    frame = gpd.read_file(salida / "demand.geojson").to_crs(dem.crs)
    points = gpd.read_file(salida / "demand_points.geojson").to_crs(dem.crs)
    if points["id"].astype(str).duplicated().any():
        raise ValueError(f"{salida.name}: demand_points contiene ids duplicados")
    points_by_id = points.set_index(points["id"].astype(str)).geometry
    frame["demand_point"] = frame["id"].astype(str).map(points_by_id)
    if frame["demand_point"].isna().any():
        raise ValueError(f"{salida.name}: faltan puntos de demanda exportados")
    nodos = []
    for _, fila in frame.iterrows():
        lonlat = gpd.GeoSeries([fila["demand_point"]], crs=dem.crs).to_crs(4326).iloc[0]
        nodos.append(
            DemandNode(
                str(fila["id"]),
                fila.geometry,
                lonlat.y,
                lonlat.x,
                float(fila["population"]),
                fila["demand_point"],
            )
        )
    return sorted(nodos, key=lambda n: n.id)


def medir(salida: Path, ghs: Path) -> dict:
    manifest = json.loads((salida / "manifest.json").read_text())
    config = manifest["config"]
    graph_data = json.loads((salida / "graph.json").read_text())
    metrics = json.loads((salida / "metrics.json").read_text())
    enlaces = {
        a: set(n)
        for a, n in json.loads((salida / "connectivity.json").read_text()).items()
    }
    por_algoritmo = {r["algorithm"]: r for r in metrics["results"]}
    exacto_original = por_algoritmo["exact_connected"]
    k = exacto_original["k"]

    dem = ElevationModel(salida / "dem.tif")
    candidatos = _candidatos(salida, dem, set(enlaces))
    originales = _demandas(salida, dem)
    parametros = (
        dem,
        config["max_distance_m"],
        config["antenna_height_m"],
        config["receiver_height_m"],
        config["sample_step_m"],
    )

    # Fidelidad de la reconstrucción: mismo grafo que la corrida versionada.
    cobertura, _ = compute_coverage(candidatos, originales, *parametros)
    reconstruido = {a: sorted(c) for a, c in cobertura.items()}
    if reconstruido != {a: sorted(b) for a, b in graph_data["coverage"].items()}:
        raise AssertionError(
            f"{salida.name}: la instancia reconstruida no es la versionada"
        )

    # --- Tamaño de los polígonos ----------------------------------------------
    poligonos = gpd.GeoDataFrame(
        {"id": [n.id for n in originales]},
        geometry=[n.geometry for n in originales],
        crs=dem.crs,
    )
    areas_km2 = (poligonos.area / 1e6).to_numpy()
    poblacion = np.array([n.population for n in originales])
    total = float(poblacion.sum())
    area = {
        "mediana_km2": round(float(statistics.median(areas_km2)), 3),
        "p90_km2": round(float(np.percentile(areas_km2, 90)), 3),
        "max_km2": round(float(areas_km2.max()), 3),
        "por_area": {
            f"mayor_a_{umbral}_km2": {
                "localidades": int((areas_km2 > umbral).sum()),
                "poblacion": float(poblacion[areas_km2 > umbral].sum()),
                "fraccion_poblacion": round(
                    float(poblacion[areas_km2 > umbral].sum() / total), 4
                ),
            }
            for umbral in AREAS_KM2
        },
    }

    # --- Contraste con GHS-POP ------------------------------------------------
    x, y, pesos = _celdas_ghs(ghs, manifest["study_bounds_wgs84"], dem.crs)
    celdas = gpd.GeoDataFrame(
        {"peso": pesos}, geometry=gpd.points_from_xy(x, y), crs=dem.crs
    )
    dentro = gpd.sjoin(
        celdas, poligonos[["id", "geometry"]], how="inner", predicate="within"
    )
    ghs_total = float(pesos.sum())
    ghs_en_localidades = float(dentro.peso.sum())

    filas = []
    for nodo in originales:
        propias = dentro[dentro.id == nodo.id]
        poblacion_ghs = float(propias.peso.sum())
        fila = {
            "id": nodo.id,
            "poblacion": nodo.population,
            "poblacion_ghs": poblacion_ghs,
        }
        if poblacion_ghs > 0:
            w = propias.peso.to_numpy()
            cx = float((propias.geometry.x.to_numpy() * w).sum() / w.sum())
            cy = float((propias.geometry.y.to_numpy() * w).sum() / w.sum())
            distancias = np.hypot(
                propias.geometry.x.to_numpy() - nodo.point.x,
                propias.geometry.y.to_numpy() - nodo.point.y,
            )
            fila.update(
                {
                    "distancia_centroide_ghs_m": float(
                        np.hypot(cx - nodo.point.x, cy - nodo.point.y)
                    ),
                    "centroide_ghs": [cx, cy],
                    "fraccion_ghs_cerca": {
                        str(u): float(w[distancias <= u].sum() / w.sum())
                        for u in UMBRALES_M
                    },
                }
            )
        filas.append(fila)

    con_malla = [f for f in filas if f["poblacion_ghs"] > 0]
    pesos_ghs = np.array([f["poblacion_ghs"] for f in con_malla])
    distancias = np.array([f["distancia_centroide_ghs_m"] for f in con_malla])
    contraste = {
        "fuente": "GHS-POP R2023A, edición 2020, 100 m (JRC)",
        "ghs_poblacion_ventana": round(ghs_total, 1),
        "censo2024_poblacion_ventana": total,
        "ghs_poblacion_en_localidades": round(ghs_en_localidades, 1),
        "ghs_fraccion_fuera_de_localidades": round(
            1 - ghs_en_localidades / ghs_total, 4
        )
        if ghs_total
        else None,
        "localidades_con_poblacion_ghs": len(con_malla),
        "localidades_sin_poblacion_ghs": len(filas) - len(con_malla),
        "poblacion_sin_poblacion_ghs": float(
            sum(f["poblacion"] for f in filas if f["poblacion_ghs"] == 0)
        ),
        "distancia_centroide_ghs_m": {
            "mediana": round(float(statistics.median(distancias)), 1),
            "p90": round(float(np.percentile(distancias, 90)), 1),
            "max": round(float(distancias.max()), 1),
        },
        # Fracción de la población GHS-POP de las localidades que vive cerca
        # del punto de demanda (pondera cada localidad por su población GHS).
        "fraccion_ghs_cerca_del_punto": {
            str(u): round(
                float(
                    sum(
                        f["poblacion_ghs"] * f["fraccion_ghs_cerca"][str(u)]
                        for f in con_malla
                    )
                    / pesos_ghs.sum()
                ),
                4,
            )
            for u in UMBRALES_M
        },
        "localidades_a_mas_de_500_m": int((distancias > 500).sum()),
        "localidades_a_mas_de_1000_m": int((distancias > 1000).sum()),
    }

    # --- Sensibilidad: puntos en el centro de gravedad GHS-POP ---------------
    reubicados = []
    for nodo, fila in zip(originales, filas, strict=True):
        punto = nodo.point
        if "centroide_ghs" in fila:
            cx, cy = fila["centroide_ghs"]
            candidato = Point(cx, cy)
            if not nodo.geometry.covers(candidato):
                # Polígono no convexo: la celda poblada más cercana al centro.
                propias = dentro[dentro.id == nodo.id]
                lejanas = np.hypot(
                    propias.geometry.x.to_numpy() - cx,
                    propias.geometry.y.to_numpy() - cy,
                )
                candidato = propias.geometry.iloc[int(np.argmin(lejanas))]
            punto = candidato
        reubicados.append(
            DemandNode(
                nodo.id,
                nodo.geometry,
                nodo.latitude,
                nodo.longitude,
                nodo.population,
                punto,
            )
        )
    movidos = [
        a.point.distance(b.point) for a, b in zip(originales, reubicados, strict=True)
    ]
    elevaciones = dem.sample(np.array([[d.point.x, d.point.y] for d in reubicados]))
    sin_dem = int((~np.isfinite(elevaciones)).sum())
    cobertura_nueva, _ = compute_coverage(candidatos, reubicados, *parametros)
    graph_nuevo = build_graph(candidatos, reubicados, cobertura_nueva)
    solucion = resolver(graph_nuevo, enlaces, k, budget=50_000_000)
    goloso = greedy_conectado(graph_nuevo, enlaces, k)
    seleccion_original = set(exacto_original["selected"])
    sensibilidad = {
        "regla": "punto de demanda en el centro de gravedad GHS-POP del polígono",
        "localidades_movidas": sum(1 for d in movidos if d > 0),
        "desplazamiento_m": {
            "mediana": round(float(statistics.median(movidos)), 1),
            "p90": round(float(np.percentile(movidos, 90)), 1),
            "max": round(float(max(movidos)), 1),
        },
        "puntos_sin_dem": sin_dem,
        "poblacion_sin_dem": float(
            sum(
                n.population
                for n, ok in zip(reubicados, elevaciones, strict=True)
                if not np.isfinite(ok)
            )
        ),
        "aristas_gcov_original": sum(map(len, graph_data["coverage"].values())),
        "aristas_gcov_reubicado": sum(map(len, cobertura_nueva.values())),
        "poblacion_cubierta": solucion.population_covered,
        "cobertura": round(100 * solucion.population_covered / total, 2),
        "cobertura_original": round(
            100 * exacto_original["population_covered"] / total, 2
        ),
        "seleccion": list(solucion.selected),
        "antenas_comunes_con_original": len(
            seleccion_original & set(solucion.selected)
        ),
        "goloso": goloso.population_covered,
        "evaluaciones": solucion.evaluations,
    }

    return {
        "instancia": salida.name,
        "area": area,
        "contraste_ghs": contraste,
        "sensibilidad": sensibilidad,
        "localidades": filas,
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("salidas", nargs="+", type=Path)
    parser.add_argument(
        "--ghs",
        type=Path,
        default=Path(
            "data/downloads/ghs/GHS_POP_E2020_GLOBE_R2023A_54009_100_V1_0_R14_C12.tif"
        ),
    )
    args = parser.parse_args(argv)
    for salida in args.salidas:
        fila = medir(salida, args.ghs)
        destino = salida / "ubicacion.json"
        destino.write_text(json.dumps(fila, indent=2, ensure_ascii=False) + "\n")
        print(f"== {salida.name} -> {destino}")
        for bloque in ("area", "contraste_ghs", "sensibilidad"):
            print(f"  [{bloque}] {json.dumps(fila[bloque], ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
