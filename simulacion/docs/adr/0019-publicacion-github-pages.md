# ADR 0019: publicación en GitHub Pages con procedencia verificable

## Contexto

La entrega del Proyecto Semestral exige el informe final en PDF, el código
fuente y un README con acceso al software desplegado en la web, de modo que se
pueda confirmar que el sitio corresponde al código entregado; además el
software se presenta funcionando en la web. No existía despliegue: el README
sólo documentaba un túnel temporal de Cloudflare. Coexisten dos front-ends:
la app Next.js «Red Austral» (`web/`, compilada con `output: "standalone"`,
que exige un servidor Node) y el visor 3D estático
(`simulacion/web-conectividad/`, que lee `../outputs/<piloto>/`). GitHub
Pages es el único alojamiento alcanzable sin cuentas nuevas, y en el
repositorio del grupo la cuenta que publica no es administradora: allí no
puede habilitarse Pages.

## Decisión

1. **Un sitio estático**, ensamblado por `scripts/build-site.sh`: la app
   Next.js en la raíz —export estática (`output: "export"`), con `basePath`
   fijado al compilar mediante `NEXT_PUBLIC_BASE_PATH`—, el visor 3D en
   `/web-conectividad/` con las corridas versionadas en `/outputs/<piloto>/`
   (el visor resuelve `../outputs/` sin cambios) y `version.json` en la raíz
   con commit, repositorio y fecha de la compilación.
2. **Procedencia visible**: ambas aplicaciones leen `version.json` al cargar
   y muestran al pie «Código fuente: <repositorio> · commit <sha> ·
   compilado el <fecha>», con enlace al commit. Servidas en desarrollo el
   archivo no existe y la línea no se muestra.
3. **Publicación por GitHub Actions**: `.github/workflows/publicar.yml` es un
   flujo reutilizable (`workflow_call`) que descarga el código fuente en una
   ref, ejecuta `scripts/build-site.sh` y despliega en el Pages del
   repositorio que lo invoca. Lo invoca `not-narleeek/proyecto-grafos`
   (cuenta con Pages habilitado), a mano o cada madrugada, siempre desde
   `main` de `CarlosGebard/proyecto-grafos`.
4. **Empaquetado verificado**: `scripts/package-delivery.py` lee
   `version.json` del sitio y se niega a armar la entrega si el sitio no se
   compiló desde el commit que se empaqueta; después comprueba blob por blob
   que `codigo/` reproduce el árbol del commit.
5. **Endurecimiento del flujo**: acciones fijadas por SHA, permisos mínimos
   (`contents: read`, `actions: read`, `pages: write`, `id-token: write`),
   sin caché en la publicación y `persist-credentials: false`.

## Consecuencias

- URLs: <https://not-narleeek.github.io/proyecto-grafos/> (Red Austral) y
  <https://not-narleeek.github.io/proyecto-grafos/web-conectividad/>
  (visor 3D). El sitio se publica desde `main`; una publicación posterior a
  la entrega se distingue por el commit del pie.
- La app ya no se sirve con `npm start` (no hay servidor): `npm run build`
  deja el sitio en `web/out/`, servible como archivos estáticos. `npm run
  dev` no cambia.
- `next/image` se publica sin optimización (`images.unoptimized`) y las
  rutas de `public/` pasan por `publicAsset()` para respetar el `basePath`.
- `scripts/build-site.sh` también corre desde el paquete de entrega, que no
  trae `.git`: publica los pilotos que declara `zones.js` y, sin commit, el
  pie enlaza al repositorio en vez de a un commit.
- Si el repositorio del grupo habilita Pages (Settings → Pages → Source:
  GitHub Actions), el mismo flujo se lanza desde su pestaña Actions.
- `SHP.rar` (objeto de Git LFS) y los documentos fuente de terceros de
  `simulacion/data/` no van en el paquete de entrega; `REVISION.txt` lo
  declara con la URL de descarga del primero.
