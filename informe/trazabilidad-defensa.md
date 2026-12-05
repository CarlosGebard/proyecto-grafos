# Trazabilidad número → fuente (preparación de defensa)

Verificado el 01-12-2026 contra los artefactos versionados en `simulacion/outputs/`
y ampliado el 05-12-2026 con las mediciones del informe final (sección 5). Cada
número que aparece en `informe-final.tex` debe poder señalarse aquí; los de
`informe-avance.tex` siguen en las secciones 1 a 4. Los tres pilotos vigentes son
`outputs/biobio`, `outputs/metropolitana` y `outputs/yumbel-criterio` (versionados
en git).

Convención: en lo que sigue `<p>` = uno de los tres directorios de piloto.

## 1. Instancia (población, demanda, candidatos)

| Número en el informe | Fuente | Campo |
|---|---|---|
| Población de la ventana 5.234 / 28.337 / 30.923 hab | `outputs/<p>/metrics.json` | `results[exact].population_total` |
| Localidades (demanda) 82 / 310 / 435 | `outputs/<p>/demand_points.geojson` (conteo de features); ídem `metrics.json` `num_demand_nodes` | — |
| Fuente de población (SHP SUBDERE, campo HABITANTES) | `outputs/<p>/manifest.json` | `population.source` = `https://proactiva.subdere.gov.cl/handle/123456789/523`, `population.population_field` |
| Candidatos n = 40 / 35 / 25 | `outputs/<p>/metrics.json` | `num_candidates` |
| Embudo: crudos 6.887 / 95.878 / 754.550 → finales 40 / 35 / 25 | `outputs/<p>/manifest.json` | `candidates.raw_points`, `candidates.kept` |
| Excluidos por proximidad 88 / 249 / 590.917 | `outputs/<p>/manifest.json` | `candidates.excluded_proximity` |
| Excluidos por pendiente 0 / 2 / 1.980 | `outputs/<p>/manifest.json` | `candidates.excluded_slope` |
| 5 candidatas excluidas por agua (Laguna de Aculeo) | `outputs/metropolitana/manifest.json` | `water_constraints` (`generated:40, kept:35, excluded:5`) y `excluded_candidates.geojson` |
| Radios por clase (Yumbel 30/12/6 km, proporción 8/12/3) | `outputs/yumbel-criterio/manifest.json` y `candidates.geojson` | `antenna_classes` (8/12/3 + 2 por defecto) y `radius_m` por candidato (3 de 6 km, 12 de 12 km, 10 de 30 km). Ojo: `asignar_radios` los asigna por orden de id, sin criterio de emplazamiento — asignación ilustrativa. Re-corrida 01-12-2026 con el arreglo de exportación: resultados idénticos (9.399 / 30,39 %) |
| Presupuesto max_evaluations = 100.000 (Yumbel) | `simulacion/configs/yumbel-50km-prc.toml` | `max_evaluations` |

**Corrección registrada (01-12-2026):** ambos informes traían el embudo de la
corrida ADR 0007 (Biobío 6.935, Yumbel 754.626, proximidad 108/578.495); se
sincronizaron a los manifests vigentes (6.887 / 754.550 / 88 / 590.917).

## 2. Régimen y resultados (Tablas fase 0 y goloso-vs-exacto)

Todo sale de `outputs/<p>/fase0.json` y `outputs/<p>/metrics.json`:

| Número | Fuente | Campo |
|---|---|---|
| Aristas G_conn 504 / 424 / 125 | `fase0.json` | `aristas_gconn` |
| Δ̄ / Δmáx 25,2/36 · 24,23/31 · 10,0/16 | `fase0.json` | `delta_medio`, `delta_max` |
| Combinaciones Σ C(n,≤5) 760.098 / 384.167 / 68.405 | `fase0.json` | `combinaciones_sigma` (= Σ_{r≤5} C(n,r) − 1; verificar con `python -c "from math import comb; print(sum(comb(40,r) for r in range(6))-1)"`) |
| Subconjuntos conexos (ESU) 470.845 / 278.087 / 26.610 | `fase0.json` | `conexos_reales` (= `evaluaciones_con_poda`; tasa de poda 0) |
| Solape medio/máx **entre enlazadas** 7,25/25 · 97,81/258 · 4,03/18 | `fase0.json` | `solape_enlaces_medio`, `solape_enlaces_maximo` |
| Cobertura exacta 3.752 (71,69 %) · 26.136 (92,23 %) · 9.399 (30,39 %) | `metrics.json` | `results[exact].population_covered`, `.coverage_percentage` |
| f goloso = f exacto (razón 1,000) | `metrics.json` + `fase0.json` | `results[greedy_connected].population_covered` y `razon_goloso` |
| Evaluaciones del goloso 5.322 / 4.097 / 1.570 | `metrics.json` | `results[greedy_connected].evaluations` |
| Factor 88× / 68× / 17× | derivado | `fase0.evaluaciones_con_poda / metrics(greedy_connected).evaluations` (470.845/5.322 = 88,5; 278.087/4.097 = 67,9; 26.610/1.570 = 16,95) |

Ojo en la defensa: `fase0.json` tiene **dos** solapes — `solape_medio`/`solape_maximo`
(entre pares de candidatos cualesquiera: 5,97/91,63/3,59) y `solape_enlaces_medio`/`…_maximo`
(entre antenas **enlazadas**: 7,25/97,81/4,03). El informe cita el segundo; el máximo
258 coincide en ambos en Metropolitana.

## 3. Registros de la configuración anterior (retícula)

| Número | Fuente |
|---|---|
| Biobío retícula 4.210 hab / 80,44 %, n=20, conexos 9.922 | `outputs/biobio-regresion-esu/metrics.json` (exact y exact_connected) |
| Metropolitana retícula 25.119 hab / 88,64 %, n=19, conexos 4.394 | `outputs/metropolitana-regresion-esu/metrics.json` |
| Yumbel retícula (clases) 8.950 hab conectado, n=23, conexos 84 | `outputs/yumbel-clases-2/metrics.json` (`exact_connected`) |
| Comparación criterio-vs-retícula +4,91 / +4,01 p.p. | `simulacion/docs/adr/0007-criterio-candidatos.md` y `simulacion/docs/report/fase0-medicion.md` — **configuración controlada**: retícula y criterio sobre el mismo DEM ALOS, sin filtro de agua. En la configuración vigente (Copernicus + agua) la comparación ya no es controlada; ambos informes lo declaran |

## 4. Afirmaciones teóricas → paper

| Afirmación en el informe | Fuente exacta |
|---|---|
| W[1]-duro en k incluso con G_conn clique/estrella | ITCS 2026 [1], § de resultados de dureza (intro/§1) |
| «Salvo P = NP», no hay aprox. polinomial (1, 1−1/e+ε) | [1]: *"there is no polynomial-time (1, 1−1/e+ε)-approximation unless P = NP"* (intro) |
| Régimen Δ acotado, n·Δ^{O(k)} FPT en k+Δ | [1], §1.3 |
| Obstáculo de aditividad w(S) ≠ \|N(S)\| | [1], §1.2 |
| EPAS/PAS (Thm 1, 2) y exacto (2e)^{t+o(t)} (Thm 4) | [1], Teoremas 1, 2 y 4 (secciones 4–6) |
| ESU: vecindario exclusivo Nexcl(a,S)=N(a)∖N(S), cada conexo una vez | Wernicke 2006 [2], Def. 3.1 |
| Radios por clase verificados | `simulacion/docs/referencias-potencia-antenas.md`; biblio: ETSI TS 136 104 Tabla 6.2-1, FCC 47 CFR §15.709 / ET Docket 20-36, SUBTEL Res. 1985/2017 |
| Conectividad con restricciones de flujo (programa entero) | Gavish y Graves, *Scheduling and routing in transportation and distribution systems: formulations and new relaxations*, informe técnico, University of Rochester, 1981 (OpenAlex W1572233287) |
| Intersecciones de circunferencias como candidatos | Murray y Tong 2007, *IJGIS* 21(7):757–776, doi 10.1080/13658810601169857 (verificado en Crossref) |
| Connected Maximum Coverage | Hochbaum y Rao 2020, *Information Processing Letters* 158:105940, doi 10.1016/j.ipl.2020.105940 (título corregido respecto de la bibliografía anterior); D'Angelo y Delfaraz 2025, AAMAS, pp. 538–546, doi 10.65109/aqom1345 |
| Malla de población GHS-POP | Schiavina et al. 2023, doi 10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE; método en Pesaresi et al. 2024, doi 10.1080/17538947.2024.2390454. Tile R14_C12 en `simulacion/data/downloads/ghs/` (sha256 del zip 225a2f6f14865b6982145d1adea1f80a3a87cf8df7cc8a567c2496d76676a665) |
| Usuario (Seremi de Transportes y Telecomunicaciones) y FDT | MTT «Secretarías Regionales»; SUBTEL «SEREMI Zona Sur» y «Zona Centro»; SUBTEL «Fondo de Desarrollo de Telecomunicaciones» (título IV de la Ley 18.168); informes regionales del FDT, 3er trimestre 2026 (Biobío: 130 + 98 + 37 localidades y fibra en 21 comunas; Metropolitana: 5 + 23 + 20 localidades, 23 Zonas WiFi y fibra en 13 comunas); DPL News 13-07-2026 (Mesa de Conectividad y Seguridad Pública). Consultados el 05-12-2026 |

PDF del paper: `docs/LIPIcs.ITCS.2026.80.pdf` (verificar las citas de sección
abriéndolo antes de la defensa).

## 5. Estructura de los grafos, tiempos y ubicación de la población (informe final, 05-12-2026)

Scripts: `simulacion/docs/report/estructura_grafos.py`, `tiempos_motor.py` y
`ubicacion_poblacion.py`; tablas y lectura en
`simulacion/docs/report/informe-final-medicion.md`. Cada uno escribe su JSON en
el directorio del piloto (versionado).

| Número en el informe (Biobío / Metropolitana / Yumbel) | Fuente | Campo |
|---|---|---|
| `G_conn`: aristas 504 / 424 / 125; densidad 0,65 / 0,71 / 0,42; grado mín./med./máx.; triángulos 3.872 / 3.136 / 257; agrupamiento 0,86 / 0,89 / 0,64; degeneración 23 / 22 / 7; largo del enlace | `outputs/<p>/estructura.json` | `g_conn.*` |
| Pares de candidatos en radio con línea de vista 64,6 / 71,3 / 72,3 % | `estructura.json` + `manifest.json` | `g_conn.aristas`, `connectivity.los_checks` |
| `G_cov`: aristas 556 / 4.715 / 409; densidad 0,17 / 0,43 / 0,04; localidades por antena 1/14/33, 2/121/269, 4/11/79; pares en radio 3.280 / 10.850 / 4.983 | `estructura.json` | `g_cov.*` |
| Pares en radio con línea de vista 17,0 / 43,5 / 8,2 % | derivado | `g_cov.aristas / g_cov.pares_en_radio` |
| Sin alcance 1.408 (16 loc.) / 2.187 (19) / 19.702 (290); techo 3.826 / 26.150 / 11.221 | `estructura.json` | `estados.poblacion_sin_alcance`, `estados.techo` (total menos sin alcance) |
| Fracción del techo 98,1 / 99,95 / 83,8 % | `estructura.json` | `estados.fraccion_del_techo` |
| Distancia mediana a la candidata más cercana: cubiertas 1,2 / 3,5 / 3,3 km; sin alcance 9,6 / 8,3 / 11,1 km | `estructura.json` | `estados.distancia_mediana_a_candidata_m` (claves `cubiertas`, `alcanzables`, `sin_alcance`, en metros) |
| Extensión de los candidatos: franja de 5 km × 21 km en Biobío y Metropolitana, 20 × 18 km en Yumbel | `estructura.json` | `g_conn.ancho_km`, `g_conn.alto_km` (4,9 × 21,2; 4,7 × 21,7; 20,4 × 18,0) |
| Óptimo con m antenas: 2.169 → 3.752; 24.478 → 26.136; 5.765 → 9.399 | `estructura.json` | `curva_por_m[*].poblacion` (m = 1..5) |
| Aporte único de cada antena (377, 126, 677, 192, 413; …) | `estructura.json` | `antenas_seleccionadas[*].aporte_unico` (peso propio menos lo que también cubren las otras cuatro) |
| Tiempos del motor: conectado 3,38 / 9,91 / 0,16 s; libre 6,24 / 15,79 / 0,51 s; goloso 8,1 / 39,8 / 3,5 ms | `outputs/<p>/tiempos.json` | `algoritmos.*.mediana_s` (7 repeticiones, Intel i5-10210U, Python 3.12.16, 05-12-2026; cada repetición se contrastó con `metrics.json`) |
| Corrida completa 19,5 / 36,9 / 56,2 s; grafo de cobertura 0,42 / 1,01 / 0,75 s | `manifest.json` | `pipeline_runtime_seconds`, `timings_seconds.coverage_graph` (registrados por la corrida versionada) |
| Área de los polígonos (mediana 3,0 / 0,5 / 3,6 km²); distancia punto–centroide GHS-POP 414 / 179 / 427 m; población de la malla a menos de 500 m 33 / 59 / 28 % | `outputs/<p>/ubicacion.json` | `area.*`, `contraste_ghs.*` |
| Sensibilidad: 78,07 / 92,23 / 34,33 %; 2 / 3 / 3 antenas en común | `ubicacion.json` | `sensibilidad.*` |
| Radios en Yumbel: 10 de 30 km, 12 de 12 km, 3 de 6 km | `outputs/yumbel-criterio/candidates.geojson` | `radius_m` de los candidatos de la instancia |
| PRC de Yumbel: 25 candidatos sin clasificar, 0 excluidos | `outputs/yumbel-criterio/manifest.json` | `prc_constraints` y `constraint_status = unknown` |
| Sin capa de establecimientos sensibles en los tres pilotos | `manifest.json` | `sensitive_sites = null` |

Ojo: `timings_seconds.candidates` del manifiesto excluye la generación de
candidatos (el cronómetro se reinicia al aplicar la restricción de agua). La
diferencia entre el total y la suma de etapas más algoritmos es, sobre todo en
Yumbel, generación de candidatos sin registrar.

## 6. Preguntas que hay que poder responder

1. **¿Por qué los números cambiaron entre entregas?** Biobío 4.210→4.467→3.752 y
   Yumbel 8.950→12.063→9.399: (i) retícula→criterio (ADR 0007, comparación
   controlada sobre ALOS); (ii) filtro de agua OSM (ADR 0018) y cambio de DEM
   ALOS→Copernicus GLO-30 con cortes versionados (re-corrida del 01-12-2026,
   resultados idénticos a la corrida anterior con labels veraces). Metropolitana
   26.254→26.136: sólo el filtro de agua (5 candidatas en la Laguna de Aculeo).
2. **¿Por qué Biobío podría volver a cambiar?** El corte ALOS de Biobío resuelve
   localmente vía symlink `data/ → para-drive/`; una re-corrida ALOS daría ~85 %.
   Decisión pendiente antes de re-entregar.
3. **¿De dónde sale cada punto censal?** `demand_points.geojson` ← SHP SUBDERE
   (representative_point_inside_area, campo HABITANTES; exclusiones por población
   desconocida en `manifest.population.excluded_ids`).
4. **¿Por qué el goloso empata siempre?** Instancias pequeñas y densas: el orden de
   los aportes marginales coincide; la razón queda acotada a [0,1] por construcción
   y se mide por corrida. La brecha aparecerá (si existe) en instancias mayores.
5. **¿Qué pasa si el profesor pide correr algo?** `cd simulacion && uv sync
   --locked && uv run python -m src.pipeline --config configs/yumbel-50km-prc.toml`;
   cada corrida nueva va a un directorio nuevo bajo `outputs/` (ignorado por git).

6. **¿Por qué la cobertura no llega al 100 %?** El techo lo fija el relieve:
   localidades dentro del radio de alguna candidata y sin línea de vista desde
   ninguna (16 / 19 / 290 localidades). El óptimo alcanza el 98,1 % / 99,95 % /
   83,8 % de ese techo; en Yumbel quedan además 27 localidades alcanzables fuera
   por presupuesto.
7. **¿Dónde están las personas?** Cada localidad se evalúa en un punto interior
   de su polígono (mediana de área 3,0 / 0,5 / 3,6 km²). Contrastado con la malla
   GHS-POP (100 m), el punto queda a 414 / 179 / 427 m en mediana del centro de
   gravedad. Al moverlo allí, la cobertura óptima cambia +6,4 / 0,0 / +3,9 p. p.
   con 2 / 3 / 3 antenas en común. Es la limitante L1 y el siguiente trabajo.
8. **¿Por qué Metropolitana tarda más (9,9 s) con menos candidatos que Biobío
   (3,4 s)?** El costo por subconjunto es 35,6 µs contra 7,2 µs: cada candidata
   cubre de mediana 121 localidades (hasta 269) y actualizar la unión cuesta más
   por nodo.
9. **¿La conectividad cambia la solución?** No en estos pilotos: los grafos de
   enlaces son densos (densidad 0,42–0,71, un componente) y la solución libre, la
   conectada y la del goloso son la misma. El informe lo declara (limitante L8).
10. **¿Qué se le puede entregar a la Seremi?** Un apoyo de prefactibilidad bajo
    los supuestos S1 a S9; los supuestos U1 a U4 sobre el usuario están sin
    contrastar porque no ha habido contacto.
