# Plan: una sola vista topográfica de la simulación

## Goal

Mejorar únicamente la experiencia visual del atlas y de la simulación actual:
separar los pilotos vecinos, hacer legible el relieve y la población, y dejar
en el paso final sólo las antenas elegidas y su red conectada.

## Scope

- Mantener una sola vista Leaflet/OpenTopoMap y el flujo actual de cuatro pasos.
- Resolver la colisión Yumbel–Biobío sin dependencia nueva.
- Mejorar la jerarquía visual de población, topografía, antenas y enlaces.
- Ocultar candidatas, rangos y aristas no elegidas en la solución final.
- Verificar escritorio, móvil, teclado y `prefers-reduced-motion`.

## Non-goals

- No tocar el algoritmo, el pipeline, las configuraciones ni las métricas.
- No reejecutar simulaciones ni regenerar bundles.
- No integrar ni modificar el visor 3D estático separado.
- No agregar dependencias ni cambiar OpenTopoMap.

## Assumptions

- “Mantener el 3D” se resuelve conservando la lectura de relieve topográfico y
  hillshade de OpenTopoMap dentro de la única vista actual.
- Las ubicaciones reales nunca se alteran: cualquier separación de marcadores
  en la vista nacional lleva una línea guía al punto geográfico verdadero y
  desaparece al acercarse.

## Steps

1. Separar Yumbel y Biobío en píxeles a bajo zoom, con líneas guía, y restaurar
   sus coordenadas exactas gradualmente al hacer zoom.
2. Reducir el velo nocturno en el paso final para recuperar el color del
   relieve topográfico sin perder contraste de las capas analíticas.
3. Al llegar a “Solución conectada”, ocultar antenas candidatas, rangos y
   enlaces de cobertura no seleccionados; mantener sólo las `k` antenas, sus
   rangos, población por estado y enlaces de la red.
4. Rediseñar los puntos de población final: cubiertos luminosos con anillo,
   alcanzables huecos y no alcanzables atenuados, siempre con tamaño
   proporcional a la población.
5. Ajustar leyenda y texto del paso final para describir exactamente lo visible.

## Validation

```bash
cd web
npx tsc --noEmit
npm run build

cd ../simulacion
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

Validación visual con Playwright:

- Yumbel y Biobío reciben clic independiente en el atlas nacional.
- Los marcadores vuelven a su posición exacta al acercarse.
- En pasos 1–3 aparecen candidatas; en el paso 4 quedan sólo las seleccionadas.
- Población cubierta, alcanzable y sin alcance se distingue sin abrir la leyenda.
- El relieve y los caminos siguen legibles bajo las capas finales.
- La vista funciona a 1280×720 y 390×844, también con movimiento reducido.

## Risks

- Separar marcadores sin guía falsearía la geografía; la guía es obligatoria.
- Demasiado contraste en la población puede volver a tapar el relieve.
- Ocultar candidatas antes del paso final rompería la explicación del criterio;
  el cambio se aplica sólo en el paso 4.

## Iteration: navegación y zoom

### Goal

Reemplazar los niveles fraccionarios y los límites tardíos por una navegación
predecible: vista país estable, un solo vuelo corto al piloto y tres o cuatro
niveles útiles dentro de cada simulación.

### Steps

1. Usar niveles enteros (`zoomSnap = 1`) y hacer menos sensible la rueda.
2. Desactivar el zoom por doble clic para evitar acercamientos accidentales al
   seleccionar puntos o localidades.
3. Limitar el atlas a los niveles necesarios para leer Chile y sus pilotos.
4. Al entrar a una simulación, habilitar sólo un nivel de contexto y dos de
   detalle alrededor del encuadre calculado para su ventana.
5. Aplicar los límites al terminar el vuelo (`moveend`), sin esperar un
   temporizador fijo de 2,3 segundos.
6. Mostrar “Nivel n de m” y desactivar `+`/`−` en los extremos.

### Validation

- El indicador nunca muestra `—` ni decimales.
- Cada pulsación cambia exactamente un nivel.
- El doble clic no cambia el zoom.
- Rueda, botones y pellizco respetan los mismos límites.
- Volver al atlas recupera el encuadre nacional y sus límites.

## Iteration: control de capas

### Goal

Permitir que la persona aisle población, cobertura y red sin abandonar la
simulación ni alterar sus resultados, manteniendo una combinación recomendada
para cada paso.

### Scope

- Añadir tres controles accesibles: `Población`, `Cobertura` y `Red`.
- Restaurar automáticamente la combinación recomendada al cambiar de paso.
- Permitir cambios manuales y ofrecer una acción para restaurar el paso.
- Mantener visibles las candidatas durante los pasos que explican su origen.
- Hacer que la leyenda describa sólo las capas que realmente están visibles.

### Steps

1. Centralizar el tipo y las combinaciones de capas recomendadas por paso.
2. Conectar el estado en la vista principal con Leaflet y el panel de control.
3. Aplicar cada interruptor únicamente a los grupos visuales correspondientes.
4. Añadir estados activo, inactivo, deshabilitado y restauración en el panel.
5. Sincronizar la leyenda con el paso y las capas visibles.

### Validation

- Cada cambio de paso recupera su combinación recomendada.
- Los tres controles admiten teclado y anuncian su estado con `aria-pressed`.
- `Cobertura` sólo se habilita desde el paso 3 y `Red` en el paso 4.
- Ocultar una capa no modifica métricas, pasos ni datos de simulación.
- La interfaz sigue siendo legible a 1280×720 y 390×844.
- TypeScript, build, pruebas y formato continúan aprobando.

### Risks

- Ocultar candidatas en pasos intermedios eliminaría contexto pedagógico; no se
  incluyen en los interruptores de resultados.
- Añadir controles puede aumentar la altura del panel móvil; se usa una fila
  compacta y la leyenda continúa oculta en pantallas pequeñas.

## Iteration: atlas geoespacial 3D y cobertura LOS efectiva

### Goal

Migrar el atlas activo de Leaflet a MapLibre para presentar relieve 3D,
contornos, alcance nominal, viewsheds recortados por terreno, población,
edificaciones y la red conectada sin modificar el solver ni sus métricas.

### Scope

- Generar artefactos visuales aditivos bajo `outputs/<piloto>/viz/` y
  sincronizarlos con `web/public/data/pilots/<piloto>/viz/`.
- Registrar procedencia, parámetros, hashes y versiones en manifiestos.
- Derivar viewsheds del DEM versionado y validar sus puntos de demanda contra
  el LOS vigente; nunca usarlos para recalcular `EXACT_CONNECTED`.
- Ingerir Google Open Buildings v3 con confianza mínima 0,70 y GHS-POP 100 m.
- Sustituir Leaflet/OpenTopoMap por MapLibre, hillshade monocromático, terreno
  Terrarium, contornos, PMTiles y capas independientes.
- Mostrar el MST de las cinco antenas elegidas, enlaces redundantes bajo
  interacción y aporte único por antena.

### Non-goals

- No cambiar ESU, el grafo, la cobertura puntual ni los resultados publicados.
- No interpretar la altura visual de edificios como altura observada.
- No presentar viewsheds o edificios como certificación radioeléctrica.
- No retirar todavía el visor legado `simulacion/web-conectividad/`.

### Steps

1. Definir el contrato `viz-manifest` y documentar la migración en ADR 0020.
2. Implementar exportadores deterministas para localidades, radios, red y
   aporte único usando únicamente artefactos versionados.
3. Añadir descarga cacheada y extracción por bloques de Open Buildings, más
   recorte de GHS-POP con procedencia verificable.
4. Calcular viewsheds con GDAL, vectorizarlos, disolver la solución y comprobar
   paridad en los puntos de demanda relevantes.
5. Empaquetar edificios como PMTiles y sincronizar todo al frontend.
6. Migrar el mapa a MapLibre conservando navegación, pasos y accesibilidad.
7. Añadir terreno, contornos, edificios, MST y selección de antena.

### Validation

- Los `metrics.json`, `graph.json` y `connectivity.json` permanecen intactos.
- Biobío conserva 3.752 / 74 / 1.408 habitantes por estado; Metropolitana
  26.136 / 14 / 2.187; Yumbel 9.399 / 1.822 / 19.702.
- Todos los edificios cumplen confianza ≥ 0,70 y caen dentro de su ventana.
- Los PMTiles responden a HTTP Range y las URLs respetan `basePath`.
- TypeScript, build estático raíz/basePath, pytest, Ruff y formato aprueban.
- La vista funciona sin WebGL 3D o sin la fuente Terrarium remota.

### Risks

- La tesela S2 967 de Open Buildings pesa aproximadamente 950 MB comprimida;
  se descarga una vez y se procesa en bloques para los tres pilotos.
- Vectorizar todos los viewsheds puede producir geometrías grandes; se usan
  simplificación métrica y límites de tamaño auditados.
- GDAL y el LOS muestreado usan algoritmos distintos; cualquier divergencia se
  registra y la visualización nunca reemplaza el estado exacto del solver.
- PMTiles requiere solicitudes HTTP Range; la validación local debe usar un
  servidor compatible y no depender de `python -m http.server`.

## Iteration: Censo 2024 y claridad cartográfica

### Goal

Reejecutar los tres pilotos con población rural oficial del Censo 2024 y
convertir el mapa MapLibre en un instrumento legible, con jerarquía visual e
iconografía cartográfica inequívoca.

### Scope

- Consumir la capa oficial `Zonas_Localidades_CPV24` del Visualizador
  Geográfico INE, usando sólo registros `TIPO_LOC = LOCALIDAD` y el total de
  personas `n_per`.
- Cachear y materializar recortes reproducibles por ventana piloto, con URL,
  fecha, ETag, CRS, campos y huellas en el manifiesto.
- Mantener intactos `EXACT_CONNECTED`, ESU, LOS y la generación de candidatos;
  la única entrada del modelo que cambia es la demanda poblacional.
- Ejecutar los pilotos en directorios nuevos, comparar auditorías y promover
  los resultados sólo después de validar geometrías, población y solución.
- Reordenar las capas del mapa, reducir el ruido del relieve y los polígonos,
  añadir símbolos de antena reconocibles y recuperar una lectura clara de
  población, cobertura efectiva, rango nominal y red.
- Revisar visualmente cada paso en escritorio y móvil durante la implementación.

### Assumptions

- El alcance sigue siendo población en localidades rurales; las zonas urbanas
  del mismo archivo oficial no forman parte del problema modelado.
- `n_per` es el total oficial de personas censadas por unidad territorial.
- Las cifras de cobertura de 2017 son una línea base histórica. Las cifras de
  2024 cambiarán y no deben forzarse para conservar el benchmark anterior.
- El PMTiles oficial admite solicitudes HTTP Range y su zoom máximo conserva
  geometría suficiente para estas ventanas piloto; los fragmentos se disuelven
  por `GEOM_ID` antes de usarlos.

### Steps

1. Documentar el contrato de fuente y la migración en ADR 0021.
2. Implementar descarga por rangos, decodificación MVT, disolución por
   `GEOM_ID`, filtro rural y escritura de un GeoPackage/GeoJSON preparado.
3. Añadir configuración explícita de edición censal y procedencia al manifiesto,
   con pruebas unitarias del filtro, duplicados y control de divulgación.
4. Generar recortes Censo 2024 para Biobío, Metropolitana y Yumbel, y auditar
   conteos y población contra la fuente oficial.
5. Reejecutar cada simulación sin tocar solver ni parámetros radioeléctricos;
   regenerar capas `viz/` y paquetes públicos del frontend.
6. Rediseñar la jerarquía del mapa: fondo neutro, límites tenues, cobertura
   contenida, puntos con halo semántico, torre de antena y red prioritaria.
7. Revisar los cuatro pasos y combinaciones de capas en navegador, ajustar
   contraste y densidad, y comprobar los estados sin depender de la leyenda.
8. Actualizar textos, fuentes, runbook y cifras que todavía declaren Censo 2017.

### Validation

- Todo nodo de demanda proviene de `TIPO_LOC = LOCALIDAD`, tiene `n_per >= 0`,
  `GEOM_ID` único y punto representativo dentro de la ventana.
- La suma y el conteo del recorte quedan registrados y son reproducibles desde
  el ETag/URL oficial.
- Las nuevas corridas declaran `Censo 2024`, conservan los parámetros de DEM,
  agua, LOS y antenas, y terminan con una solución conectada válida.
- Ruff, pytest, TypeScript, build estático raíz/basePath y validación de bundles
  aprueban.
- En 1920×1080, 1280×720 y 390×844 se distinguen antenas, población, rango,
  cobertura LOS y red sin depender exclusivamente del color.
- No quedan cadenas visibles que atribuyan las nuevas cifras al Censo 2017.

### Risks

- El archivo nacional de localidades pesa cerca de 253 MB; se deben leer sólo
  teselas intersectantes y limitar reintentos para no saturar al servidor INE.
- Una localidad puede cruzar varias teselas; no disolver por `GEOM_ID` duplicaría
  población y geometría.
- El control de divulgación puede producir valores nulos; se excluyen y auditan,
  nunca se estiman silenciosamente.
- La migración cambia nodos, pesos, candidatos anclados y métricas; los artefactos
  2017 se conservan hasta que la comparación 2024 sea completa.

## Iteration: recorrido explicativo de la simulación

### Goal

Convertir los resultados del solver en una secuencia de preguntas respondidas
por el mapa, incluyendo una explicación verificable del alcance radioeléctrico
y del límite experimental de cinco antenas.

### Scope

- Mantener intactos el solver, sus parámetros y las corridas Censo 2024.
- Separar población, candidatos, alcance físico, solución conectada y presupuesto
  en cinco pasos navegables.
- Exponer radios configurados y seleccionados desde los artefactos de cada piloto.
- Mostrar la curva exacta de cobertura para `m = 1..5` y su aporte marginal.

### Assumptions

- `k = 5` es el presupuesto máximo común del experimento; no proviene de un
  modelo de costos ni constituye una recomendación de despliegue.
- En el paso de alcance se comparan sólo los radios de la solución con su unión
  LOS para evitar atribuir esa superficie a todas las candidatas.

### Steps

1. Incorporar radios y curva por presupuesto a los bundles web.
2. Reformular el recorrido como cinco preguntas con navegación anterior/siguiente.
3. Limpiar el paso de alcance y reservar los enlaces de red para la solución.
4. Añadir una respuesta visual con cobertura total y aporte marginal por antena.
5. Revisar los tres pilotos y validar tipos, build y artefactos generados.

### Validation

- Los pasos avanzan y retroceden entre 1 y 5 sin alterar el estado del mapa.
- Los radios mostrados coinciden con `radius_m` de candidatas y seleccionadas.
- La curva coincide con `estructura.json` y distingue mesetas de mejora marginal.
- TypeScript, build estático y generación de bundles aprueban.

### Risks

- La curva explica cobertura poblacional, no costos; el texto debe impedir esa
  interpretación.
- Mostrar simultáneamente todos los enlaces candidato-localidad oculta la
  comparación nominal/LOS, por lo que esos enlaces no aparecen en el paso 3.

## Iteration: alineación del visor con el informe final

### Goal

Usar en el visor oficial exactamente las corridas Censo 2017 citadas por el
informe, sin mezclar métricas, antenas o capas derivadas de Censo 2024.

### Scope

- Restaurar los artefactos versionados de los tres pilotos del informe.
- Regenerar LOS, densidad y edificios como capas visuales aditivas.
- Identificar la simulación como SUBDERE/LCA 2021 con población Censo 2017.
- Conservar separadas las corridas exploratorias Censo 2024.

### Validation

- Cobertura conectada: 3.752 / 26.136 / 9.399 habitantes.
- Yumbel seleccionado: cuatro antenas de 30 km y una de 12 km.
- Bundles, TypeScript y build estático aprueban.

### Risks

- Las cartas sociales pueden citar contexto comunal 2024, pero no deben
  atribuir esos datos a la demanda utilizada por la simulación oficial.
