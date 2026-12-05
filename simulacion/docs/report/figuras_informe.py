"""Figuras del informe final, dibujadas desde los artefactos versionados.

Tres figuras, cada una con un mensaje único y sin texto encima de los datos:

1. ``grafos_enlaces``: el grafo de enlaces ``G_conn`` de cada piloto. Sólo
   candidatos y enlaces (rellenos en negro, las antenas elegidas por el óptimo);
   las localidades no se dibujan.
2. ``ubicacion_poblacion``: dónde queda el punto de demanda respecto de la
   población. A la izquierda, Biobío como ejemplo: polígono de cada localidad,
   punto del modelo (área proporcional a su población) y centro de gravedad de
   la malla GHS-POP. A la derecha, la fracción de población de la malla que
   vive a menos de cierta distancia del punto en los tres pilotos.
3. ``resultados``: población de cada ventana por estado frente a la solución
   (el borde entre la franja naranja y la gris es el techo) y óptimo exacto
   según el número de antenas.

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
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Polygon as Poligono  # noqa: E402
from pyproj import Transformer  # noqa: E402

# Paleta Okabe-Ito: distinguible con daltonismo y en escala de grises.
AZUL, VERDE, NARANJA = "#0072B2", "#009E73", "#E69F00"
LADRILLO, GRIS, GRIS_CLARO, TINTA = "#D55E00", "#8C8C8C", "#B0B0B0", "#1A1A1A"
PILOTOS = ("biobio", "metropolitana", "yumbel-criterio")
ROTULOS = {
    "biobio": "Biobío",
    "metropolitana": "Metropolitana",
    "yumbel-criterio": "Yumbel",
}
# Un color por piloto, igual en todas las figuras.
COLORES_PILOTO = dict(zip(PILOTOS, (AZUL, VERDE, LADRILLO), strict=True))
# Área del punto de demanda (pt²) = base + por_habitante * población.
PUNTO_BASE, PUNTO_POR_HABITANTE = 3.0, 0.11
SALIDAS = Path(__file__).resolve().parents[2] / "outputs"
DESTINO = Path(__file__).resolve().parents[3] / "informe" / "figuras"

plt.rcParams.update(
    {
        "font.size": 8,
        "axes.titlesize": 9,
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
        "legend.fontsize": 7.5,
    }
)


def _json(ruta: Path) -> dict:
    return json.loads(ruta.read_text())


def _es(valor: float, decimales: int = 1) -> str:
    """Número en formato español (coma decimal)."""
    return f"{valor:.{decimales}f}".replace(".", ",")


def _miles(valor: float) -> str:
    return f"{int(round(valor)):,}".replace(",", ".")


def _piloto(nombre: str) -> dict:
    """Artefactos versionados de un piloto, en km desde la esquina de sus localidades."""
    salida = SALIDAS / nombre
    manifest = _json(salida / "manifest.json")
    grafo = _json(salida / "graph.json")
    enlaces = _json(salida / "connectivity.json")
    exacto = next(
        r
        for r in _json(salida / "metrics.json")["results"]
        if r["algorithm"] == "exact_connected"
    )
    localidades = _json(salida / "demand_points.geojson")["features"]
    # El mapa exporta también candidatos excluidos por agua: sólo la instancia.
    candidatos = [
        f
        for f in _json(salida / "candidates.geojson")["features"]
        if f["properties"]["id"] in enlaces
    ]
    a_metrico = Transformer.from_crs(
        "EPSG:4326", manifest["metric_crs"], always_xy=True
    )

    def km(features: list[dict]) -> np.ndarray:
        return np.array(
            [a_metrico.transform(*f["geometry"]["coordinates"]) for f in features]
        )

    origen = km(localidades).min(axis=0)
    cubiertas = set(exacto["covered"])
    alcanzables = set().union(*map(set, grafo["coverage"].values()))
    estado = {
        f["properties"]["id"]: "cubierta"
        if f["properties"]["id"] in cubiertas
        else "alcanzable"
        if f["properties"]["id"] in alcanzables
        else "sin_alcance"
        for f in localidades
    }
    return {
        "salida": salida,
        "metric_crs": manifest["metric_crs"],
        "enlaces": enlaces,
        "exacto": exacto,
        "localidades": localidades,
        "poblacion": np.array([f["properties"]["population"] for f in localidades]),
        "estado": estado,
        "puntos": km(localidades) / 1000 - origen / 1000,
        "candidatos_ids": [f["properties"]["id"] for f in candidatos],
        "candidatos": km(candidatos) / 1000 - origen / 1000,
        "origen": origen,
    }


def figura_grafos_enlaces() -> None:
    """El grafo de enlaces de cada piloto, con los nodos sobre una circunferencia."""
    figura, ejes = plt.subplots(1, 3, figsize=(6.4, 2.6), layout="constrained")
    guia = np.linspace(0, 2 * np.pi, 181)
    for ax, piloto in zip(ejes, PILOTOS, strict=True):
        d = _piloto(piloto)
        elegidos = set(d["exacto"]["selected"])
        # Nodos en orden de identificador sobre una circunferencia: la posición no
        # es geográfica, sólo importan los enlaces.
        n = len(d["candidatos_ids"])
        angulos = np.pi / 2 - 2 * np.pi * np.arange(n) / n
        nodos = np.column_stack([np.cos(angulos), np.sin(angulos)])
        posicion = dict(zip(d["candidatos_ids"], nodos, strict=True))
        segmentos = [
            [posicion[a], posicion[b]]
            for a, vecinos in d["enlaces"].items()
            for b in vecinos
            if a < b
        ]
        ax.add_collection(
            LineCollection(
                segmentos, colors=AZUL, linewidths=0.45, alpha=0.13, zorder=1
            )
        )
        ax.plot(
            np.cos(guia),
            np.sin(guia),
            color="#DDDDDD",
            linewidth=0.5,
            zorder=0,
        )
        elegido = np.array([i in elegidos for i in d["candidatos_ids"]])
        ax.scatter(
            *nodos[~elegido].T,
            s=46,
            facecolors="white",
            edgecolors=AZUL,
            linewidths=1.0,
            zorder=3,
        )
        ax.scatter(
            *nodos[elegido].T, s=80, facecolors=TINTA, edgecolors=TINTA, zorder=4
        )
        ax.set_xlim(-1.2, 1.2)
        ax.set_ylim(-1.2, 1.2)
        ax.set_aspect("equal")
        ax.axis("off")
        enlaces = sum(map(len, d["enlaces"].values())) // 2
        ax.set_title(f"{ROTULOS[piloto]}\n{n} candidatos · {enlaces} enlaces")
    figura.legend(
        handles=[
            Line2D(
                [],
                [],
                linestyle="",
                marker="o",
                markersize=6.8,
                markerfacecolor="white",
                markeredgecolor=AZUL,
                markeredgewidth=1.0,
                label="candidato",
            ),
            Line2D(
                [],
                [],
                linestyle="",
                marker="o",
                markersize=9,
                markerfacecolor=TINTA,
                markeredgecolor=TINTA,
                label="antena elegida",
            ),
            Line2D([], [], color=AZUL, linewidth=0.8, alpha=0.5, label="enlace"),
        ],
        loc="outside lower center",
        ncol=3,
        frameon=False,
    )
    _guardar(figura, "grafos_enlaces")


def _panel_mapa(ax, titulo: str, limites: tuple[float, float, float, float]) -> None:
    """Ejes de mapa: marco gris, sin ticks, igual escala y barra de 5 km bajo el marco."""
    x_min, y_min, x_max, y_max = limites
    ax.set_xlim(x_min, x_max)
    ax.set_ylim(y_min, y_max)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title(titulo)
    for borde in ax.spines.values():
        borde.set_color(GRIS)
    barra = 5.0 / (x_max - x_min)
    ax.plot(
        [0.02, 0.02 + barra],
        [-0.05, -0.05],
        transform=ax.transAxes,
        clip_on=False,
        color=TINTA,
        linewidth=1.8,
        solid_capstyle="butt",
    )
    ax.text(
        0.02 + barra / 2,
        -0.075,
        "5 km",
        transform=ax.transAxes,
        ha="center",
        va="top",
    )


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


def _sin_marco_superior(ax) -> None:
    ax.spines[["top", "right"]].set_visible(False)


def figura_ubicacion() -> None:
    """El punto de demanda frente a la población: un mapa de ejemplo y tres curvas."""
    ejemplo = "biobio"
    d = _piloto(ejemplo)
    datos = _json(d["salida"] / "ubicacion.json")
    poligonos = gpd.read_file(d["salida"] / "demand.geojson").to_crs(d["metric_crs"])
    figura, (mapa, curvas) = plt.subplots(
        1, 2, figsize=(6.6, 3.3), layout="constrained", width_ratios=[1, 1.55]
    )

    # Izquierda: mapa de ejemplo.
    origen = d["origen"] / 1000
    for geometria in poligonos.geometry:
        partes = (
            geometria.geoms if geometria.geom_type == "MultiPolygon" else [geometria]
        )
        for parte in partes:
            mapa.add_patch(
                Poligono(
                    np.asarray(parte.exterior.coords) / 1000 - origen,
                    closed=True,
                    fill=False,
                    edgecolor=GRIS,
                    linewidth=0.4,
                    zorder=1,
                )
            )
    centros = {
        fila["id"]: np.asarray(fila["centroide_ghs"]) / 1000 - origen
        for fila in datos["localidades"]
        if "centroide_ghs" in fila
    }
    puntos = d["puntos"]
    for identificador, punto in zip(d["estado"], puntos, strict=True):
        if identificador in centros:
            centro = centros[identificador]
            mapa.plot(
                [punto[0], centro[0]],
                [punto[1], centro[1]],
                color=GRIS_CLARO,
                linewidth=0.5,
                zorder=2,
            )
    mapa.scatter(
        puntos[:, 0],
        puntos[:, 1],
        s=PUNTO_BASE + PUNTO_POR_HABITANTE * d["poblacion"],
        color=NARANJA,
        edgecolors=TINTA,
        linewidths=0.4,
        zorder=3,
    )
    with_centros = np.array([centros[i] for i in d["estado"] if i in centros])
    mapa.scatter(
        with_centros[:, 0],
        with_centros[:, 1],
        marker="x",
        s=26,
        color=AZUL,
        linewidths=1.0,
        zorder=4,
    )
    min_x, min_y, max_x, max_y = poligonos.total_bounds / 1000 - np.tile(origen, 2)
    _panel_mapa(
        mapa,
        f"{ROTULOS[ejemplo]} (ejemplo)",
        (min_x - 0.3, min_y - 0.3, max_x + 0.3, max_y + 0.3),
    )

    # Derecha: población de la malla a menos de cierta distancia del punto.
    distancias = (0, 250, 500, 1000, 2000)
    finales = []
    for piloto in PILOTOS:
        fracciones = _json(SALIDAS / piloto / "ubicacion.json")["contraste_ghs"][
            "fraccion_ghs_cerca_del_punto"
        ]
        valores = [0.0] + [100 * fracciones[str(x)] for x in distancias[1:]]
        color = COLORES_PILOTO[piloto]
        curvas.plot(
            distancias, valores, marker="o", markersize=3.8, linewidth=1.4, color=color
        )
        finales.append((valores[-1], ROTULOS[piloto], color))
    # Rótulo a la derecha de cada curva, separado del anterior para que no se encime.
    separacion, anterior = 6.0, None
    for valor, rotulo, color in sorted(finales, reverse=True):
        posicion = valor if anterior is None else min(valor, anterior - separacion)
        anterior = posicion
        curvas.text(2080, posicion, rotulo, va="center", color=color)
    curvas.set_xlim(-40, 3100)
    curvas.set_ylim(0, 100)
    curvas.set_xticks([0, 500, 1000, 1500, 2000])
    curvas.set_yticks(range(0, 101, 20))
    curvas.set_xlabel("distancia al punto del modelo (m)")
    curvas.set_ylabel("población de la malla a menos\nde esa distancia (%)")
    curvas.set_title("Los tres pilotos")
    curvas.grid(axis="y", color="#E3E3E3", linewidth=0.5)
    _sin_marco_superior(curvas)

    referencias = [
        Line2D(
            [],
            [],
            linestyle="",
            marker="o",
            markersize=np.sqrt(PUNTO_BASE + PUNTO_POR_HABITANTE * habitantes),
            markerfacecolor=NARANJA,
            markeredgecolor=TINTA,
            markeredgewidth=0.4,
            label=f"punto del modelo: {habitantes} hab",
        )
        for habitantes in (25, 100, 400)
    ]
    figura.legend(
        handles=referencias
        + [
            Line2D(
                [],
                [],
                linestyle="",
                marker="x",
                markersize=5,
                color=AZUL,
                markeredgewidth=1.0,
                label="centro de gravedad de la malla GHS-POP",
            ),
            Line2D([], [], color=GRIS, linewidth=0.5, label="polígono de localidad"),
            Line2D(
                [],
                [],
                color=GRIS_CLARO,
                linewidth=0.8,
                label="del punto al centro de gravedad",
            ),
        ],
        loc="outside lower center",
        ncol=3,
        frameon=False,
    )
    _guardar(figura, "ubicacion_poblacion")


def figura_resultados() -> None:
    """Población por estado y óptimo según el número de antenas."""
    datos = [_json(SALIDAS / p / "estructura.json") for p in PILOTOS]
    figura, (estados, curvas) = plt.subplots(
        1, 2, figsize=(6.6, 2.9), layout="constrained", width_ratios=[1.3, 1]
    )

    # Izquierda: cada barra es la población de la ventana, repartida por estado.
    filas = np.arange(len(PILOTOS))
    base = np.zeros(len(PILOTOS))
    tramos = (
        ("poblacion_cubierta", "cubierta", VERDE, "white"),
        ("poblacion_alcanzable_no_cubierta", "alcanzable, no cubierta", NARANJA, TINTA),
        ("poblacion_sin_alcance", "sin alcance", GRIS_CLARO, TINTA),
    )
    for clave, nombre, color, texto in tramos:
        valores = np.array(
            [100 * d["estados"][clave] / d["estados"]["poblacion_total"] for d in datos]
        )
        estados.barh(
            filas,
            valores,
            left=base,
            color=color,
            height=0.55,
            edgecolor="white",
            linewidth=0.6,
            label=nombre,
        )
        for fila, (inicio, valor) in enumerate(zip(base, valores, strict=True)):
            if valor >= 9:
                estados.text(
                    inicio + valor / 2,
                    fila,
                    f"{_es(valor)} %",
                    ha="center",
                    va="center",
                    color=texto,
                )
        base = base + valores
    for fila, d in enumerate(datos):
        estados.text(
            102,
            fila,
            f"{_miles(d['estados']['poblacion_total'])} hab",
            va="center",
            color=TINTA,
        )
    estados.set_yticks(filas, [ROTULOS[p] for p in PILOTOS])
    estados.set_ylim(len(PILOTOS) - 0.5, -0.5)
    estados.set_xlim(0, 128)
    estados.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100 %"])
    estados.tick_params(axis="y", length=0)
    estados.legend(
        loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3, frameon=False
    )
    _sin_marco_superior(estados)

    # Derecha: líneas con rótulo directo; el techo de cada ventana, en punteado.
    for piloto, d in zip(PILOTOS, datos, strict=True):
        color = COLORES_PILOTO[piloto]
        xs = [paso["m"] for paso in d["curva_por_m"]]
        ys = [paso["cobertura"] for paso in d["curva_por_m"]]
        curvas.plot(xs, ys, marker="o", markersize=4, linewidth=1.4, color=color)
        curvas.plot(
            [0.85, 5.0],
            [d["estados"]["cobertura_techo"]] * 2,
            color=color,
            linewidth=0.9,
            linestyle=(0, (3, 3)),
        )
        curvas.text(
            5.18,
            ys[-1],
            f"{ROTULOS[piloto]}  {_es(ys[-1])} %",
            va="center",
            color=color,
        )
    curvas.set_xlim(0.7, 7.1)
    curvas.set_ylim(0, 100)
    curvas.set_xticks(range(1, 6))
    curvas.set_yticks(range(0, 101, 20))
    curvas.set_xlabel("número de antenas")
    curvas.set_ylabel("población cubierta (%)")
    curvas.grid(axis="y", color="#E3E3E3", linewidth=0.5)
    _sin_marco_superior(curvas)
    _guardar(figura, "resultados")


def main() -> None:
    figura_grafos_enlaces()
    figura_ubicacion()
    figura_resultados()


if __name__ == "__main__":
    main()
