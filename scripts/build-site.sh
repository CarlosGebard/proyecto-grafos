#!/usr/bin/env bash
# Ensambla el sitio estático que se publica en GitHub Pages (ADR 0019):
#
#   <dest>/                    app Next.js «Red Austral», exportada como estática
#   <dest>/web-conectividad/   visor 3D estático
#   <dest>/outputs/<piloto>/   corridas versionadas que lee el visor (../outputs/)
#   <dest>/version.json        commit, repositorio y fecha de esta compilación
#
# Uso: scripts/build-site.sh [DEST] [BASE_PATH]
#   DEST       directorio de salida (por defecto `site/` en la raíz del repositorio)
#   BASE_PATH  subdirectorio de publicación con barra inicial (p. ej. /proyecto-grafos);
#              vacío publica en la raíz del dominio
# Entorno (los define el workflow de Actions; en local toman su valor por defecto):
#   SITE_COMMIT      commit compilado (git rev-parse HEAD; «sin-commit» fuera de un clon)
#   SITE_REPOSITORY  URL del repositorio del código fuente (por defecto, el del proyecto)
#   SITE_RUN_URL     ejecución que compiló el sitio (vacío en local)
set -euo pipefail

readonly ROOT=$(cd "$(dirname "$0")/.." && pwd)
dest=${1:-"$ROOT/site"}
[[ "$dest" == /* ]] || dest="$PWD/$dest"
readonly DEST=$dest
readonly BASE_PATH=${2:-}
readonly COMMIT=${SITE_COMMIT:-$(git -C "$ROOT" rev-parse HEAD 2>/dev/null || echo sin-commit)}
readonly RUN_URL=${SITE_RUN_URL:-}
readonly SITE_REPOSITORY=${SITE_REPOSITORY:-https://github.com/CarlosGebard/proyecto-grafos}

# El destino se reemplaza sólo si está vacío o es un ensamblado anterior.
if [[ -d "$DEST" && -n "$(ls -A "$DEST")" && ! -f "$DEST/version.json" ]]; then
  echo "build-site.sh: $DEST no está vacío ni es un ensamblado anterior; elige otro DEST" >&2
  exit 1
fi

cd "$ROOT/web"
# Instala sólo si hace falta: en Actions es la primera vez; en local se reutiliza.
# npm escribe .package-lock.json al terminar, así que una instalación interrumpida se repite.
[[ -f node_modules/.package-lock.json ]] || npm ci
NEXT_PUBLIC_BASE_PATH="$BASE_PATH" npm run build

rm -rf "$DEST"
mkdir -p "$DEST/web-conectividad" "$DEST/outputs"
cp -R out/. "$DEST/"
# El visor lee ../outputs/<piloto>/ para cada `directory` de zones.js: ésas se publican.
for pilot in $(grep -oE 'directory: "[^"]+"' "$ROOT/simulacion/web-conectividad/zones.js" | cut -d'"' -f2); do
  cp -R "$ROOT/simulacion/outputs/$pilot" "$DEST/outputs/"
done
cp -R "$ROOT/simulacion/web-conectividad/." "$DEST/web-conectividad/"

# Fuera de un clon no hay commit: el enlace lleva al repositorio.
commit_url="$SITE_REPOSITORY"
if [[ "$COMMIT" =~ ^[0-9a-f]{40}$ ]]; then commit_url+="/commit/$COMMIT"; fi
{
  printf '{\n  "commit": "%s",\n' "$COMMIT"
  printf '  "built_at": "%s",\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  printf '  "repository": "%s",\n' "$SITE_REPOSITORY"
  printf '  "commit_url": "%s",\n' "$commit_url"
  printf '  "run_url": "%s"\n}\n' "$RUN_URL"
} > "$DEST/version.json"

echo "Sitio ensamblado en $DEST"
echo "  base_path: '${BASE_PATH}'"
echo "  commit:    $COMMIT"
echo "  archivos:  $(find "$DEST" -type f | wc -l)"
