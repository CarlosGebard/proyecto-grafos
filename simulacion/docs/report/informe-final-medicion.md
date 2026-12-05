# Mediciones del informe final (05-12-2026)

Tres scripts sobre los artefactos versionados de los pilotos
(`outputs/{biobio,metropolitana,yumbel-criterio}`) y un cuarto que dibuja las
figuras. Ninguno toca el motor ni los datos: leen `graph.json`,
`connectivity.json`, `candidates.geojson`, `demand.geojson`, `demand_points.geojson`,
`manifest.json` y `metrics.json`, y escriben su JSON en el directorio del piloto.
Insumo de las secciones 5 (grafo), 6.1 (ubicación de la población) y 7.5
(tiempos) del informe final; la tabla número → fuente está en
`informe/trazabilidad-defensa.md`.

| Script | Qué mide | Escribe |
| --- | --- | --- |
| `estructura_grafos.py` | Estructura de `G_conn` y `G_cov`, población por estado, techo, aporte de cada antena, distancia a la candidata más cercana y óptimo por número de antenas | `estructura.json` |
| `tiempos_motor.py` | Tiempo del motor exacto conectado, de la enumeración completa y del goloso, repetidos sobre los grafos publicados | `tiempos.json` |
| `ubicacion_poblacion.py` | Tamaño de los polígonos de localidad, contraste con la malla GHS-POP y sensibilidad del óptimo a la ubicación de la población | `ubicacion.json` |
| `figuras_informe.py` | Figuras `grafos_enlaces` (nodos sobre una circunferencia), `ubicacion_poblacion` (mapa de ejemplo de Biobío y curvas de distancia) y `resultados` (barras por estado y curva por número de antenas); cada figura con un solo mensaje y sin texto sobre los datos | `informe/figuras/` |

Uso, desde `simulacion/`:

```bash
uv run python docs/report/estructura_grafos.py outputs/biobio outputs/metropolitana outputs/yumbel-criterio
uv run python docs/report/tiempos_motor.py --repeticiones 7 outputs/biobio outputs/metropolitana outputs/yumbel-criterio
uv run python docs/report/ubicacion_poblacion.py outputs/biobio outputs/metropolitana outputs/yumbel-criterio
uv run python docs/report/figuras_informe.py
```

## Estructura de los grafos (`estructura.json`)

Determinista: depende sólo de artefactos versionados.

| Métrica (k = 5) | Biobío | Metropolitana | Yumbel |
| --- | ---: | ---: | ---: |
| `G_conn`: candidatos / aristas | 40 / 504 | 35 / 424 | 25 / 125 |
| Densidad | 0,646 | 0,713 | 0,417 |
| Grado mínimo / mediano / máximo | 5 / 29 / 36 | 1 / 27 / 31 | 4 / 10 / 16 |
| Triángulos / agrupamiento medio | 3.872 / 0,859 | 3.136 / 0,891 | 257 / 0,639 |
| Transitividad / degeneración | 0,846 / 23 | 0,864 / 22 | 0,595 / 7 |
| Enlace medio / máximo (km) | 6,35 / 18,90 | 6,18 / 17,86 | 8,34 / 22,91 |
| Pares de candidatos en radio / con LOS | 780 / 504 (64,6 %) | 595 / 424 (71,3 %) | 173 / 125 (72,3 %) |
| Extensión de los candidatos en el territorio (ancho × alto, km) | 4,9 × 21,2 | 4,7 × 21,7 | 20,4 × 18,0 |
| `G_cov`: localidades / aristas | 82 / 556 | 310 / 4.715 | 435 / 409 |
| Densidad | 0,170 | 0,435 | 0,038 |
| Localidades cubiertas por antena (mín. / mediana / máx.) | 1 / 14 / 33 | 2 / 121 / 269 | 4 / 11 / 79 |
| Mejor antena sola (hab) | 2.169 | 24.478 | 5.765 |
| Localidades fuera del radio de toda candidata | 0 | 0 | 0 |
| Localidades sin LOS desde toda candidata | 16 | 19 | 290 |
| Población sin alcance (hab) | 1.408 | 2.187 | 19.702 |
| Techo (total − sin alcance) | 3.826 (73,10 %) | 26.150 (92,28 %) | 11.221 (36,29 %) |
| Óptimo conectado | 3.752 (71,69 %) | 26.136 (92,23 %) | 9.399 (30,39 %) |
| Fracción del techo alcanzada | 98,07 % | 99,95 % | 83,76 % |
| Distancia mediana a la candidata más cercana: localidades cubiertas (km) | 1,2 | 3,5 | 3,3 |
| ídem: alcanzables no cubiertas (km) | 2,4 | 0,0 | 2,7 |
| ídem: sin alcance (km) | 9,6 | 8,3 | 11,1 |

Óptimo por número de antenas `m` (habitantes cubiertos):

| m | Biobío | Metropolitana | Yumbel |
| --- | ---: | ---: | ---: |
| 1 | 2.169 | 24.478 | 5.765 |
| 2 | 2.987 | 25.801 | 7.277 |
| 3 | 3.434 | 26.068 | 8.203 |
| 4 | 3.626 | 26.120 | 8.900 |
| 5 | 3.752 | 26.136 | 9.399 |

Lectura: `G_conn` es denso en los tres pilotos (un componente, agrupamiento
0,64–0,89), así que la conectividad casi no restringe; `G_cov` es disperso donde
el relieve es accidentado, porque el receptor está a 1,5 m del suelo: sólo el
17,0 %, 43,5 % y 8,2 % de los pares candidato–localidad dentro del radio
conservan la línea de vista. Ninguna localidad queda fuera del radio de todas
las candidatas: las "sin alcance" están bloqueadas por el relieve.

## Tiempos del motor (`tiempos.json`)

Medición del 05-12-2026 en Intel Core i5-10210U (8 hilos), Python 3.12.16,
mediana de 7 repeticiones tras una de calentamiento. Cada repetición se
contrastó con `metrics.json` (mismo valor objetivo y mismo número de
evaluaciones). Los tiempos dependen del equipo: comparar sólo dentro de una
misma ejecución.

| Algoritmo | Biobío | Metropolitana | Yumbel |
| --- | ---: | ---: | ---: |
| Exacto conectado (ESU) | 3,38 s | 9,91 s | 0,155 s |
| Enumeración completa (variante libre) | 6,24 s | 15,79 s | 0,505 s |
| Goloso conectado | 8,1 ms | 39,8 ms | 3,5 ms |
| Evaluaciones (conectado / libre / goloso) | 470.845 / 760.098 / 5.322 | 278.087 / 384.167 / 4.097 | 26.610 / 68.405 / 1.570 |
| µs por evaluación (conectado) | 7,19 | 35,64 | 5,84 |
| Registrado en la corrida versionada (conectado) | 3,58 s | 8,03 s | 0,160 s |
| Corrida completa del pipeline (manifiesto) | 19,5 s | 36,9 s | 56,2 s |

Etapas registradas por el manifiesto de cada corrida (s):

| Etapa | Biobío | Metropolitana | Yumbel |
| --- | ---: | ---: | ---: |
| Población | 3,05 | 1,62 | 1,92 |
| DEM | 0,15 | 7,38 | 0,37 |
| Restricción de agua | 0,25 | 0,20 | 0,68 |
| Candidatos (tras el agua) | 0,25 | 0,21 | 2,57 |
| Grafo de cobertura (LOS) | 0,42 | 1,01 | 0,75 |
| Grafo de enlaces | 0,11 | 0,06 | 0,03 |
| Mapa | 2,33 | 2,52 | 6,51 |
| Terreno 3D | 0,08 | 0,07 | 0,15 |

Ojo: `timings_seconds.candidates` del manifiesto excluye la generación de
candidatos (el cronómetro se reinicia al aplicar la restricción de agua) e
incluye el PRC cuando se declara. La diferencia entre el total y la suma de
etapas más algoritmos es, sobre todo en Yumbel, generación de candidatos sin
registrar. La corrida versionada de Metropolitana usó Python 3.14.8; las otras
dos, 3.12.16.

## Ubicación de la población (`ubicacion.json`)

El modelo evalúa cada localidad en un punto interior de su polígono
(`representative_point`). El script mide el área de los polígonos, los contrasta
con la malla GHS-POP R2023A (edición 2020, 100 m; JRC, Comisión Europea) y
repite la corrida moviendo cada punto al centro de gravedad de la malla dentro
de su polígono. Antes de mover nada, recalcula la cobertura con los puntos
originales y exige que sea idéntica a la de `graph.json`.

La malla se descarga de
`jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_POP_GLOBE_R2023A/GHS_POP_E2020_GLOBE_R2023A_54009_100/V1-0/tiles/`
(tile `R14_C12`, 9,9 MB comprimido, sha256
`225a2f6f14865b6982145d1adea1f80a3a87cf8df7cc8a567c2496d76676a665`) y se guarda
en `simulacion/data/downloads/ghs/` (no versionada).

| Métrica | Biobío | Metropolitana | Yumbel |
| --- | ---: | ---: | ---: |
| Área del polígono: mediana / p90 / máx. (km²) | 3,02 / 14,30 / 22,0 | 0,54 / 2,67 / 27,7 | 3,60 / 14,14 / 98,2 |
| Población en localidades de más de 1 km² | 86,7 % | 43,8 % | 85,3 % |
| Población en localidades de más de 5 km² | 31,1 % | 10,3 % | 46,7 % |
| Localidades con población en la malla | 82 | 310 | 432 |
| Distancia punto → centro de gravedad: mediana | 414 m | 179 m | 427 m |
| ídem p90 / máximo | 1.563 / 3.094 m | 737 / 4.725 m | 1.290 / 4.762 m |
| Localidades a más de 500 m / más de 1 km | 37 / 16 | 50 / 22 | 180 / 83 |
| Población de la malla a ≤ 500 m del punto | 32,9 % | 59,0 % | 28,0 % |
| Población de la malla a ≤ 1 km del punto | 63,9 % | 81,6 % | 56,0 % |
| Población de la malla dentro de localidades / SUBDERE | 5.962 / 5.234 (1,14) | 64.715 / 28.337 (2,28) | 47.129 / 30.923 (1,52) |
| Cobertura del óptimo, punto original | 71,69 % | 92,23 % | 30,39 % |
| Cobertura del óptimo, punto en la malla | 78,07 % | 92,23 % | 34,33 % |
| Antenas en común | 2 de 5 | 3 de 5 | 3 de 5 |
| Aristas de `G_cov` (original → malla) | 556 → 574 | 4.715 → 4.368 | 409 → 422 |
| Puntos movidos sin dato de DEM (hab) | 1 (7) | 2 (109) | 7 (837) |

Lectura: en Metropolitana (polígonos pequeños, valle plano) el punto representa
bien a la población y el óptimo no cambia. En Biobío y Yumbel el punto queda a
más de 1 km del centro de gravedad en 16 y 83 localidades, y al moverlo la
cobertura sube 6,4 y 3,9 puntos porcentuales con dos o tres de los cinco sitios
distintos. GHS-POP es un modelo (reparte censos según superficie construida), no
un catastro: sirve para mostrar la sensibilidad, no como verdad de terreno.
