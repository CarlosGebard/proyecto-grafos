# AGENTS.md — contexto para asistentes de IA

Archivo de orientación para cualquier IA (o persona) que trabaje en este repositorio. Contiene qué es el proyecto, en qué estado está, qué falta hacer y cómo abordarlo sin romper decisiones ya tomadas.

## 1. Qué es este proyecto

Proyecto universitario (Grafos y Algoritmos, prof. Karol Suchan): **optimización de cobertura territorial mediante grafos**. Herramienta de prefactibilidad para conectividad rural en Chile: dado un área, localidades con población (SUBDERE/Censo) y un DEM real (ALOS/Copernicus), selecciona hasta `k` sitios de antena maximizando la **población única cubierta**, con cobertura definida por distancia + línea de vista (LOS) sobre el relieve. Los Planes Reguladores Comunales (PRC) filtran candidatos como *screening territorial* — nunca como permiso de construcción.

Pilotos ya ejecutados: Biobío 4.210/5.234 hab (80,44 %), Metropolitana 25.119/28.337 hab (88,64 %), `k=5`. Evidencia en `simulacion/outputs/` — las tres corridas de verificación (`biobio`, `metropolitana`, `yumbel-criterio`) están versionadas en git; toda corrida nueva sigue ignorada.

## 2. Estado actual (noviembre 2026)

- **Motor exacto conectado implementado** (cutover completo, `exact.py` eliminado): `simulacion/src/algorithms/connected.py` con ESU + unión incremental + cota de prefijos + desempate lexicográfico, gateway, clases de potencia (`radius_m` por candidato, `min(ρu, ρv)` en enlaces), umbral `t` y baseline goloso. Pilotos reproducidos idénticos: Biobío 4.210 hab (80,44 %), Metropolitana 25.119 hab (88,64 %); ver ADR 0006.
- **Candidatos por criterio (ADR 0007)**: la retícula regular fue reemplazada por anclas en localidades + intersecciones Murray–Tong + sitios altos del DEM, con filtros de pendiente, proximidad y establecimientos sensibles (OGUC 116 bis E / Ley 20.599; sin capa declarada queda como limitación de datos, nunca como permiso). Pilotos re-corridos con `k=5`; los tres superan a la retícula: Biobío 85,35 % (4.467/5.234, +4,91), Metropolitana 92,65 % (26.254/28.337, +4,01), Yumbel con clases 39,01 % conectado (12.063/30.923, +10,07).
- **Restricción de agua (ADR 0018, 19-11-2026)**: `exclude_water = true` por defecto — todo candidato dentro de un polígono `natural = water` de OSM queda excluido del modelo (`constraint_rule = water_body`); `--water-file` reutiliza instantáneas (Geofabrik `water_a` equivalente a Overpass) y `--no-exclude-water` desactiva dejando registro en el manifiesto. Pilotos re-corridos (versionados): Metropolitana excluye 5 candidatas dentro de la Laguna de Aculeo → **26.136 hab (92,23 %, −0,42 p.p.)**; Biobío (3.752, 71,69 %) y Yumbel (9.399 conectado, 30,39 %) idénticos, sin candidatos en agua. Biobío/Yumbel reutilizaron el corte DEM versionado (`--dem` + `--dem-label`). El app Next.js filtra los excluidos del paquete, suma la fila «Sin antenas sobre agua» a su carta y su mapa Leaflet ya no desincroniza los puntos al arrastrar (se retiró la promoción `translateZ` de canvas/svg; zoom libre hasta z17).
- **Rama activa: `main`** (desde diciembre de 2026; `feat/algoritmo` está completamente fusionada en `main` y sin uso). Push funcionando como colaborador de `CarlosGebard/proyecto-grafos` (antes la clave autenticaba como `not-narleeek`, sin acceso: resuelto el 6 de noviembre de 2026).
- **Presentación visual (rama `presentacion-web`)**: mapa PNG con tintas hipsométricas cross-blended (Patterson & Jenny 2011; rampas verificadas en `src/visualization/palettes.py`) + hillshade (`src/visualization/relief.py`); visor web con relieve 3D ×2,5 (three.js vendido, sin build ni red — ADR 0008, que revisa ADR 0003; exageración moderada ×2,5, la convención del hillshade, ADR 0013 que revisa ADR 0009); `terrain.json` exporta la paleta para que PNG y 3D compartan tinta; **cobertura como rango nominal ρ(a) de antena** (ADR 0011, revisado en ADR 0012: anillo + disco drapeados al relieve por candidata; sin domo — el volumen sugería un alcance vertical inexistente; `candidates.geojson` exporta `radius_m`). Las antenas se marcan como torres esbeltas con baliza a escala real (30 m con la misma escala vertical del relieve; ADR 0012/0013); los enlaces siguen genéricos. Plan: `simulacion/docs/plan-visualizacion…
- **Población afectada vs no afectada (rama `feat/poblacion-afectada`, ADR 0014)**: tres estados por localidad (cubierta / alcanzable no cubierta / sin alcance) con una sola regla (`coverage_status` en `src/evaluation/metrics.py` ↔ `coverageStatus` en `terrain-view.js`). El estado nunca usa el tono de la coropleta (ADR 0009): PNG con borde, trama y punto; visor con opacidad atenuada y esferas por estado. El PNG ahora dibuja la solución **conectada**.
- **Carta de restricciones aplicadas (visor, ADR 0015)**: carta lateral deslizante con una fila por restricción realmente aplicada (territoriales y de modelo), parámetros y conteos del manifiesto, y la equivalencia matemática de cada filtro (cadena C₀→Cₙ). Hover/focus ilumina la restricción en el mapa (SVG y 3D): anillos d_sep, cruces de rechazos (`candidate_rejections.geojson`, nuevo artefacto del pipeline: `generate_candidates(collect_rejections=True)` + `write_candidate_rejections`), cruces de excluidos, zonas PRC por separado, área, rangos ρ(a), enlaces, solución. El PRC sólo cuenta como aplicado si la corrida lo declaró (audit o `prc_directory`); un `constraints.geojson` heredado se lista «no aplicada» y su capa queda oculta.
- **Presentación en tres vistas (visor, ADR 0016)**: inicio (problema + solución con cifras verificadas: Fundación País Digital «Hogares Conectados 2026», SUBTEL, LGUC 116 bis F), mapa de Chile con las 827 localidades de los pilotos como puntos brillantes (`assets/chile.json` de Natural Earth + `assets/localities.json` desde los `demand_points.geojson`; sin librerías de mapas) y cartas de impacto social por zona con investigación citada (Censo 2017, PLADECO/PMC, Archivo Histórico de Concepción, CMN, prensa regional). El botón de la carta anima el `viewBox` hacia la zona y abre la simulación; controles arriba a la izquierda (nombre, zoom, iniciar, reiniciar, restricciones) y leyenda abajo a la izquierda. Se retiraron pestañas y el ejemplo didáctico SVG; los números de cobertura siempre se leen de `metrics.json` en runtime (los de Biobío 71,69 % y Yumbel 30,39 % corresponden a las corridas versionadas con DEM Copernicus, ver NOTA-ESTADO). **Capa base OpenStreetMap (ADR 0017, revisa ADR 0008)**: tiles raster estándar ensamblados en runtime (`osm-tiles.js`) tanto en el mapa de Chile (proyección Web Mercator, detalle z10 por zona precargado al abrir la carta) como drapeados sobre el relieve 3D; sin red degradan al contorno Natural Earth / paleta hipsométrica, con atribución visible. **Rediseño visual «Red Austral» (rama `web-rework`, noviembre 2026, implementación del mockup Z.AI con datos reales)**: portada editorial papel/cobalto con héroe de haz de rayos y cifras vivas de los `metrics.json`, atlas nocturno con tiles OSM recortados al contorno nacional (`clipPath`), marcadores de zona con pulso de señal, carta de impacto social con coordenadas, secciones numeradas y ficha técnica desde `metrics.json`, relieve 3D con fondo leído del token `--night` del visor (conversión oklch→sRGB en `terrain-view.js`) y fuentes vendidas OFL en `assets/fonts/` (Oswald/Archivo/IBM Plex Mono, `fonts.css`). Sin cambios de motor ni de artefactos: sigue estático, sin build, ADR 0008/0016/0017 vigentes.
- **Sincronización informe ↔ proyecto (01-12-2026)**: los manifiestos de Biobío/Yumbel etiquetaban el corte DEM como «ALOS PALSAR» siendo Copernicus GLO-30 (audit: resolución fuente 30 m; el de Yumbel decía «Biobío»). Re-corrida ligera con el mismo corte versionado + `--water-file outputs/<piloto>/water.geojson` (la instantánea de `data/downloads/osm-water/` ya no existe localmente): **resultados idénticos** (Biobío 3.752 / 71,69 %, Yumbel 9.399 / 30,39 %) y labels veraces. `fase0.json` quedó versionado en los tres pilotos (medición sobre los artefactos vigentes: n=40/35/25, Δ̄ 25,2/24,23/10,0, ESU 470.845/278.087/26.610). `informe/informe-avance.tex` y `informe/informe-final.tex` (+ PDF en `informe/entregables/`) sincronizados a esos números, con DEM Copernicus declarado, la comparación criterio-vs-retícula (+4,91/+4,01 p.p.) marcada como controlada sólo dentro de la configuración ADR 0007, ETH fuera, Δ definido en su primer uso, sin referencias a coachings/ADRs en el cuerpo y los cambios respecto de la entrega anterior en anexo. La bibliografía ya no cita «Censo 2024»: la población es el SHP SUBDERE (`proactiva.subdere.gov.cl/handle/123456789/523`, variable HABITANTES); Censo 2024 sigue pendiente. Ojo: el RAR ALOS de Biobío **sí** resuelve localmente vía symlink `data/ → para-drive/` — una re-corrida ALOS cambiaría de nuevo los números de Biobío (~85 %) y rompería la comparación vigente; decidir antes de cualquier re-entrega. Limpieza posterior de residuos del registro interno en ambos informes (mismo día): resumen en clave changelog («motor nuevo», «no sobre una retícula»), «valores obtenidos en su día», «35 vigentes», footnotes con rutas del repo (`docs/algoritmo-conectado.md`, `fase0-medicion.md`, `referencias-potencia-antenas.md`), biblio «(versión comentada por el profesor)» + autores de la propuesta completados (Llancao/Castro/Jara; el final omitía a Castro), condición «salvo P = NP» añadida a la inaproximación (el paper la da condicional; ETH sigue fuera) y medición del solape retirada de §3.2 Brecha (avance). Embudo de candidatos corregido a los manifests vigentes (Biobío 6.887, Yumbel 754.550, proximidad 88/590.917; los 6.935/754.626/108/578.495 eran de la corrida ADR 0007). PDFs recompilados. Tabla de trazabilidad número→fuente para la defensa: `informe/trazabilidad-defensa.md`. El PDF anotado por el profesor (`docs/Grupo8_comKS-feedback.pdf`) corresponde al **avance** de noviembre; esa versión exacta no está en git — su texto completo sobrevive dentro del propio PDF de feedback.
- **Informe final (fase 3) hecho**: `informe/informe-final.tex` (+ PDF compilado en `informe/entregables/`) — mapeo a PartialConRBDS, techo teórico documentado (Thm 1/2/4 de [1]), datos concretos de la medición previa y tabla greedy-vs-exacto. Medición re-hecha sobre los artefactos vigentes (`simulacion/docs/report/fase0-medicion.md`, secciones criterio y criterio vigente).

- **App web Next.js «Red Austral» (`web/`, noviembre 2026)**: reimplementación React/Next del diseño Red Austral (portada editorial, atlas nocturno con Leaflet + tiles OpenTopoMap recortados a la silueta de Chile, simulación animada por pasos). Consumo los paquetes `web/public/data/pilots/*.json`, regenerables desde los artefactos versionados con `web/scripts/build-pilot-bundles.py` (sin tocar el motor). Sin Prisma/DB ni API: página estática prerenderizada; fuentes OFL vendidas en `web/public/fonts/` (`next/font/local`, sin red en build). Dev: `cd web && npm install && npm run dev`; build: `npm run build && npm start`. Incluye el «Laboratorio del algoritmo» (`web/src/components/learn/algorithm-lab.tsx` + `web/src/lib/didactic.ts`): espejo TypeScript instrumentado del motor exacto (`simulacion/src/algorithms/connected.py`) que recorre paso a paso sobre una instancia sintética declarada («Valle Escondido», nunca datos de pilotos), con ESU, unión incremental, cota de prefijos, desempate lexicográfico y baseline goloso; accesible desde la portada («El algoritmo» / botón del héroe).

## 3. Mandato de la rama (estado)

1. **[HECHO]** Reemplazar la fuerza bruta por el motor exacto de la especificación: enumeración canónica de subconjuntos conexos (ESU, Wernicke 2006) + unión incremental del objetivo + cotas + desempate lexicográfico. Sin heurísticas como solución principal.
2. **[HECHO]** Extender el modelo según la retroalimentación del profesor: LOS entre antenas formalizada (`compute_connectivity`, ahora con `min(ρu, ρv)`); gateways (`S ∩ G ≠ ∅`); potencia → radio efectivo por clase (`[[antenna_class]]`, valores en `docs/referencias-potencia-antenas.md`); umbral `t` (`min_population` + `min_antenas_para_objetivo`).
3. **[HECHO]** Baseline goloso (`greedy_conectado`) para el contraste rápido-vs-óptimo.
4. **[HECHO]** Docs/ADRs tras el cutover: ADR 0006 nuevo; ADR 0002 actualizado; `ESTADO.md` y `NOTA-ESTADO.md` sincronizados.
5. **[HECHO]** Fase 0: medición en los pilotos — Δ̄/Δ máx, conexos reales vs combinaciones, tasa de poda, solapes — registrada en `simulacion/docs/report/fase0-medicion.md` (script: `medicion_fase0.py`).
6. **[HECHO]** Fase 3: informe con justificación (paper ITCS + régimen Δ acotado), techo teórico documentado y tabla greedy-vs-exacto, partiendo de la medición de fase 0 — `informe/informe-final.tex` (+ PDF en `informe/entregables/`).

## 4. Fuentes de verdad (orden de lectura)

1. `docs/G8_PPS_GA_KS.pdf` — propuesta con **comentarios del profesor como anotaciones PDF** (extraerlas con pypdf; hay 8 en páginas 3–7). Mensaje central: nada de fuerza bruta; conectividad obligatoria; gateway; datos concretos.
2. `docs/LIPIcs.ITCS.2026.80.pdf` — base teórica (PartialConRBDS). Nuestro problema = su variante (i) con pesos; nuestro régimen = Δ(G_conn) acotado (§1.3), exacto.
3. `docs/algoritmo-conectado.md` — **la especificación a implementar**. Invariantes I1–I5, pseudocódigo, casos borde, plan de pruebas y fases 0–4. Si algo aquí contradice una idea nueva tuya, gana este documento o convence al equipo antes.
4. `docs/referencias-potencia-antenas.md` — potencias/radios de referencia verificados contra fuentes primarias.
5. `simulacion/docs/` — ADRs 0001–0005, runbook del pipeline, documento explicativo. `simulacion/README.md` y `README.md` raíz.

## 5. Reglas para trabajar correctamente

### Convenciones

- Documentación y mensajes de error/usuario: **español**. Identificadores de código: inglés simple, como el código existente.
- Sin dependencias nuevas de solvers: ADR 0001 decidió **sin NetworkX, sin scipy/MILP/OR-Tools**. Biblioteca estándar + dependencias ya declaradas (`geopandas, matplotlib, numpy, pyproj, rasterio, shapely`).
- Commits pequeños con mensaje en español; rama de trabajo `main` (las ramas `feat/*` históricas ya están fusionadas).

### Invariantes que NO debes romper

- **El objetivo es la unión**: `f(S) = Σ población del ∪ C(a)`, nunca suma por antena (comentario del profesor "no sólo sumar cardinalidad"; es el obstáculo de aditividad de [1] §1.2). El motor mantiene contadores `cover[d]` con traza de deshacer.
- **Optimalidad exacta es un activo del proyecto** (§ "Solución: óptima en instancia"). El goloso es *baseline de comparación*, jamás reemplazo. Los esquemas aproximados del paper (EPAS/PAS) se documentan como techo teórico, no se implementan.
- **Desempate lexicográfico con poda estricta**: la cota poda sólo con `< best_f`, nunca `≤` — podar por empate rompe la reproducibilidad (invariante I4 de la especificación).
- **Unicidad ESU**: cada conjunto conexo se genera exactamente una vez bajo su vértice mínimo. La regla de extensiones es el vecindario exclusivo `Nexcl(a, S) = N(a) ∖ N(S)` con id mayor que la raíz ([3] Wernicke 2006, Def. 3.1): un vértice adyacente a `S` que fue descartado **nunca re-entra**. No la "simplifiques" a `vecinos ∖ ext` — genera duplicados en triángulos (verificado por fuerza bruta en todos los grafos de 4 y 5 vértices).
- **Presupuesto**: `max_evaluations` (antes `max_combinations`) con la misma semántica de `ExactLimitExceeded`. No lo elimines: es la protección de peor caso.
- **Capa geográfica intocada desde el motor**: la enumeración exhaustiva de pares con LOS es lo ÚNICO que el profesor permite mantener exhaustivo (`max_pairs`, paso ≤ medio píxel DEM, NoData ⇒ sin cobertura). No muevas esa lógica al algoritmo ni la "optimices" cambiando su semántica.
- **Candidatos por criterio, no grilla** (ADR 0007): generación determinista — anclas en localidades, intersecciones Murray–Tong de circunferencias de radio ρ, sitios altos con supresión no-máxima; filtros de NoData, pendiente (`max_slope_deg`), proximidad (`candidate_separation_m`: sin ella el puntaje empata y el tope llena la instancia de duplicados — lección de Yumbel) y establecimientos sensibles; tope `max_candidates` por población alcanzable. En ventanas amplias escalar la separación como √(área/n). No volver a la retícula regular ni "simplificar" las intersecciones.
- **PRC = screening, no permiso** (ADR 0005). Los outputs no sobreprometen: no certifica cobertura radioeléctrica ni factibilidad (Ley 20.599 / LGUC 116 bis F: torres > 12 m requieren recepción municipal).

### Cómo verificar

```bash
cd simulacion
uv sync --locked
uv run pytest -q                    # los tests existentes deben seguir verdes
uv run ruff check .
uv run ruff format --check .
```

- Los tests comparan el motor contra un **oracle independiente** (combinaciones + filtro); deben seguir pasando y extenderse a conectividad + gateways.
- **Regresión obligatoria**: Biobío 80,44 % y Metropolitana 88,64 % deben reproducirse idénticos tras el cutover (mismo valor óptimo; deben bastar menos evaluaciones).
- Los datos GIS pesados (`simulacion/data/*.rar`) no están en git; si no existen localmente, valida con instancias sintéticas y NO inventes resultados de pilotos.
- Cada corrida real va a un directorio nuevo bajo `simulacion/outputs/`; sólo las corridas de verificación de los pilotos (`biobio`, `metropolitana`, `yumbel-criterio`) están versionadas — el resto de `outputs/` sigue en `.gitignore`.

### Trampas conocidas

- La propuesta PDF entregada dice "enumeración exacta": el informe final (fase 3, hecho — §2 de `informe/informe-final.tex`) presenta el nuevo algoritmo y su justificación (paper ITCS + régimen Δ acotado) explicando el cambio, sin contradecir la versión entregada a secas.
- El número de combos de Yumbel a 5 km de espaciado sería `C(121,5) ≈ 1,99·10⁸` > presupuesto: por eso existe la fase 0 de medición (contar subconjuntos conexos reales y Δ̄ antes de prometer rendimientos).
- Este archivo, `docs/algoritmo-conectado.md` y `NOTA-ESTADO.md` deben mantenerse al día con el estado real; si cambias el alcance, actualízalos en el mismo commit.

## 6. Mapa rápido del repositorio

```text
README.md, NOTA-ESTADO.md             portada y estado
docs/                                  propuesta comentada (G8), paper ITCS,
                                       especificación del algoritmo, referencias de potencia
propuesta-primera-entrega/, informe/   entregables académicos (PDF/tex)
simulacion/
  src/
    pipeline.py          orquestador CLI (python -m src.pipeline --config ...)
    config.py            PipelineConfig (validaciones; k, max_*, radios futuros)
    data/                DEM, población SUBDERE, OSM, preparación
    geo/                 área, criterio de candidatos, PRC + establecimientos sensibles + agua OSM, cobertura+conectividad LOS, elevación
    graph/               CoverageGraph/Solution (models.py), builder
    algorithms/          connected.py (motor exacto conectado: ESU + unión incremental)
    evaluation/          metrics.py
    visualization/       mapa PNG con tintas hipsométricas + hillshade (relief.py, palettes.py), payload de terreno con paleta
  tests/                 test_algorithms.py (oracle), test_geo.py, test_data_pipeline.py
  configs/               biobio.toml, metropolitana.toml, yumbel-50km-prc.toml
  web-conectividad/        presentación en tres vistas: inicio, mapa de Chile con cartas de impacto social y simulación 3D (ADR 0016; three.js vendido, ADR 0008; no tocar el motor por él)
web/                     app Next.js «Red Austral» (React + Leaflet; paquetes de pilotos regenerables con scripts/build-pilot-bundles.py)
prc-mapas/               GeoJSON PRC Biobío + descargador
```

Script de reporte (`simulacion/docs/report/`): `medicion_fase0.py`
(medición del régimen Δ).
