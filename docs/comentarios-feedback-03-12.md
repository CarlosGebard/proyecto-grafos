# Feedback del 03-12-2026 (KS y VA) — `docs/Grupo8_feedback-KS-VA.pdf`

Una página, dos bloques: «Feedback KS» (Karol Suchan) y «Feedback VA». Texto
íntegro extraído con `pdftotext` (sin anotaciones PDF). Interpretación de cada
punto y dónde se atendió en `informe/informe-final.tex` (05-12-2026). Los
números de sección son los del informe reescrito.

## Feedback KS

| # | Comentario | Interpretación | Dónde se atendió |
|---|------------|----------------|------------------|
| 1 | Usar de base 'TesisJavierGonzalez' (al ser tesis es ultra extenso, obvio no tan asi) y sobre todo 'SSAP_FPS' en el drive en proyectos pasados | Tomar como modelo de estructura y extensión los informes de proyectos pasados del drive del curso. | **Pendiente del equipo:** esos archivos no están en el repositorio ni en la máquina. El informe sigue las secciones del curso (usuario, problema, objetivos, modelo y método, resultados) y cierra con «Comentarios finales» y dos anexos; falta contrastar la estructura con `SSAP_FPS`. |
| 2 | Seremi regional debe existir (Unidad de Planificación de Conectividad Territorial) | El usuario debe ser una unidad real y verificable. | §2: el usuario es la **Seremi de Transportes y Telecomunicaciones** de la región (una por región; Biobío y Metropolitana con oficina y línea de telecomunicaciones), con fuentes del MTT y SUBTEL. La «Unidad de Planificación de Conectividad Territorial» no aparece en la organización pública del MTT ni de SUBTEL y se retiró (Anexo A). |
| 3 | Primer contacto: Revisar donde realmente están las personas | Antes de reunirse con el usuario, comprobar si los datos de población del modelo representan el lugar donde vive la gente. | §7.1: tamaño de los polígonos de localidad, contraste con la malla GHS-POP (100 m) y experimento de sensibilidad (mover el punto de demanda cambia la cobertura 6,4 / 0,0 / 3,9 p. p.). Limitante L1. |
| 4 | Sección a modo resumen autocontenido (contemplar todos los avances) | Resumen que se entienda sin leer las entregas anteriores y que cubra todo lo avanzado. | §1 reescrito (problema, usuario, modelo, método, resultados con cifras y tiempos, revisión de la población, prototipo y publicación, pendientes). El cuerpo incorpora usuario, problema, objetivos y prototipo (§6.8), que el informe anterior no tenía. |
| 5 | Comentar los resultados | Cada tabla con su lectura. | §8: techo y estados por piloto (8.1), curva por número de antenas (8.2), aporte de cada antena (8.3), goloso contra exacto (8.4), tiempos (8.5). |
| 6 | Incluir tiempos de ejecuciones en resultados | Tiempos del motor y de la corrida. | §8.5: mediana de 7 repeticiones sobre los grafos versionados (`tiempos.json`) y etapas registradas en el manifiesto. |

## Feedback VA

| # | Comentario | Interpretación | Dónde se atendió |
|---|------------|----------------|------------------|
| 1 | Objetivos (específicos) se deben diferenciar de una tarea y deben ser en tiempo infinitivo | Un objetivo dice qué se quiere lograr; una tarea, qué se hace. | §4.2: cinco objetivos específicos en infinitivo (fundamentar, representar, garantizar, medir, hacer trazable), sin pasos de trabajo. |
| 2 | Cada obj tiene una tarea y cada tarea es parte de la metodología | Trazabilidad objetivo → tarea → metodología. | §4.3: tabla con las tareas T1 a T9, la sección de la metodología donde se ejecuta cada una y el supuesto con el que cumple el objetivo. |
| 3 | En vez de resultados -> supuestos, ya que no se ha llevado a cabo aun | Lo que el proyecto todavía no ha contrastado con el usuario se declara como supuesto, no como resultado. | §4.3 (columna «supuesto»), §3.5 (supuestos del modelo S1 a S9) y §2.4 (supuestos sobre el usuario U1 a U4: no ha habido contacto con la Seremi). Los únicos resultados son mediciones del prototipo. |
| 4 | Formulación está muy ambiguo. Debe ser como una función objetivo, por ej.: maximizar o minimizar algo, restricciones matemáticas, etc. | Formulación matemática explícita. | §3.4: programa entero (función objetivo, presupuesto, cobertura, flujo para la conectividad, gateway) y las dos consultas derivadas. |
| 5 | Explicar el modulo como lo vamos a hacer correctamente y no primero lo que no ('porque no usar fuerza bruta' después en vez de antes) | Primero cómo se resuelve; después la comparación con lo descartado. | §6: motivos de la elección (6.2) y motor (6.3) antes de «Costo y comparación con la enumeración completa» (6.4). Las alternativas descartadas pasan al Anexo B. |
| 6 | Que el eje sea los motivos de porque escogimos ciertas cosas y los porque no sean adicionales o se mencionan al hablar de las características de lo que escogimos | El cuerpo argumenta a favor; los «por qué no» van en anexo o dentro de la característica correspondiente. | §6.2 (cuatro motivos), §6.3 (cada pieza con su motivo), Anexo B (ocho alternativas con su motivo de descarte). |
| 7 | Comentarios al final (revisar la estructura de los de proyectos pasados) | Sección de cierre tipo comentarios. | §10 «Comentarios finales» (objetivos, dificultades, material producido con IA, lo que sigue). **Pendiente del equipo:** contrastar los subtítulos con la estructura de `SSAP_FPS`. |
| 8 | Añadir limitantes (cosas que no podemos suponer) | Declarar lo que el modelo no está en condiciones de afirmar. | §3.6: once limitantes L1 a L11, separadas de los supuestos. |
| 9 | Poco grafo, mucho algoritmo(?) | Falta contenido de grafos frente al de algoritmos. | §5 «El grafo del problema»: definición de `G_cov` y `G_conn`, esquema, construcción y estructura medida en los pilotos (densidad, grados, triángulos, agrupamiento, degeneración, línea de vista) con figura. |

## Lectura conjunta

Los comentarios 3 (KS), 3 (VA) y 8 (VA) apuntan a lo mismo: separar lo medido
de lo supuesto. El informe mide sobre artefactos versionados y declara como
supuesto todo lo que dependa del usuario o de datos que el proyecto no tiene.

## Feedback sobre las figuras (05-12-2026)

Sobre la primera versión de las figuras del informe reescrito:

| Figura | Comentario | Cambio |
|--------|------------|--------|
| Ubicación de la población | «Dice puntos rojos cuando son naranja; la información de la figura es difícil de entender; no queda claro cuánta población representando los puntos ni sus tamaños.» | Un solo mapa de ejemplo (Biobío) en vez de tres: puntos **naranjas** con el **área proporcional a la población** y referencias de 25, 100 y 400 hab en la leyenda; cruces azules para el centro de gravedad de la malla. A la derecha, una curva por piloto con el porcentaje de población de la malla que vive a menos de cierta distancia del punto. Pie de figura reescrito. |
| Población de la ventana por estado | «Tiene texto sobre el gráfico y además el gráfico es poco claro; no se entiende qué quiere transmitir.» | Sin rótulos encima de las barras. El techo ya es el borde entre la franja naranja y la gris, así que se retiraron la marca vertical y el texto «techo». Porcentajes dentro de las franjas anchas, total de la ventana a la derecha y la lectura en el pie. |
| Óptimo exacto con m antenas | «También tiene texto sobre el gráfico.» | Sin recuadro de leyenda: rótulo directo a la derecha de cada curva (piloto y valor final); los techos, en línea punteada. |
| Grafo de los pilotos | «Las figuras son muy pequeñas y con mucha información, haciendo difícil discernir la información que quiere comunicar.» | Un solo mensaje: el grafo de enlaces, con los nodos sobre una circunferencia (la posición no es geográfica), tamaño de nodo fijo, antenas elegidas en negro y conteos en el título. Las localidades salieron de la figura; su distancia a las candidatas y la extensión de éstas pasaron al texto (§5.3 y §8.1). |

Regla para las próximas figuras: un mensaje por figura, ningún texto encima de
los datos, colores nombrados en el pie tal como se ven, y símbolos cuyo tamaño
sea proporcional a la magnitud con referencias en la leyenda.

## Pendiente del equipo

- Revisar la estructura contra `SSAP_FPS` y `TesisJavierGonzalez` (drive del
  curso) y ajustar los subtítulos de «Comentarios finales» si difieren.
- Confirmar en el texto de «Comentarios finales» (§10) lo que el equipo quiere
  afirmar sobre el uso de asistentes de IA: describe los controles que existen
  en el repositorio, no una revisión que alguien haya hecho todavía.
- Primera reunión con la Seremi: validar o corregir los supuestos U1 a U4.
- Decidir si conviene repartir la población de cada localidad en varios puntos
  (limitante L1) antes de usar el prototipo con el usuario.

## Mediciones creadas para atender el feedback

`simulacion/docs/report/informe-final-medicion.md` describe los cuatro scripts
(`estructura_grafos.py`, `tiempos_motor.py`, `ubicacion_poblacion.py`,
`figuras_informe.py`) y los JSON que escriben en cada piloto versionado.
