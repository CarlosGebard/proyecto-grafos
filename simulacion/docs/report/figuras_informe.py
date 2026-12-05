"""Figuras del informe final, dibujadas desde los artefactos versionados.

Tres figuras, cada una con un panel por piloto:

1. ``grafos_pilotos``: el grafo de enlaces ``G_conn`` sobre el territorio
   (nodos = candidatos, tamaño proporcional al grado; rellenos, los elegidos
   por el óptimo) y las localidades coloreadas por estado frente a la solución
   (cubierta / alcanzable no cubierta / sin alcance).
2. ``ubicacion_poblacion``: polígonos de localidad, punto de demanda del modelo
   y centro de gravedad de la malla GHS-POP dentro de cada polígono
   (``ubicacion.json``).
3. ``resultados``: población por estado con el techo que deja el grafo, y
   cobertura del óptimo según el número de antenas (``estructura.json``).

Uso (desde ``simulacion/``)::

    uv run python docs/report/figuras_informe.py

Escribe PDF vectorial y PNG de 200 dpi en ``../informe/figuras/``. Requiere
correr antes ``estructura_grafos.py`` y ``ubicacion_poblacion.py``.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import matplotlib  # noqa: E402

matplotlib.use("Agg")

import geopandas as gpd  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Polygon as Poligono  # noqa: E402
from pyproj import Transformer  # noqa: E402

# Paleta Okabe-Ito: distinguible con daltonismo y en escala de grises.
AZUL, VERDE, NARANJA, CELESTE = "#0072B2", "#009E73", "#E69F00", "#56B4E9"
LADRILLO, GRIS, TINTA = "#D55E00", "#8C8C8C", "#1A1A1A"
PILOTOS = ("biobio", "metropolitana", "yumbel-criterio")
ROTULOS = {
    "biobio": "Biobío",
    "metropolitana": "Metropolitana",
    "yumbel-criterio": "Yumbel",
}
SALIDAS = Path(__file__).resolve().parents[2] / "outputs"
DESTINO = Path(__file__).resolve().parents[3] / "informe" / "figuras"


def _json(ruta: Path) -> dict:
    return json.loads(ruta.read_text())


def _es(valor: float, decimales: int = 1) -> str:
    """Número en formato español (coma decimal)."""
    return f"{valor:.{decimales}f}".replace(".", ",")


def _x_y(features: list[dict], crs) -> list[tuple[float, float]]:
    """Coordenadas métricas (km) de una colección de puntos GeoJSON."""
    a_metrico = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    return [
        (p[0] / 1000, p[1] / 1000)
        for p in (a_metrico.transform(*f["geometry"]["coordinates"]) for f in features)
    ]


def _panel_mapa(ax, titulo: str, limites: tuple[float, float, float, float]) -> None:
    """Ejes de mapa sin ticks, con escala de 5 km y marco gris."""
    x_min, y_min, x_max, y_max = limites
    ax.set_xlim(x_min, x_max)
    ax.set_ylim(y_min, y_max)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title(titulo, fontsize=8)
    for borde in ax.spines.values():
        borde.set_color(GRIS)
    x0, y0 = x_min + 0.05 * (x_max - x_min), y_min + 0.05 * (y_max - y_min)
    ax.plot([x0, x0 + 5], [y0, y0], color=TINTA, linewidth=1.6, solid_capstyle="butt")
    ax.text(x0 + 2.5, y0 + 0.035 * (y_max - y_min), "5 km", ha="center", fontsize=6.5)


def _guardar(figura, nombre: str) -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    for extension in ("pdf", "png"):
        figura.savefig(
            DESTINO / f"{nombre}.{extension}",
            dpi=200,
            bbox_inches="tight",
            pad_inches=0.02,
            metadata={"CreationDate": None},
        )
    plt.close(figura)
    print(f"{nombre}.pdf y .png -> {DESTINO}")


def figura_grafos() -> None:
    figura, ejes = plt.subplots(1, 3, figsize=(6.4, 2.45))
    for ax, piloto in zip(ejes, PILOTOS, strict=True):
        salida = SALIDAS / piloto
        manifest = _json(salida / "manifest.json")
        grafo = _json(salida / "graph.json")
        exacto = next(
            r
            for r in _json(salida / "metrics.json")["results"]
            if r["algorithm"] == "exact_connected"
        )
        estructura = _json(salida / "estructura.json")
        enlaces = _json(salida / "connectivity.json")
        localidades = _json(salida / "demand_points.geojson")["features"]
        # El mapa exporta también candidatos excluidos por agua: sólo la instancia.
        candidatos = [
            f
            for f in _json(salida / "candidates.geojson")["features"]
            if f["properties"]["id"] in enlaces
        ]
        cubiertas = set(exacto["covered"])
        alcanzables = set().union(*map(set, grafo["coverage"].values()))
        estado = {
            d: "covered"
            if d in cubiertas
            else "reachable"
            if d in alcanzables
            else "unreachable"
            for d in grafo["population"]
        }
        elegidos = set(exacto["selected"])
        puntos_d = _x_y(localidades, manifest["metric_crs"])
        puntos_c = _x_y(candidatos, manifest["metric_crs"])
        posicion = {
            f["properties"]["id"]: p for f, p in zip(candidatos, puntos_c, strict=True)
        }
        for a, vecinos in enlaces.items():
            for b in vecinos:
                if a < b:
                    ax.plot(
                        *zip(*[posicion[a], posicion[b]], strict=True),
                        color=AZUL,
                        linewidth=0.4,
                        alpha=0.22,
                        zorder=1,
                    )
        colores = {"unreachable": GRIS, "reachable": NARANJA, "covered": VERDE}
        nombres = {
            "unreachable": "sin alcance",
            "reachable": "alcanzable, no cubierta",
            "covered": "localidad cubierta",
        }
        for nombre in ("unreachable", "reachable", "covered"):
            puntos = [
                p
                for f, p in zip(localidades, puntos_d, strict=True)
                if estado[f["properties"]["id"]] == nombre
            ]
            ax.scatter(
                *zip(*puntos, strict=True),
                s=9,
                color=colores[nombre],
                edgecolors="white",
                linewidths=0.3,
                zorder=3,
                label=nombres[nombre],
            )
        for f, (x, y) in zip(candidatos, puntos_c, strict=True):
            identificador = f["properties"]["id"]
            elegido = identificador in elegidos
            ax.scatter(
                x,
                y,
                s=6 + 0.9 * len(enlaces[identificador]),
                facecolors=AZUL if elegido else "white",
                edgecolors=AZUL,
                linewidths=0.9,
                zorder=4 if elegido else 2,
                label="antena elegida" if elegido else "candidato (tamaño ∝ grado)",
            )
        xs = [p[0] for p in puntos_d + puntos_c]
        ys = [p[1] for p in puntos_d + puntos_c]
        _panel_mapa(
            ax,
            f"{ROTULOS[piloto]}\n{len(enlaces)} candidatos · "
            f"{estructura['g_conn']['aristas']} enlaces",
            (min(xs) - 0.7, min(ys) - 0.7, max(xs) + 0.7, max(ys) + 0.7),
        )
    control, etiquetas = ejes[0].get_legend_handles_labels()
    vistos = dict(zip(etiquetas, control, strict=True))
    figura.legend(
        vistos.values(),
        vistos.keys(),
        loc="lower center",
        ncol=5,
        frameon=False,
        fontsize=6.8,
        bbox_to_anchor=(0.5, -0.035),
    )
    figura.tight_layout(w_pad=0.5, rect=(0, 0.1, 1, 1))
    _guardar(figura, "grafos_pilotos")


def figura_ubicacion() -> None:
    figura, ejes = plt.subplots(1, 3, figsize=(6.4, 2.6))
    for ax, piloto in zip(ejes, PILOTOS, strict=True):
        salida = SALIDAS / piloto
        manifest = _json(salida / "manifest.json")
        datos = _json(salida / "ubicacion.json")
        poligonos = gpd.read_file(salida / "demand.geojson").to_crs(
            manifest["metric_crs"]
        )
        origen = np.asarray(poligonos.total_bounds[:2])
        localidades = _json(salida / "demand_points.geojson")["features"]
        for geometria in poligonos.geometry:
            partes = (
                geometria.geoms
                if geometria.geom_type == "MultiPolygon"
                else [geometria]
            )
            for parte in partes:
                ax.add_patch(
                    Poligono(
                        np.asarray(parte.exterior.coords) / 1000 - origen / 1000,
                        closed=True,
                        fill=False,
                        edgecolor=GRIS,
                        linewidth=0.35,
                        zorder=1,
                    )
                )
        puntos = np.asarray(_x_y(localidades, manifest["metric_crs"])) - origen / 1000
        centros = (
            np.asarray(
                [
                    [c / 1000 for c in fila["centroide_ghs"]]
                    for fila in datos["localidades"]
                    if "centroide_ghs" in fila
                ]
            )
            - origen / 1000
        )
        ax.scatter(
            centros[:, 0],
            centros[:, 1],
            s=12,
            marker="x",
            color=CELESTE,
            linewidths=0.8,
            zorder=2,
            label="centro de gravedad GHS-POP de la localidad",
        )
        ax.scatter(
            puntos[:, 0],
            puntos[:, 1],
            s=5 + 1.2 * np.sqrt([f["properties"]["population"] for f in localidades]),
            color=LADRILLO,
            edgecolors="white",
            linewidths=0.3,
            zorder=3,
            label="punto de demanda del modelo (tamaño ∝ población)",
        )
        distancias = datos["contraste_ghs"]["distancia_centroide_ghs_m"]
        min_x, min_y, max_x, max_y = poligonos.total_bounds / 1000
        min_x, min_y = min_x - origen[0] / 1000, min_y - origen[1] / 1000
        max_x, max_y = max_x - origen[0] / 1000, max_y - origen[1] / 1000
        _panel_mapa(
            ax,
            f"{ROTULOS[piloto]}\nmediana {_es(distancias['mediana'], 0)} m"
            f" · máx. {_es(distancias['max'] / 1000)} km",
            (min_x - 0.4, min_y - 0.4, max_x + 0.4, max_y + 0.4),
        )
    control, etiquetas = ejes[0].get_legend_handles_labels()
    vistos = dict(zip(etiquetas, control, strict=True))
    figura.legend(
        vistos.values(),
        vistos.keys(),
        loc="lower center",
        ncol=2,
        frameon=False,
        fontsize=6.8,
        bbox_to_anchor=(0.5, -0.045),
    )
    figura.tight_layout(w_pad=0.5, rect=(0, 0.1, 1, 1))
    _guardar(figura, "ubicacion_poblacion")


def figura_resultados() -> None:
    figura, (izquierda, derecha) = plt.subplots(1, 2, figsize=(6.4, 2.35))
    techos, curvas, estados = [], {}, []
    for piloto in PILOTOS:
        datos = _json(SALIDAS / piloto / "estructura.json")
        estados.append(datos["estados"])
        techos.append(datos["estados"]["cobertura_techo"])
        curvas[piloto] = datos["curva_por_m"]

    # Izquierda: población por estado, en % de la ventana.
    tramos = (
        ("poblacion_cubierta", "cubierta", VERDE),
        ("poblacion_alcanzable_no_cubierta", "alcanzable, no cubierta", NARANJA),
        ("poblacion_sin_alcance", "sin alcance", GRIS),
    )
    filas = range(len(PILOTOS))
    base = np.zeros(len(PILOTOS))
    for clave, nombre, color in tramos:
        valores = np.array([100 * e[clave] / e["poblacion_total"] for e in estados])
        izquierda.barh(filas, valores, left=base, color=color, height=0.5, label=nombre)
        base = base + valores
    for i, techo in enumerate(techos):
        izquierda.plot([techo, techo], [i - 0.33, i + 0.33], color=TINTA, linewidth=1.5)
        izquierda.text(
            techo + 1.2, i, f"techo {_es(techo)} %", va="center", fontsize=6.8
        )
    izquierda.set_yticks(list(filas), [ROTULOS[p] for p in PILOTOS], fontsize=8)
    izquierda.invert_yaxis()
    izquierda.set_xlim(0, 108)
    izquierda.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100 %"])
    izquierda.tick_params(axis="x", labelsize=7)
    izquierda.set_title("Población de la ventana por estado", fontsize=8)
    izquierda.legend(
        frameon=False,
        fontsize=6.8,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.14),
        ncol=3,
    )
    for borde in ("top", "right"):
        izquierda.spines[borde].set_visible(False)

    # Derecha: óptimo según el número de antenas, con el techo de cada grafo.
    for piloto, color, techo in zip(
        PILOTOS, (AZUL, VERDE, LADRILLO), techos, strict=True
    ):
        curva = curvas[piloto]
        derecha.plot(
            [p["m"] for p in curva],
            [p["cobertura"] for p in curva],
            marker="o",
            markersize=3.2,
            linewidth=1.2,
            color=color,
            label=f"{ROTULOS[piloto]} (techo {_es(techo)} %)",
        )
    # Línea punteada: techo que deja el grafo (total menos población sin alcance).
    for techo, color in zip(techos, (AZUL, VERDE, LADRILLO), strict=True):
        derecha.axhline(
            techo, color=color, linewidth=0.7, linestyle=(0, (3, 3)), alpha=0.8
        )
    derecha.set_xlabel("número de antenas", fontsize=8)
    derecha.set_ylabel("población cubierta (%)", fontsize=8)
    derecha.set_xticks(range(1, 6))
    derecha.set_xlim(0.8, 5.2)
    derecha.set_ylim(15, 100)
    derecha.tick_params(labelsize=7)
    derecha.grid(axis="y", color="#DDDDDD", linewidth=0.5)
    derecha.set_title("Óptimo exacto con $m$ antenas", fontsize=8)
    derecha.legend(
        frameon=False, fontsize=7, loc="center right", bbox_to_anchor=(0.99, 0.37)
    )
    for borde in ("top", "right"):
        derecha.spines[borde].set_visible(False)
    figura.tight_layout(w_pad=1.2)
    _guardar(figura, "resultados")


def main() -> None:
    figura_grafos()
    figura_ubicacion()
    figura_resultados()


if __name__ == "__main__":
    main()
