# Optimización de Cobertura Territorial mediante Grafos

Proyecto Semestral de **Grafos y Algoritmos** (prof. Karol Suchan), diciembre de 2026.
Integrantes: Fernando Llancao, Gustavo Castro, Simón Onofri y Carlos Jara.

Herramienta de prefactibilidad para conectividad rural en Chile: dado un área, sus
localidades con población (SUBDERE) y un modelo de elevación real, elige hasta `k` sitios
de antena que maximizan la población única cubierta —cobertura por distancia y línea de
vista— con la red de antenas conectada. La selección es exacta: enumeración de subconjuntos
conexos (ESU) con unión incremental, cota de prefijos y desempate lexicográfico. Es un
*screening* territorial: no certifica cobertura radioeléctrica ni permisos de construcción.

## Contenido de la entrega

| Ruta | Contenido |
| --- | --- |
| `informe-final.pdf` | Informe Final de Proyecto Semestral |
| `README.md` | Este archivo |
| `REVISION.txt` | Commit empaquetado, sitio desplegado y archivos excluidos |
| `codigo/` | Código fuente: árbol del repositorio en el commit de entrega |

Repositorio público: <https://github.com/CarlosGebard/proyecto-grafos> (rama `main`).
Las rutas y comandos de este documento son relativos a `codigo/`, la raíz del repositorio.

## Software desplegado en la web

No requiere instalación ni clave: se abre en un navegador con conexión. Los mapas base
cargan teselas de OpenTopoMap desde el navegador; sin red, degradan al contorno local.

| Aplicación | URL | Qué muestra |
| --- | --- | --- |
| **Red Austral** | <https://not-narleeek.github.io/proyecto-grafos/> | Portada, atlas de Chile, simulación por pasos de cada piloto y Laboratorio del algoritmo |
| **Visor 3D** | <https://not-narleeek.github.io/proyecto-grafos/web-conectividad/> | Relieve del DEM en 3D, recorrido del algoritmo y carta de restricciones aplicadas |

Recorrido en dos minutos (Red Austral):

1. «Explorar el mapa con las simulaciones», en la portada.
2. Clic en un piloto del atlas y «Ver simulación de la zona». Los marcadores de Yumbel y
   Biobío quedan superpuestos en la vista general: acerque el zoom para separarlos, o
   empiece por Metropolitana.
3. «Iniciar visualización» reproduce cuatro pasos: localidades, candidatas, cobertura con
   línea de vista y solución exacta conectada. «Restricciones» despliega la carta de lo
   aplicado en esa corrida.
4. Desde la portada, «El algoritmo» abre el Laboratorio: el motor ESU paso a paso sobre una
   instancia sintética.

En el visor 3D, «Iniciar simulación» recorre las mismas fases sobre el relieve y
«Restricciones» ilumina en el mapa la fila que se toca.

### Confirmar que el sitio corresponde a este código fuente

1. Al pie de la portada de ambas aplicaciones: «Código fuente:
   github.com/CarlosGebard/proyecto-grafos · commit `xxxxxxx` · compilado el …». Los mismos
   datos están en <https://not-narleeek.github.io/proyecto-grafos/version.json>
   (`commit`, `built_at`, `run_url`).
2. Ese commit es el que indica `REVISION.txt`. Su árbol público se abre en
   `https://github.com/CarlosGebard/proyecto-grafos/commit/<commit>`.
3. `codigo/` es ese árbol, salvo los archivos enumerados en `REVISION.txt`.
   `scripts/package-delivery.py` lo comprueba blob por blob al armar el paquete.
4. La publicación es un flujo público de GitHub Actions —`.github/workflows/publicar.yml`
   de este repositorio— que descarga ese commit y ejecuta `scripts/build-site.sh`, el mismo
   script que arma el sitio en local. Cada ejecución queda registrada en
   <https://github.com/not-narleeek/proyecto-grafos/actions>.

El sitio sigue la rama `main`. Si el pie indica un commit posterior al de `REVISION.txt`,
el sitio se republicó después de armar esta entrega; el código entregado es el del commit
que consta en ese archivo.

## Usar el software en local

### Sitio web

```bash
scripts/build-site.sh                     # ensambla site/ (instala web/ si falta)
python3 -m http.server 8000 -d site
```

Abrir <http://localhost:8000/> (Red Austral) y <http://localhost:8000/web-conectividad/>
(visor 3D). Para desarrollar la app (Next.js 16, Node.js 22 o posterior):

```bash
cd web
npm install
npm run dev
```

Abrir <http://localhost:3000>. El visor 3D no tiene paso de build; servido desde
`simulacion/`, lee las corridas versionadas de `outputs/`:

```bash
cd simulacion
python3 -m http.server 8000
```

Abrir <http://localhost:8000/web-conectividad/>.

### Ejecutar una simulación

Requiere Python 3.12 o posterior, [`uv`](https://docs.astral.sh/uv/), el compresor de
7-Zip en el PATH (`7z` o `7zz`: paquete `7zip` en Arch, `p7zip-full` en Ubuntu 24.04 y
Debian 12) y el archivo de población `simulacion/data/SHP.rar` (ver «Datos»).

```bash
cd simulacion
uv sync --locked
```

Las corridas de los tres pilotos del informe, sin red: reutilizan el corte DEM y la
instantánea de agua versionados. `--output` siempre a un directorio nuevo.

```bash
uv run python -m src.pipeline --config configs/biobio.toml --output outputs/biobio-nuevo --dem outputs/biobio/dem.tif --water-file outputs/biobio/water.geojson
uv run python -m src.pipeline --config configs/metropolitana.toml --output outputs/metropolitana-nuevo --dem outputs/metropolitana/dem.tif --water-file outputs/metropolitana/water.geojson
uv run python -m src.pipeline --config configs/yumbel-50km-prc.toml --output outputs/yumbel-nuevo --dem outputs/yumbel-criterio/dem.tif --water-file outputs/yumbel-criterio/water.geojson
```

`metrics.json → results` trae el resultado (`algorithm: exact_connected`); `map.png`, el
mapa; `manifest.json`, los parámetros y la auditoría. Resultados esperados, iguales a los
del informe:

| Piloto | Población cubierta | Evaluaciones del motor |
| --- | --- | --- |
| Biobío | 3.752 de 5.234 (71,69 %) | 470.845 |
| Metropolitana | 26.136 de 28.337 (92,23 %) | 278.087 |
| Yumbel (50 km, clases de potencia y umbral) | 9.399 de 30.923 (30,39 %) | 26.610 |

Para otra área u otros parámetros: `uv run python -m src.pipeline --help` y el
[runbook del pipeline](https://github.com/CarlosGebard/proyecto-grafos/blob/main/simulacion/docs/runbooks/pipeline.md).

### Comprobar el código

```bash
cd simulacion
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

## Datos

- `simulacion/data/SHP.rar` (localidades y población de SUBDERE, 110 MB) es un objeto de
  Git LFS: no va en este paquete. Se obtiene con `git lfs install` antes de clonar, desde
  la URL anotada en `REVISION.txt`, o con `--download-population`.
- El DEM ALOS PALSAR de Biobío no está en el repositorio. Sin él, los pilotos de Biobío y
  Yumbel usan el corte versionado con `--dem` (como arriba) o `--dem-source copernicus`,
  que cambia el relieve y, con él, las cifras.

## Estructura del repositorio

```text
simulacion/
  src/, tests/, configs/   pipeline, pruebas y configuraciones de los pilotos
  web-conectividad/        visor 3D estático (three.js vendido, sin build)
  outputs/                 corridas versionadas de los tres pilotos
  docs/                    ADRs, runbook y documento explicativo
web/                       app Next.js «Red Austral»
prc-mapas/                 GeoJSON de los Planes Reguladores Comunales
docs/                      propuesta, paper ITCS y especificación del algoritmo
informe/                   fuentes del informe y PDF de entrega
scripts/                   build-site.sh (sitio estático) y package-delivery.py (entrega)
.github/workflows/         publicar.yml: publicación en GitHub Pages
```

La publicación web se razona en el
[ADR 0019](https://github.com/CarlosGebard/proyecto-grafos/blob/main/simulacion/docs/adr/0019-publicacion-github-pages.md).

## Volver a armar esta entrega

Con el sitio publicado desde el commit que se quiere entregar, desde la raíz del
repositorio:

```bash
python3 scripts/package-delivery.py          # dist/entrega-final-<commit>.zip
```
