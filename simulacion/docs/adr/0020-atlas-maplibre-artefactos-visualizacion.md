# ADR 0020: atlas MapLibre con artefactos geoespaciales derivados

## Contexto

La app Next.js activa usa Leaflet y OpenTopoMap. Explica correctamente la
solución exacta, pero los radios nominales no distinguen el terreno que bloquea
línea de vista, la población sigue concentrada en un punto por localidad y el
relieve raster compite visualmente con las capas analíticas. Coexiste un visor
Three.js legado que no comparte el ciclo de componentes del atlas activo.

Las corridas versionadas ya contienen el DEM proyectado, polígonos y puntos de
demanda, candidatos con radio, el grafo de cobertura, la conectividad y la
selección `exact_connected`. Google Open Buildings v3 y GHS-POP pueden aportar
detalle espacial, pero no forman parte del solver ni pueden cambiar sus cifras.

## Decisión

1. `web/` sigue siendo el atlas principal y migra de Leaflet a MapLibre GL JS.
   `simulacion/web-conectividad/` permanece publicado como visor legado hasta
   que una decisión posterior lo retire.
2. Las nuevas capas son artefactos derivados bajo `outputs/<piloto>/viz/`, con
   un `viz-manifest.json` versionado, hashes SHA-256, parámetros y procedencia.
   El manifiesto de la corrida sólo recibe una sección `visualization`; no se
   modifican configuración, grafos, métricas ni selección.
3. Los viewsheds se calculan sobre el DEM versionado con observador de 30 m,
   receptor de 1,5 m, radio efectivo por candidata y curvatura desactivada para
   conservar la geometría plana del LOS vigente. Son una superficie visual
   derivada: el estado exacto sigue viniendo de `graph.json`/`metrics.json`.
   La publicación elimina fragmentos inferiores a cuatro píxeles y simplifica
   bordes a 60 m; conserva un archivo completo por candidata y otro liviano con
   las cinco elegidas para la interacción del navegador.
4. Open Buildings se filtra con confianza ≥ 0,70, se recorta estrictamente a la
   ventana y se publica como PMTiles. La altura de extrusión es una escala
   visual inferida del área de huella, nunca altura real.
5. GHS-POP distribuye visualmente concentración dentro de los polígonos; cada
   celda hereda el estado de la localidad que contiene su centro. Celdas sin
   localidad quedan `unknown` y no alteran población ni cobertura del modelo.
6. La red por defecto es un MST determinista del subgrafo seleccionado, pesado
   por distancia métrica. Los enlaces seleccionados redundantes y el aporte
   único se derivan de artefactos existentes y aparecen sólo bajo interacción.
7. El frontend usa un fondo monocromático con hillshade, terreno Terrarium
   remoto y contornos. Si el DEM remoto o WebGL 3D falla, conserva un mapa plano
   y todas las capas locales. Toda URL de `public/` respeta `basePath`.

## Consecuencias

- Se agregan `maplibre-gl`, `pmtiles` y `maplibre-contour` al frontend.
- Pyogrio pasa a dependencia Python directa porque el exportador escribe
  PMTiles mediante el driver GDAL incluido en su distribución.
- La descarga Open Buildings es grande y queda en `data/downloads/`, ignorada
  por git; los artefactos recortados y sus manifiestos sí se versionan.
- El proceso de generación requiere `gdal_viewshed`. La publicación web sólo
  copia archivos ya generados y no necesita GDAL ni red.
- La interfaz debe distinguir explícitamente estado exacto de localidad y LOS
  derivado por edificio para no sobreprometer precisión radioeléctrica.
- Cualquier cambio a estos contratos exige actualizar este ADR, el runbook y
  las pruebas de regresión de los tres benchmarks.
