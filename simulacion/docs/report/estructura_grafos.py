"""Estructura de los grafos de los pilotos (insumo del informe final).

Lee directorios de salida del pipeline (``graph.json``, ``connectivity.json``,
``candidates.geojson``, ``demand_points.geojson``, ``manifest.json``,
``metrics.json``) y mide, por instancia, lo que el informe comenta:

- ``G_conn`` (enlaces entre antenas): densidad, grados, componentes, triángulos,
  agrupamiento, degeneración y largo de los enlaces;
- ``G_cov`` (incidencia candidato-localidad): grados a ambos lados, antenas sin
  cobertura y localidades sin alcance, separando ``fuera de radio`` de
  ``sin LOS`` (en radio de alguna antena, pero sin línea de vista desde ninguna);
- estado de la población frente a la solución: cubierta, alcanzable no cubierta y
  sin alcance, con el techo que deja el grafo (total menos sin alcance);
- aporte de cada antena seleccionada al óptimo (población que sólo ella cubre);
- óptimo por número de antenas ``m = 1..k`` y su margen (rendimientos
  decrecientes).

Uso (desde ``simulacion/``)::

    uv run python docs/report/estructura_grafos.py outputs/biobio \\
        outputs/metropolitana outputs/yumbel-criterio

Escribe ``estructura.json`` en cada directorio medido. Las métricas del grafo
son deterministas (dependen sólo de artefactos versionados).
"""

import json
import statistics
import sys
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pyproj import Transformer  # noqa: E402
from shapely.geometry import Point  # noqa: E402

from src.algorithms.connected import resolver  # noqa: E402
from src.graph.models import CoverageGraph  # noqa: E402


def _triangulos(vecinos: dict[str, set[str]]) -> tuple[int, dict[str, int]]:
    """Triángulos del grafo y, por vértice, el doble de los triángulos que lo tocan."""
    por_vertice = {v: 0 for v in vecinos}
    total = 0
    for u, v in combinations(sorted(vecinos), 2):
        if v not in vecinos[u]:
            continue
        comunes = len(vecinos[u] & vecinos[v])
        total += comunes
        por_vertice[u] += comunes
        por_vertice[v] += comunes
    return total // 3, por_vertice


def _degeneracion(vecinos: dict[str, set[str]]) -> int:
    """Mayor k tal que existe un k-core no vacío (pelado por grado mínimo)."""
    grados = {v: len(n) for v, n in vecinos.items()}
    vivos = set(vecinos)
    maximo = 0
    while vivos:
        v = min(vivos, key=lambda x: (grados[x], x))
        maximo = max(maximo, grados[v])
        vivos.remove(v)
        for u in vecinos[v] & vivos:
            grados[u] -= 1
    return maximo


def _componentes(vecinos: dict[str, set[str]]) -> list[int]:
    pendientes = set(vecinos)
    tamaños = []
    while pendientes:
        inicio = min(pendientes)
        pila, visto = [inicio], {inicio}
        while pila:
            v = pila.pop()
            for u in vecinos[v] & pendientes:
                if u not in visto:
                    visto.add(u)
                    pila.append(u)
        pendientes -= visto
        tamaños.append(len(visto))
    return sorted(tamaños, reverse=True)


def _features(ruta: Path) -> list[dict]:
    return json.loads(ruta.read_text())["features"]


def _union(cobertura: dict[str, set[str]], antenas: set[str]) -> set[str]:
    return set().union(*(cobertura[a] for a in antenas)) if antenas else set()


def medir(salida: Path) -> dict:
    graph_data = json.loads((salida / "graph.json").read_text())
    graph = CoverageGraph(
        {a: set(b) for a, b in graph_data["coverage"].items()},
        graph_data["population"],
    )
    graph.validate()
    cov = graph.coverage
    pesos = graph.population
    enlaces = json.loads((salida / "connectivity.json").read_text())
    arcos = {a: set(n) for a, n in enlaces.items()}
    manifest = json.loads((salida / "manifest.json").read_text())
    metrics = json.loads((salida / "metrics.json").read_text())
    por_algoritmo = {r["algorithm"]: r for r in metrics["results"]}
    exacto = por_algoritmo["exact_connected"]
    k = exacto["k"]
    candidatos = {
        f["properties"]["id"]: f for f in _features(salida / "candidates.geojson")
    }
    localidades = {
        f["properties"]["id"]: f for f in _features(salida / "demand_points.geojson")
    }
    proyeccion = Transformer.from_crs(
        "EPSG:4326", manifest["metric_crs"], always_xy=True
    )

    def xy(feature) -> Point:
        lon, lat = feature["geometry"]["coordinates"]
        return Point(proyeccion.transform(lon, lat))

    radio = {
        a: (f["properties"].get("radius_m") or manifest["config"]["max_distance_m"])
        for a, f in candidatos.items()
    }

    # --- G_conn: grafo de enlaces entre antenas -----------------------------
    n = len(arcos)
    aristas = sum(map(len, arcos.values())) // 2
    grados = [len(v) for v in arcos.values()]
    triangulos, por_vertice = _triangulos(arcos)
    # por_vertice[v] cuenta dos veces cada triángulo de v (uno por arista de v).
    agrupamiento = [
        por_vertice[v] / (len(arcos[v]) * (len(arcos[v]) - 1))
        for v in arcos
        if len(arcos[v]) >= 2
    ]
    triples = sum(g * (g - 1) / 2 for g in grados)
    puntos = {a: xy(f) for a, f in candidatos.items()}
    largos = [
        puntos[u].distance(puntos[v])
        for u, v in combinations(sorted(arcos), 2)
        if v in arcos[u]
    ]
    g_conn = {
        "vertices": n,
        "aristas": aristas,
        "densidad": round(2 * aristas / (n * (n - 1)), 4),
        "grado_min": min(grados),
        "grado_mediano": statistics.median(grados),
        "grado_medio": round(2 * aristas / n, 2),
        "grado_max": max(grados),
        "componentes": _componentes(arcos),
        "triangulos": triangulos,
        "agrupamiento_medio": round(statistics.fmean(agrupamiento), 3)
        if agrupamiento
        else 0.0,
        "transitividad": round(3 * triangulos / triples, 3) if triples else 0.0,
        "degeneracion": _degeneracion(arcos),
        "enlace_km_medio": round(statistics.fmean(largos) / 1000, 2) if largos else 0.0,
        "enlace_km_max": round(max(largos) / 1000, 2) if largos else 0.0,
        "pares_en_radio": manifest["connectivity"]["los_checks"],
        # Extensión de los candidatos: ancho (este--oeste) y alto (norte--sur).
        "ancho_km": round(
            (max(p.x for p in puntos.values()) - min(p.x for p in puntos.values()))
            / 1000,
            1,
        ),
        "alto_km": round(
            (max(p.y for p in puntos.values()) - min(p.y for p in puntos.values()))
            / 1000,
            1,
        ),
    }

    # --- G_cov: incidencia candidato-localidad -------------------------------
    alcanzan = {d: 0 for d in pesos}
    for cubre in cov.values():
        for d in cubre:
            alcanzan[d] += 1
    peso_solo = {a: graph.weight(c) for a, c in cov.items()}
    grado_localidad = sorted(alcanzan.values())
    puntos_localidad = {d: xy(f) for d, f in localidades.items()}

    def en_radio(d: str) -> int:
        """Antenas cuyo radio alcanza ``d`` (antes de evaluar LOS)."""
        p = puntos_localidad[d]
        return sum(1 for a in sorted(cov) if p.distance(puntos[a]) <= radio[a])

    sin_alcance = [d for d in sorted(pesos) if alcanzan[d] == 0]
    fuera_de_radio = [d for d in sin_alcance if en_radio(d) == 0]
    g_cov = {
        "candidatos": len(cov),
        "localidades": len(pesos),
        "aristas": sum(map(len, cov.values())),
        "densidad": round(sum(map(len, cov.values())) / (len(cov) * len(pesos)), 4),
        "cobertura_por_antena_min": min(map(len, cov.values())),
        "cobertura_por_antena_mediana": statistics.median(
            sorted(len(c) for c in cov.values())
        ),
        "cobertura_por_antena_max": max(map(len, cov.values())),
        "antenas_sin_cobertura": sum(1 for c in cov.values() if not c),
        "poblacion_por_antena_max": max(peso_solo.values()),
        "localidades_grado_min": grado_localidad[0],
        "localidades_grado_mediana": statistics.median(grado_localidad),
        "localidades_grado_max": grado_localidad[-1],
        "pares_en_radio": manifest["coverage"]["los_checks"],
        "localidades_fuera_de_radio": len(fuera_de_radio),
        "poblacion_fuera_de_radio": graph.weight(set(fuera_de_radio)),
        "localidades_sin_los": len(sin_alcance) - len(fuera_de_radio),
        "poblacion_sin_los": graph.weight(set(sin_alcance))
        - graph.weight(set(fuera_de_radio)),
    }

    # --- Estado de la población frente a la solución -------------------------
    total = graph.weight(set(pesos))
    cubierta = exacto["population_covered"]
    sin_alcance_pob = graph.weight(set(sin_alcance))
    techo = total - sin_alcance_pob
    cubiertas, alcanzables = set(exacto["covered"]), set().union(*cov.values())
    por_estado = {
        "cubiertas": cubiertas,
        "alcanzables": alcanzables - cubiertas,
        "sin_alcance": set(sin_alcance),
    }
    cercana = {
        d: min(puntos_localidad[d].distance(puntos[a]) for a in puntos)
        for d in sorted(pesos)
    }
    estados = {
        "poblacion_total": total,
        "poblacion_cubierta": cubierta,
        "poblacion_alcanzable_no_cubierta": exacto["population_uncovered_reachable"],
        "poblacion_sin_alcance": sin_alcance_pob,
        "localidades_cubiertas": exacto["localities_by_status"]["covered"],
        "localidades_alcanzables_no_cubiertas": exacto["localities_by_status"][
            "reachable"
        ],
        "localidades_sin_alcance": len(sin_alcance),
        "techo": techo,
        "cobertura": round(100 * cubierta / total, 2),
        "cobertura_techo": round(100 * techo / total, 2),
        "fraccion_del_techo": round(cubierta / techo, 4) if techo else 0.0,
        # Mediana de la distancia a la candidata más cercana, por estado.
        "distancia_mediana_a_candidata_m": {
            nombre: round(statistics.median(cercana[d] for d in members))
            for nombre, members in por_estado.items()
            if members
        },
    }

    # --- Aporte de cada antena seleccionada -----------------------------------
    conjunto = set(exacto["selected"])
    aportes = [
        {
            "id": a,
            "radio_km": radio[a] / 1000,
            "localidades_sola": len(cov[a]),
            "poblacion_sola": peso_solo[a],
            # Población que sólo esta antena cubre dentro de S: lo que se pierde
            # al quitarla (la unión de las demás deja de alcanzarla).
            "aporte_unico": graph.weight(cov[a])
            - graph.weight(cov[a] & _union(cov, conjunto - {a})),
            "grado_conn": len(arcos[a]),
        }
        for a in exacto["selected"]
    ]

    # --- Óptimo por número de antenas ------------------------------------------
    curva = []
    for m in range(1, k + 1):
        solucion = resolver(graph, arcos, m, budget=50_000_000)
        curva.append(
            {
                "m": m,
                "poblacion": solucion.population_covered,
                "cobertura": round(100 * solucion.population_covered / total, 2),
                "evaluaciones": solucion.evaluations,
                "seleccion": list(solucion.selected),
            }
        )

    return {
        "instancia": salida.name,
        "k": k,
        "g_conn": g_conn,
        "g_cov": g_cov,
        "estados": estados,
        "antenas_seleccionadas": aportes,
        "curva_por_m": curva,
    }


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1
    for ruta in argv:
        salida = Path(ruta)
        fila = medir(salida)
        destino = salida / "estructura.json"
        destino.write_text(json.dumps(fila, indent=2, ensure_ascii=False) + "\n")
        print(f"== {fila['instancia']} -> {destino}")
        for bloque in ("g_conn", "g_cov", "estados"):
            print(f"  [{bloque}]")
            for clave, valor in fila[bloque].items():
                print(f"    {clave}: {valor}")
        print("  [curva_por_m]")
        for paso in fila["curva_por_m"]:
            print(
                f"    m={paso['m']}: {paso['poblacion']} ({paso['cobertura']}%)"
                f" evals={paso['evaluaciones']}"
            )
        print("  [antenas_seleccionadas]")
        for aporte in fila["antenas_seleccionadas"]:
            print(f"    {aporte}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
