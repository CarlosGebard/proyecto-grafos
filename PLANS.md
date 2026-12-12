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
