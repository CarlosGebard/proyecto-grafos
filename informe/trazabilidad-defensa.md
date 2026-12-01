# Trazabilidad número → fuente (preparación de defensa)

Verificado el 01-12-2026 contra los artefactos versionados en `simulacion/outputs/`.
Cada número que aparece en `informe-avance.tex` e `informe-final.tex` debe poder
señalarse aquí. Los tres pilotos vigentes son `outputs/biobio`, `outputs/metropolitana`
y `outputs/yumbel-criterio` (versionados en git).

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

PDF del paper: `docs/LIPIcs.ITCS.2026.80.pdf` (verificar las citas de sección
abriéndolo antes de la defensa).

## 5. Preguntas que hay que poder responder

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
