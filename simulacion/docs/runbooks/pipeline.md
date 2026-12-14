# Ejecutar el pipeline geoespacial V1

## Preparación

Desde la raíz, ejecutar `uv sync --locked`. Python 3.12 o posterior. Se usa `7z` sólo para extraer los RAR ya presentes; también se aceptan fuentes extraídas, sin ese ejecutable. `uv.lock` fija las versiones probadas.

Los originales se preservan. Los archivos preparados se guardan en
`data/prepared/`. Los tres presets activos usan el Censo 2024 del INE. La
primera ejecución descarga las etiquetas nacionales y sólo los rangos PMTiles
que cruzan la ventana; después reutiliza `data/downloads/censo2024/`. La fuente
SUBDERE/Censo 2017 se conserva como compatibilidad histórica mediante
`population_source = "subdere_2017"`. Las descargas se escriben primero en
`.part` y se renombran al terminar.

## Fuentes

- [INE, resultados del Censo 2024](https://censo2024.ine.gob.cl/resultados/):
  capa oficial `Zonas_Localidades_CPV24` del Visualizador Geográfico. Se usan
  sólo unidades `TIPO_LOC = LOCALIDAD`, `GEOM_ID` como identificador y `n_per`
  como población. El punto de etiqueta oficial debe caer dentro de la ventana;
  los fragmentos MVT se disuelven por `GEOM_ID` y se recortan al área. URL,
  ETag, fecha, teselas, huellas y exclusiones quedan en `manifest.json`.
- [SUBDERE, estudio 2021 basado en Censo 2017](https://proactiva.subdere.gov.cl/handle/123456789/523): fuente heredada para reproducir corridas históricas. El SHP usa `ID`, `HABITANTES` y `-99` como población no computada.
- ALOS PALSAR / CIREN-IDE Chile: el archivo local `DEM Alos Palsar Región del Biobío.rar` contiene `Biobio/REGION_BIOBIO.jp2`, EPSG:32718, píxel 12,5 m y NoData 0. Se recorta y convierte a GeoTIFF; no se carga el raster regional completo en memoria. Se conserva la etiqueta del proveedor; el espaciamiento de píxel no garantiza una precisión vertical equivalente.
- [Ficha ALOS Metropolitana](https://geoportal.cl/geoportal/catalog/35439/DEM%20Alos%20Palsar%20Regi%C3%B3n%20Metropolitana): si se obtiene ese recurso, extraer el raster y proporcionarlo con `--dem`. Esta V1 automatiza el ALOS local, no las descargas regionales del Geoportal.
- [Copernicus GLO-30 público en AWS](https://registry.opendata.aws/copernicus-dem/): alternativa automatizada explícita, tiles GeoTIFF de la distribución 2021. Es un modelo de superficie (puede incluir infraestructura y vegetación). Consultar las condiciones y atribución enlazadas por el proveedor al redistribuir datos derivados. La primera descarga necesita red; luego se reutiliza `data/downloads/copernicus/`.
- SRTM se puede suministrar como raster local con `--dem`; no se necesita para el piloto disponible.

## Comandos

Piloto Censo 2024 (la primera preparación requiere red):

```bash
uv run python -m src.pipeline --config configs/biobio.toml --output outputs/biobio-nuevo
```

Metropolitana con Copernicus:

```bash
uv run python -m src.pipeline --region metropolitana --dem-source copernicus --k 5 --max-distance 30000 --output outputs/rm-nuevo
```

Bbox arbitrario en orden oeste, sur, este, norte; coordenadas WGS84:

```bash
uv run python -m src.pipeline --bbox -72.65 -37.30 -72.45 -37.10 --k 3 --output outputs/bbox-nuevo
```

Área poligonal y fuentes propias (rutas de ejemplo que deben existir):

```bash
uv run python -m src.pipeline --polygon mi-area.geojson --population localidades.gdb --layer LCA_2021 --id-field ID --population-field HABITANTES --dem mi-dem.tif --output outputs/poligono-nuevo
```

El archivo de área debe declarar CRS y contener polígonos válidos. Se estima UTM local; grilla, distancias y perfiles usan metros. `--bbox` y `--polygon` son excluyentes. Los presets regionales son ventanas experimentales de unos 20 km por lado. Para procesar límites administrativos propios, pasarlos por `--polygon` y respetar los límites de recursos.

Cuadrado métrico de 50 km con criterio de candidatos, PRC y clases de potencia:

```bash
uv run python -m src.pipeline --config configs/yumbel-50km-prc.toml
```

`center = [longitud, latitud]` y `study_size_m` crean el cuadrado en UTM, por lo que un valor de `50000` mide exactamente 50 km por lado. `prc_directory` apunta a GeoJSON municipales. En modo `screening` se excluyen sólo agua, áreas verdes, drenajes e inundación/riesgo reconocibles; las zonas restantes se marcan `unknown`. El modo `strict` excluye también las zonas sin regla explícita y requiere una matriz normativa aprobada de zonas permitidas.

Establecimientos sensibles (`sensitive_directory`, OGUC 116 bis E / Ley 20.599): si se declara la capa, se excluye cada establecimiento (educacional, salas cuna, hospital, hogar de ancianos) y su entorno de `max(4 × antenna_height_m, 50)` metros. Sin capa declarada, la auditoría del manifiesto registra la restricción como limitación de datos; su ausencia nunca se interpreta como permiso.

Restricción de agua ([ADR 0018](../adr/0018-restriccion-agua.md)): por defecto el pipeline excluye cada candidato dentro de un polígono `natural = water` de OpenStreetMap (`exclude_water`). Sin `water_file`, la capa se consulta a Overpass — lenta para ventanas grandes, minutos en la primera consulta de relaciones —; con `--water-file` se reutiliza una instantánea GeoJSON (la capa `water_a` del extracto Geofabrik de Chile es equivalente) para corridas reproducibles sin red. El polígono efectivo queda en `water.geojson`, los excluidos entran a `candidate_rejections.geojson` (reason `agua`) y el audit vive en `manifest.json → water_constraints`. Sobre agua no se instala una antena: una localidad ancla sobre una lámina sigue siendo demanda y deja de ser sitio. `--no-exclude-water` desactiva el filtro y queda registrado en el manifiesto.

## Configuración

La CLI prevalece sobre los valores TOML. Rutas relativas a la raíz desde la que se ejecuta el comando. Consultar `uv run python -m src.pipeline --help`.

| TOML | CLI | Valor predeterminado |
| --- | --- | ---: |
| `max_distance_m` | `--max-distance` | 30000 |
| `antenna_height_m` | `--antenna-height` | 30 |
| `receiver_height_m` | `--receiver-height` | 1.5 |
| `max_slope_deg` | `--max-slope-deg` | 30 |
| `highsite_window_m` | `--highsite-window` | 1000 |
| `candidate_separation_m` | `--candidate-separation` | 1000 |
| `sample_step_m` | `--sample-step` | medio píxel DEM |
| `dem_resolution_m` | `--dem-resolution` | resolución local si coincide el CRS; 30 m al reproyectar otro CRS |
| `max_evaluations` | `--max-evaluations` | 100000 |
| `gateways` | `--gateways ID...` | — |
| `min_population` | `--min-population` | — |
| `antenna_class` (tablas `[[antenna_class]]`) | sólo TOML | — |
| `max_candidates` | `--max-candidates` | 10000 |
| `max_pairs` | `--max-pairs` | 2000000 |
| `max_dem_pixels` | `--max-dem-pixels` | 10000000 |
| `center` + `study_size_m` | `--center LON LAT` + `--study-size-m` | — |
| `prc_directory` | `--prc-directory` | — |
| `prc_mode` | `--prc-mode` | `screening` |
| `sensitive_directory` | `--sensitive-directory` | — |
| `exclude_water` | `--no-exclude-water` | `true` |
| `water_file` | `--water-file` | — |
| `dem_label` (etiqueta del manifiesto con `dem`) | `--dem-label` | `user_provided` |
| `population_source` | `--population-source` | `subdere_2017`; presets: `ine_censo_2024` |

El paso LOS no puede exceder medio píxel DEM. Alterar la resolución modifica el modelo y puede cambiar aristas. La generación por criterio (ADR 0007) crea anclas en las localidades, intersecciones Murray–Tong de circunferencias de radio ρ y sitios altos del DEM; luego filtra por polígono, NoData y pendiente, aplica el filtro de proximidad (`candidate_separation_m`, evita duplicados de un mismo clúster; en ventanas amplias escalar como √(área/n)) y recién entonces aplica el tope `max_candidates` priorizando población alcanzable a distancia; tras la generación se aplican agua (ADR 0018), PRC y establecimientos sensibles. El pipeline calcula cobertura y conectividad entre candidatos; un enlace entre antenas usa `antenna_height_m` en ambos extremos y el mínimo de los radios efectivos (`min(ρu, ρv)`, ADR 0006). La solución exacta es obligatoria: si el motor ESU supera `max_evaluations`, la ejecución termina con error y solicita reducir el área o el conjunto de candidatos. Las descargas Copernicus están limitadas a cuatro tiles por estudio.

Las clases de potencia (`[[antenna_class]]` con `name`, `radius_m`, `count`) asignan radios efectivos por candidato en orden determinista (ids ordenados, clases en orden de declaración); los excedentes usan `max_distance_m`. `gateways` exige que la red seleccionada contenga un punto de acceso; `min_population` agrega la variante de decisión (mínimo `m ≤ k` antenas para cubrir `t` habitantes, o certificado de inalcanzabilidad). El reporte incluye el baseline goloso (`greedy_connected`) para el contraste rápido-vs-óptimo.

## Resultados

| Archivo | Contenido |
| --- | --- |
| `graph.json` | Cobertura por candidato y población por localidad; IDs como texto |
| `connectivity.json` | Enlaces LOS no dirigidos entre candidatos; IDs como texto |
| `terrain.json` | DEM reducido, límites WGS84 y elevaciones para el visor web 3D |
| `roads.geojson` | Caminos OpenStreetMap, si se usa `--osm-roads <chile.gpkg>` o `--download-osm-roads` |
| `constraints.geojson` | Polígonos PRC clasificados, sólo si se usa `prc_directory` |
| `water.geojson` | Polígonos de agua efectivos (OSM `natural = water`), sólo si `exclude_water` |
| `excluded_candidates.geojson` | Candidatos retirados por el filtro PRC, si existen |
| `metrics.json` | Resultados libre, conectado y goloso, k, tamaños, población total/cubierta, porcentaje, tiempo, evaluaciones, seleccionadas y cubiertas; decisión de umbral si se configura `min_population` |
| `manifest.json` | Parámetros efectivos, bbox, CRS, resolución, versiones, hashes SHA-256 de insumos, exclusiones y tiempos por fase |
| `dem.tif` | Recorte reproyectado, float32, NoData NaN |
| `demand.geojson` | Geometrías originales completas, peso y cobertura exacta |
| `demand_points.geojson` | Puntos interiores usados en LOS |
| `candidates.geojson` | Todos los candidatos válidos, elevación, radio efectivo `radius_m` (clase de potencia; sin clases, `max_distance_m`) y selección exacta |
| `study_area.geojson` | Área efectiva en WGS84 |
| `map.png` | Intensidad poblacional, cobertura y antenas de la solución exacta |

Porcentaje = población única cubierta / población conocida de las localidades incluidas × 100. La población desconocida se excluye y queda auditada; la demanda con terreno desconocido permanece en el total como no cubierta. La brecha es fracción, no puntos porcentuales. El tiempo de algoritmo no incluye GIS; los tiempos completos están en el manifiesto.

El mapa representa la solución libre y cobertura en puntos interiores, no cobertura uniforme comprobada en cada polígono. Para revisar ambas soluciones, usar sus IDs de `metrics.json` con `candidates.geojson`, `demand.geojson` y `connectivity.json`.

## Validación y recuperación

```bash
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

Los tests usan datos controlados en directorios temporales; nunca sustituyen las fuentes reales del piloto. Cubren pesos únicos, comparación exacta con un oráculo independiente, límites, criterio de candidatos (anclas, intersecciones, sitios altos, pendiente, tope), CRS, lomas, alturas, NoData, recorte, carga poblacional y exportación end-to-end.

La salida PRC es una herramienta de *screening* territorial. No equivale a permiso municipal ni a una autorización sectorial de telecomunicaciones; conservar `manifest.json`, `constraints.geojson` y la configuración usada para revisar cada decisión.

Para repetir una ejecución, elegir un `--output` nuevo: no se sobrescriben resultados existentes. Una ejecución fallida puede dejar un DEM o archivos parciales en la salida; sólo se considera completa si termina con código 0 y existe `manifest.json`. Revisar el error y repetir en otra salida. Los errores de descarga requieren restablecer conectividad o suministrar archivos locales. Si una fuente cacheada está corrupta, moverla a una copia de respaldo antes de descargar de nuevo.

No hay servicios, base de datos ni infraestructura a desplegar.

## Artefactos del atlas MapLibre

Las capas web son derivadas y aditivas: leen una corrida completa, nunca
ejecutan ESU ni sustituyen `graph.json`, `connectivity.json` o `metrics.json`.
Requieren `gdal_viewshed` en `PATH`; `uv sync --locked` instala Pyogrio y el
resto de dependencias Python. Desde `simulacion/`:

```bash
# Capas deterministas y sincronización a web/public/.
uv run python -m src.visualization.web_layers --pilot all

# Viewsheds de todas las candidatas y subconjunto interactivo de k=5.
uv run python -m src.visualization.web_layers --pilot all --viewsheds

# GHS-POP 100 m, usando el TIFF R14_C12 verificado localmente.
uv run python -m src.visualization.web_layers --pilot all \
  --ghs data/downloads/ghs/GHS_POP_E2020_GLOBE_R2023A_54009_100_V1_0_R14_C12.tif

# Open Buildings v3; descarga/cachea la tesela S2 967 y escribe PMTiles.
uv run python -m src.visualization.web_layers --pilot all --buildings
```

El índice oficial de edificios queda en
`data/downloads/open_buildings/tiles.geojson` y la tesela comprimida en el
mismo directorio, ambos ignorados por Git. Se aceptan sólo huellas con
`confidence >= 0.70`; se recortan a la ventana, se unen por centroide a las
localidades y a los viewsheds seleccionados, y se publican bajo CC BY 4.0.
La altura 3D se infiere del área de la huella y no representa altura medida.

Cada piloto produce `outputs/<piloto>/viz/viz-manifest.json`, con hashes,
parámetros y procedencia, y registra esa ruta en `manifest.json →
visualization`. La copia web equivalente vive en
`web/public/data/pilots/<piloto>/viz/`. `viewsheds_individual.geojson` contiene
una entidad por candidata válida; `viewsheds_solution_individual.geojson`
mantiene sólo k=5 para carga interactiva. Los bordes se simplifican a 60 m y
se eliminan fragmentos inferiores a cuatro píxeles DEM para evitar GeoJSON
inmanejable, sin alterar la máscara raster calculada ni el solver.

Para regenerar sólo las cinco superficies finales durante desarrollo se puede
usar `--selected-only`. Antes de publicar, repetir sin ese flag y comprobar:

```bash
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
cd ../web && npm run build
```
