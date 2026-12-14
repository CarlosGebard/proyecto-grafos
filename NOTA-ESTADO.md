# Estado del proyecto

Última verificación: 13 de diciembre de 2026.

## Fase actual

Motor exacto conectado en `main` (cutover de la fuerza bruta), revisado y verificado el 01-12-2026 por fuerza bruta independiente. Pilotos revalidados. Informe final reescrito el 05-12-2026 con el feedback de los profesores; queda pendiente del equipo contrastar su estructura con los proyectos pasados del drive y concertar la primera reunión con la Seremi. Publicación web y paquete de entrega listos (04-12-2026); tras versionar el informe nuevo, volver a publicar el sitio y armar de nuevo el paquete para que lleven el PDF actualizado.

## Resuelto

- **Migración de demanda al Censo 2024 (ADR 0021, 13-12-2026):** los tres
  presets leen la capa oficial INE `Zonas_Localidades_CPV24`, filtran
  `TIPO_LOC = LOCALIDAD`, usan `GEOM_ID` y `n_per`, y registran ETag, URL,
  teselas y huellas en el manifiesto. Las corridas activas son: Biobío 4.156 de
  6.633 (62,66 %), Metropolitana 28.736 de 30.902 (92,99 %) y Yumbel 11.025 de
  36.481 (30,22 %). ESU, LOS y conectividad no cambiaron; cambiaron las
  unidades y pesos de demanda. Las cifras Censo 2017 quedan como línea base
  histórica en Git y en las comparaciones que las declaran explícitamente.
- **Claridad del atlas MapLibre:** relieve y contornos atenuados, densidad 100 m
  optativa por defecto, límites de localidad neutrales, cobertura LOS menos
  opaca y antenas seleccionadas con icono de torre accesible. Las cartas y el
  panel identifican Censo 2024 y consumen las métricas regeneradas.

- Grafo: candidatos ↔ localidades.
- Arista: distancia válida + LOS sobre relieve.
- Conectividad/LOS entre antenas: grafo `G_conn` ya construido por `src/geo/coverage.py:compute_connectivity` (enlace usa `min(ρu, ρv)` con radios por clase de potencia).
- Objetivo: hasta `k` antenas, máxima población única cubierta (unión incremental, no suma por antena).
- Solución exacta: enumeración ESU de subconjuntos conexos (`src/algorithms/connected.py`), con cota, desempate lexicográfico, gateway opcional y umbral `t`; baseline goloso para contraste. Fuerza bruta eliminada; ver [ADR 0006](simulacion/docs/adr/0006-motor-esu-gateway-potencia-umbral.md).
- Revisión del algoritmo (01-12-2026): el motor coincide con ESU (Wernicke 2006) y con el régimen `n·Δ^O(k)` del paper ITCS (§1.3). Verificado con fuerza bruta independiente sobre los tres pilotos versionados (misma `f`, mismo `S`, mismo conteo de conexos: 470.845 / 278.087 / 26.610) y de forma exhaustiva en los 32.768 grafos de 6 vértices (k = 5, con y sin gateway: conteo, óptimo y desempate). En los tres pilotos el óptimo libre, el conectado y el goloso coinciden: la conectividad nunca acota en estas instancias.
- Roles en el pipeline: `exact_connected` (ESU) es la solución; `exact` (variante libre = fuerza bruta) y `greedy_connected` son referencias de costo y de calidad. Desde el 01-12-2026 la variante libre es opcional (`free_variant`, `--free-variant`, apagada por defecto): las corridas nuevas traen dos entradas en `metrics.json` y `exact = {status: skipped, combinations_le_k: ...}`; los `metrics.json` versionados de los pilotos tienen las tres entradas y siguen siendo válidos.
- Candidatos por criterio (ADR 0007): anclas en localidades + intersecciones Murray–Tong + sitios altos del DEM; filtros de pendiente, proximidad y establecimientos sensibles (OGUC 116 bis E / Ley 20.599). La retícula regular quedó eliminada.
- Pilotos con criterio (ADR 0007, `k=5`); los tres superan a la retícula: Biobío 85,35 % (4.467/5.234, +4,91 p.p.), Metropolitana 92,65 % (26.254/28.337, +4,01 p.p.), Yumbel con clases 39,01 % conectado (12.063/30.923, +10,07 p.p.; separación de 4 km ≈ √(área/n)).
- Presentación visual (rama `presentacion-web`, ADR 0008–0013): mapa PNG con tintas hipsométricas cross-blended + hillshade (`src/visualization/relief.py`, rampas de Patterson & Jenny 2011 en `palettes.py`) y coropletas de densidad (hab/km², cuantiles); visor web horizontal con relieve 3D ×2,5 — la exageración del hillshade, ADR 0013 — y torres de antena a escala real (30 m con la misma escala vertical; ADR 0012/0013; three.js vendido, sin build ni red), subdivisión pintada sobre la grilla del DEM (zonas sin superposición), recorrido del algoritmo con números reales, candidatas removidas en la solución y zoom con botones; **cobertura como rango nominal ρ(a) de antena** (anillo drapeado al relieve por candidata en el paso de cobertura; anillo + disco para las elegidas en la solución, sin domo; `candidates.geojson` exporta `radius_m`, ADR 0011 revisado en ADR 0012); `terrain.json` exporta la paleta para que PNG y 3D compartan tinta (grilla 320, compacta). Plan: [plan-visualizacion-relieve.md](simulacion/docs/plan-visualizacion-relieve.md).
- Corridas de verificación del 7 de noviembre de 2026 en `outputs/{metropolitana,biobio,yumbel-criterio}/` (versionadas en git): **Metropolitana reprodujo 26.254 hab (92,65 %) idéntico a ADR 0007** (mismo DEM Copernicus). Biobío (3.752 hab) y Yumbel (9.399 hab conectado, umbral t=5.000 con 1 antena) corrieron con `--dem-source copernicus` porque el RAR ALOS de Biobío no estaba disponible localmente: el óptimo cambia respecto a ADR 0007 por el cambio de fuente DEM, no por el motor.
- Corridas de verificación del 19 de noviembre de 2026 con la restricción de agua ([ADR 0018](simulacion/docs/adr/0018-restriccion-agua.md)), reemplazan a las del 7-11 en los mismos directorios versionados: **Metropolitana excluye 5 candidatas dentro de la Laguna de Aculeo y pasa a 26.136 hab (92,23 %, −0,42 p.p.)**; Biobío (3.752, 71,69 %) y Yumbel (9.399 conectado, 30,39 %) quedan idénticos: ningún candidato suyo caía en agua (el PRC de Yumbel ya cubría la hidrografía de sus comunas). La instancia DEM es la misma del 7-11: Metropolitana re-descargó Copernicus; Biobío y Yumbel reutilizaron el corte versionado con `--dem` + `--dem-label` (el RAR ALOS sigue sin copia local). La capa de agua se corrió como instantánea por ventana (`simulacion/data/downloads/osm-water/`, no versionada) vía `--water-file`: Overpass directo tarda minutos por las relaciones de ríos. El app Next.js filtra los candidatos excluidos del paquete y suma la fila «Sin antenas sobre agua» a su carta de restricciones.
- Labels DEM corregidos (01-12-2026): los manifiestos de Biobío/Yumbel etiquetaban el corte como «ALOS PALSAR» siendo Copernicus GLO-30 (audit del manifiesto: resolución fuente 30 m, y el label de Yumbel decía «Biobío»). Re-corrida ligera con el mismo corte versionado (`--dem outputs/<piloto>/dem.tif --dem-label "Copernicus DEM GLO-30 (corte versionado reutilizado, descarga 07-11-2026)"`) y la instantánea de agua re-extraída de `water.geojson` versionado: **resultados idénticos** (Biobío 3.752 / 71,69 %, Yumbel 9.399 / 30,39 %). `fase0.json` de la medición de régimen quedó versionado en los tres pilotos.
- Población afectada vs no afectada (rama `feat/poblacion-afectada`, [ADR 0014](simulacion/docs/adr/0014-poblacion-afectada-tres-estados.md)): cada localidad queda cubierta, alcanzable no cubierta o sin alcance (`coverage_status` en `metrics.py`; `metrics.json` y `demand.geojson` lo exportan). El PNG pasa a la solución conectada y marca el estado con borde, trama y punto; el visor atenúa las no cubiertas en el paso solución. En ninguno de los dos cambia el tono de la coropleta de densidad. Metropolitana: 26.136 cubiertos, 14 alcanzables, 2.187 sin alcance (corrida del 19-11 con la restricción de agua, ADR 0018).
- Carta de restricciones aplicadas en el visor ([ADR 0015](simulacion/docs/adr/0015-carta-restricciones-aplicadas.md)): carta lateral deslizante con una fila por restricción realmente aplicada — territoriales y de modelo — con parámetros vivos, conteos del audit y la equivalencia matemática de cada filtro (cadena C₀→Cₙ). Hover/focus (y clic para fijar) ilumina la restricción en el mapa: anillos d_sep, cruces de puntos descartados por pendiente/NoData/agua (`candidate_rejections.geojson`, artefacto de exportación del pipeline — Metropolitana 7 (5 agua + 2 pendiente), Yumbel 1.980; Biobío sin rechazos), cruces de candidatos excluidos, zonas PRC desglosadas, borde del área, rangos ρ(a), enlaces y solución. El PRC sólo se lista como aplicado si la corrida lo declaró.
- Presentación web en tres vistas ([ADR 0016](simulacion/docs/adr/0016-presentacion-landing-mapa-chile.md)): página de inicio (problema + solución con cifras nacionales verificadas y botón de entrada), mapa de Chile con las 827 localidades de los pilotos como puntos brillantes (contorno vendido de Natural Earth 1:50m + `assets/localities.json` generado desde los `demand_points.geojson`; sin librerías de mapas ni teselas) y **cartas de impacto social** por zona con investigación citada (Censo 2017, PLADECO/PMC municipales, Archivo Histórico de Concepción, CMN, SUBTEL, Fundación País Digital «Hogares Conectados 2026», prensa regional). El botón «Ver la simulación de la zona» cierra la carta, anima el `viewBox` del SVG hacia el territorio (~1,5 s) y abre el visor 3D con controles arriba a la izquierda (nombre, zoom, iniciar, reiniciar, restricciones) y leyenda abajo a la izquierda. Se retiraron las pestañas y el ejemplo didáctico SVG. Los totales de la portada y los chips de cada carta se leen en runtime de los `metrics.json` versionados: lo que se muestra coincide siempre con lo que carga el visor (Biobío 71,69 % y Yumbel 30,39 % son las corridas de noviembre con DEM Copernicus; Metropolitana 92,23 % con la restricción de agua de ADR 0018).
- Informe final (reescrito el 05-12-2026 con el feedback del 03-12): [fuente](informe/informe-final.tex) y [PDF](informe/entregables/informe-final.pdf) — autocontenido: usuario (Seremi de Transportes y Telecomunicaciones), problema con formulación como programa entero, supuestos y limitantes, objetivos en infinitivo con sus tareas, el grafo del problema, método (motivos primero, comparación con la fuerza bruta después), resultados comentados con tiempos de ejecución y comentarios finales; anexos con los cambios y las alternativas descartadas. Mediciones nuevas versionadas en cada piloto (`estructura.json`, `tiempos.json`, `ubicacion.json`); lectura en [informe-final-medicion.md](simulacion/docs/report/informe-final-medicion.md) e ítems del feedback en [comentarios-feedback-03-12.md](docs/comentarios-feedback-03-12.md). Sigue cubriendo la fase 3 (mapeo a PartialConRBDS, datos de fase 0, goloso-vs-exacto con razón 1,000).
- Publicación web y entrega (04-12-2026, [ADR 0019](simulacion/docs/adr/0019-publicacion-github-pages.md)): el sitio estático se publica en <https://not-narleeek.github.io/proyecto-grafos/> (Red Austral, la app Next.js exportada como estática) y <https://not-narleeek.github.io/proyecto-grafos/web-conectividad/> (visor 3D con las corridas versionadas). `scripts/build-site.sh` lo ensambla, `.github/workflows/publicar.yml` (flujo reutilizable, invocado desde `not-narleeek/proyecto-grafos`) lo publica desde `main`, y el pie de ambas aplicaciones muestra el commit compilado. `scripts/package-delivery.py` arma la carpeta comprimida de entrega (PDF + código + README + `REVISION.txt`) y exige que el sitio esté compilado desde el commit empaquetado. La app Next.js pasó de `output: "standalone"` a export estática (sin `npm start`).
- Pie de Red Austral (04-12-2026): la línea inferior se unificó con la del visor y los textos de maqueta («Cobertura del modelo: Ollagüe…», «Contenido resumido con fines ilustrativos») fueron reemplazados por las fuentes reales de la app y las tres ventanas piloto. Ambos pies revalidan `version.json` en cada carga (`cache: "no-cache"`), de modo que el commit mostrado sigue al publicado sin esperar la caché del navegador.

## Pilotos disponibles

| Piloto | Censo 2024 vigente (agua + DEM versionado, 13-12) | Retícula histórica (Censo 2017, ALOS, sin agua) |
| --- | --- | --- |
| Biobío | 5 ubicaciones cubren 4.156 de 6.633 habitantes (62,66 %); ESU 686.040 evaluaciones. | 5 ubicaciones cubren 4.210 de 5.234 habitantes (80,44 %); conectado 9.922 evaluaciones vs 21.700 combinaciones. |
| Metropolitana | 5 ubicaciones cubren 28.736 de 30.902 habitantes (92,99 %); ESU 359.282 evaluaciones. | 5 ubicaciones cubren 25.119 de 28.337 habitantes (88,64 %); conectado 4.394 evaluaciones vs 11.672 combinaciones. |
| Yumbel (criterio, clases + umbral) | 11.025 de 36.481 habitantes (30,22 %, t=5.000); ESU 14.494 evaluaciones. | - |

El motor reproduce el mismo óptimo que el goloso en los tres pilotos vigentes (razón 1,000); una fuerza bruta independiente reproduce esos mismos óptimos y conteos (01-12-2026). La medición de régimen (`fase0.json`) está versionada en los tres directorios. La comparación criterio-vs-retícula (+4,91/+4,01 p.p.) es controlada sólo dentro de la configuración ADR 0007 (mismo DEM ALOS, sin agua); en la vigente cambia además la instancia DEM (ver sección «Resuelto»).

Las corridas de regresión del cutover están en `simulacion/outputs/biobio-regresion-esu/` y `simulacion/outputs/metropolitana-regresion-esu/`; la corrida de validación con clases de potencia, gateway y umbral en `simulacion/outputs/yumbel-clases-2/` y `simulacion/outputs/yumbel-gateways/`.

## Pendiente

- Modelo radioeléctrico, permisos, costos y factibilidad real.
- Mejorar la representación de densidad poblacional: refinamiento dasimétrico declarado en [ADR 0009](simulacion/docs/adr/0009-densidad-coropletas-relieve-real.md), que requiere datos auxiliares de ocupación del suelo. (La parte de población afectada vs no afectada quedó hecha en [ADR 0014](simulacion/docs/adr/0014-poblacion-afectada-tres-estados.md).)
- Contrastar la estructura del informe final con `SSAP_FPS` y `TesisJavierGonzalez` (drive del curso; no están en el repositorio) y ajustar los subtítulos de «Comentarios finales» si difieren.
- Confirmar lo que el equipo quiere afirmar en «Comentarios finales» sobre el material producido con asistentes de IA.
- Primera reunión con la Seremi de Transportes y Telecomunicaciones: validar o corregir los supuestos U1 a U4 del informe.
- Repartir la población de cada localidad en varios puntos (limitante L1): es la mejora con más efecto sobre la cobertura medida.

## Límites declarados

- Los presets regionales son ventanas piloto, no regiones administrativas completas.
- El modelo representa cada localidad mediante un punto interior; no certifica cobertura radioeléctrica ni la factibilidad de instalación. Ver [documento explicativo](simulacion/docs/documento-explicativo.md).
- La ubicación de la población dentro de cada localidad no está validada: con el punto de demanda en el centro de gravedad de la malla GHS-POP, la cobertura óptima de Biobío y Yumbel cambia +6,4 y +3,9 p. p. y dos o tres de los cinco sitios (`informe/informe-final.tex`, §7.1 y limitante L1).
- Los pilotos no aplicaron el filtro de establecimientos sensibles (ninguno declaró la capa); sólo Yumbel aplicó el PRC, y sin clasificar ningún candidato.

## Para continuar

1. Ejecutar el piloto Biobío siguiendo el [README principal](README.md).
2. Consultar parámetros, datos y salidas en el [runbook](simulacion/docs/runbooks/pipeline.md).
3. Usar un directorio nuevo dentro de `simulacion/outputs/` para cada simulación.
4. Tras un cambio en `main`, volver a publicar el sitio (Actions de `not-narleeek/proyecto-grafos` → *Run workflow*) antes de armar la entrega con `python3 scripts/package-delivery.py`.
