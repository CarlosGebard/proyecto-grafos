# ADR 0021: demanda rural desde Censo 2024

## Estado

Aceptado para implementación, 13-12-2026.

## Contexto

Las corridas vigentes usan `LCA_2021.shp` de SUBDERE y el atributo
`HABITANTES`, derivado del Censo 2017. El INE publica ahora cartografía y
resultados del Censo 2024 hasta localidad, manzana y entidad mediante su
Visualizador Geográfico oficial. Mantener la fuente anterior haría que el mapa
y la optimización describieran una población desactualizada.

El modelo del proyecto representa demanda rural por localidad. Incorporar las
zonas urbanas del producto 2024 alteraría el alcance del problema y mezclaría
unidades territoriales distintas.

## Decisión

1. La fuente canónica será el archivo oficial
   `Zonas_Localidades_CPV24.pmtiles` publicado por el INE.
2. Se usarán exclusivamente elementos con `TIPO_LOC = LOCALIDAD`.
3. El identificador estable será `GEOM_ID` y el peso poblacional será `n_per`.
4. Los fragmentos de una misma localidad presentes en varias teselas se
   disolverán por `GEOM_ID` antes de crear el punto representativo.
5. La descarga será por rangos y por ventana piloto. El recorte preparado
   registrará URL, ETag, fecha, nivel de tesela, campos y huellas.
6. Valores suprimidos o no numéricos se excluirán con auditoría explícita; no se
   imputará población.
7. El cambio afecta sólo la entrada de demanda. No modifica ESU,
   `EXACT_CONNECTED`, LOS, conectividad ni parámetros radioeléctricos.
8. Las corridas 2024 se producirán en directorios nuevos. Las salidas 2017 se
   conservarán como línea base hasta validar y promover las nuevas.

## Consecuencias

- Cambiarán el número de localidades, sus geometrías, los pesos, los candidatos
  anclados y las métricas finales. Esta variación es esperada y se documentará.
- La ejecución requiere decodificar PMTiles/MVT y añade dependencias pequeñas y
  específicas al entorno `uv` de simulación.
- El manifiesto podrá probar qué edición censal y qué versión remota alimentaron
  cada corrida.
- La interfaz y los informes deberán distinguir resultados 2024 de la línea
  base histórica 2017.

## Alternativas descartadas

- **Renombrar `HABITANTES` como Censo 2024:** falso y no reproducible.
- **Escalar proporcionalmente las cifras 2017:** conserva geometrías antiguas y
  fabrica una distribución que el INE no publicó.
- **Incluir zonas urbanas:** cambia el problema rural y domina los pilotos con
  población fuera del alcance declarado.
- **Descargar los 253 MB completos en cada corrida:** innecesario cuando PMTiles
  permite solicitudes HTTP Range sobre las teselas intersectantes.
