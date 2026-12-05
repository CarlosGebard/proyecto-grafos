# Informe final

Fuente editable: `informe-final.tex`. El PDF de entrega está en
`entregables/informe-final.pdf`. La portada reusa `logo.png` e `imagen.png` de
`propuesta-primera-entrega/`.

Reescrito el 05-12-2026 con el feedback de los profesores
(`docs/comentarios-feedback-03-12.md`). Es autocontenido: resumen, usuario
(Seremi de Transportes y Telecomunicaciones), problema con formulación
matemática, supuestos y limitantes, objetivos con sus tareas, el grafo del
problema, método de solución, verificaciones, resultados comentados con tiempos
de ejecución, conclusiones y comentarios finales; los cambios respecto de las
entregas anteriores y las alternativas descartadas quedan en anexos. Sigue
cubriendo la fase 3 de `docs/algoritmo-conectado.md` (§10): mapeo a
PartialConRBDS, datos de la medición de fase 0 y tabla goloso-contra-exacto.

## Compilar

Tres pasadas (la segunda inserta el índice y la tercera corrige la numeración
de páginas), desde este directorio:

```bash
pdflatex -interaction=nonstopmode informe-final.tex
pdflatex -interaction=nonstopmode informe-final.tex
pdflatex -interaction=nonstopmode informe-final.tex
cp informe-final.pdf entregables/informe-final.pdf
```

Sin TeX Live local, la imagen oficial da el mismo pdfTeX (1.40.29) con el que
se compiló el PDF versionado:

```bash
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD:/w" -w /w/informe texlive/texlive:latest \
  sh -c 'for i in 1 2 3; do pdflatex -interaction=nonstopmode -halt-on-error informe-final.tex; done'
cp informe-final.pdf entregables/informe-final.pdf
```

La compilación debe quedar sin errores ni referencias sin definir
(`grep -E '^!|undefined' informe-final.log` vacío).

## Figuras y números

Las figuras de `figuras/` se dibujan desde los artefactos versionados de los
pilotos; las tablas se llenan a mano con los mismos valores. Para regenerar
las figuras, desde `simulacion/`:

```bash
uv run python docs/report/estructura_grafos.py outputs/biobio outputs/metropolitana outputs/yumbel-criterio
uv run python docs/report/ubicacion_poblacion.py outputs/biobio outputs/metropolitana outputs/yumbel-criterio
uv run python docs/report/figuras_informe.py
```

`docs/report/tiempos_motor.py` (tiempos de la sección 8.5) tarda unos cinco
minutos y conviene correrlo sin otra carga en la máquina. El origen de cada
número está en `trazabilidad-defensa.md` y la lectura de las mediciones en
`simulacion/docs/report/informe-final-medicion.md`.
