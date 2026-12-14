"""Tiempos de ejecución del motor sobre los artefactos versionados.

Vuelve a correr los tres algoritmos del pipeline sobre ``graph.json`` y
``connectivity.json`` de cada piloto, sin tocar el motor ni los datos, y mide
cuánto tardan: el exacto conectado (ESU), el exacto de la variante libre (fuerza
bruta, referencia de costo) y el goloso. Cada corrida se repite y se conserva la
mediana y el mínimo; la primera repetición se contrasta con ``metrics.json``
(mismo valor objetivo y mismo número de evaluaciones), para que el tiempo
medido corresponda al resultado reportado.

Junto al motor se copian los tiempos que la corrida versionada registró en
``manifest.json`` (etapas del pipeline) y ``metrics.json`` (algoritmos).

Uso (desde ``simulacion/``)::

    uv run python docs/report/tiempos_motor.py --repeticiones 7 \\
        outputs/biobio outputs/metropolitana outputs/yumbel-criterio

Escribe ``tiempos.json`` en cada directorio medido, con la máquina y la fecha de
la medición. Los tiempos dependen del equipo: comparar sólo mediciones de una
misma ejecución del script.
"""

import argparse
import json
import os
import platform
import statistics
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter, process_time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.algorithms.connected import greedy_conectado, resolver  # noqa: E402
from src.graph.models import CoverageGraph  # noqa: E402


def _modelo_cpu() -> str:
    for linea in Path("/proc/cpuinfo").read_text().splitlines():
        if linea.startswith("model name"):
            return linea.split(":", 1)[1].strip()
    return platform.processor() or "desconocido"


def medir(salida: Path, repeticiones: int) -> dict:
    graph_data = json.loads((salida / "graph.json").read_text())
    graph = CoverageGraph(
        {a: set(b) for a, b in graph_data["coverage"].items()},
        graph_data["population"],
    )
    graph.validate()
    connectivity = {
        antenna: set(neighbors)
        for antenna, neighbors in json.loads(
            (salida / "connectivity.json").read_text()
        ).items()
    }
    metrics = json.loads((salida / "metrics.json").read_text())
    manifest = json.loads((salida / "manifest.json").read_text())
    por_algoritmo = {r["algorithm"]: r for r in metrics["results"]}
    k = por_algoritmo["exact_connected"]["k"]
    budget = manifest["config"]["max_evaluations"]
    corridas = {
        "exacto_conectado": lambda: resolver(graph, connectivity, k, budget=budget),
        "exacto_libre": lambda: resolver(graph, None, k, budget=budget),
        "goloso_conectado": lambda: greedy_conectado(graph, connectivity, k),
    }
    esperado = {
        "exacto_conectado": "exact_connected",
        "exacto_libre": "exact",
        "goloso_conectado": "greedy_connected",
    }

    algoritmos = {}
    for nombre, correr in corridas.items():
        parejas = []
        for _ in range(repeticiones + 1):
            # La primera vuelta calienta cachés y no entra a la estadística.
            inicio, cpu = perf_counter(), process_time()
            solucion = correr()
            parejas.append((perf_counter() - inicio, process_time() - cpu))
        registro = por_algoritmo.get(esperado[nombre])
        if registro is not None and (
            solucion.population_covered != registro["population_covered"]
            or solucion.evaluations != registro["evaluations"]
        ):
            raise AssertionError(
                f"{salida.name}/{nombre}: la corrida medida no reproduce metrics.json"
            )
        muros = sorted(pareja[0] for pareja in parejas[1:])
        algoritmos[nombre] = {
            "evaluaciones": solucion.evaluations,
            "poblacion_cubierta": solucion.population_covered,
            "mediana_s": round(statistics.median(muros), 4),
            "minimo_s": round(muros[0], 4),
            "maximo_s": round(muros[-1], 4),
            "cpu_mediana_s": round(
                statistics.median(pareja[1] for pareja in parejas[1:]), 4
            ),
            "us_por_evaluacion": round(
                1e6 * statistics.median(muros) / solucion.evaluations, 3
            ),
            "registrado_en_corrida_s": (
                registro["runtime_seconds"] if registro is not None else None
            ),
        }

    return {
        "instancia": salida.name,
        "k": k,
        "repeticiones": repeticiones,
        "fecha": datetime.now(UTC).isoformat(timespec="seconds"),
        "maquina": {
            "cpu": _modelo_cpu(),
            "nucleos": os.cpu_count(),
            "sistema": platform.platform(),
            "python": platform.python_version(),
        },
        "algoritmos": algoritmos,
        "pipeline_registrado": {
            "etapas_s": manifest["timings_seconds"],
            "total_s": manifest["pipeline_runtime_seconds"],
            "python_corrida": manifest["python"],
            "fecha_corrida": manifest["created_utc"],
        },
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("salidas", nargs="+", type=Path)
    parser.add_argument("--repeticiones", type=int, default=7)
    args = parser.parse_args(argv)
    if args.repeticiones < 1:
        parser.error("--repeticiones debe ser al menos 1")
    for salida in args.salidas:
        fila = medir(salida, args.repeticiones)
        destino = salida / "tiempos.json"
        destino.write_text(json.dumps(fila, indent=2, ensure_ascii=False) + "\n")
        print(f"== {salida.name} -> {destino}")
        for nombre, valores in fila["algoritmos"].items():
            print(
                f"  {nombre}: mediana {valores['mediana_s']} s"
                f" (mín {valores['minimo_s']}, máx {valores['maximo_s']});"
                f" {valores['evaluaciones']} evaluaciones;"
                f" {valores['us_por_evaluacion']} us/eval;"
                + (
                    f" corrida versionada {valores['registrado_en_corrida_s']:.4f} s"
                    if valores["registrado_en_corrida_s"] is not None
                    else " variante libre medida bajo demanda"
                )
            )
        print(
            f"  pipeline versionado: {fila['pipeline_registrado']['total_s']:.1f} s"
            f" (Python {fila['pipeline_registrado']['python_corrida']})"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
