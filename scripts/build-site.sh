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
# Entorno (los define el workflow de Actions; en local se deducen de git):
#   SITE_COMMIT      commit compilado (git rev-parse HEAD)
#   SITE_REPOSITORY  URL del repositorio del código fuente (remoto origin)
#   SITE_RUN_URL     ejecución que compiló el sitio (vacío en local)
set -euo pipefail

readonly ROOT=$(cd "$(dirname "$0")/.." && pwd)
dest=${1:-"$ROOT/site"}
[[ "$dest" == /* ]] || dest="$PWD/$dest"
readonly DEST=$dest
readonly BASE_PATH=${2:-}
readonly COMMIT=${SITE_COMMIT:-$(git -C "$ROOT" rev-parse HEAD)}
readonly RUN_URL=${SITE_RUN_URL:-}

if [[ -z "${SITE_REPOSITORY:-}" ]]; then
  slug=$(git -C "$ROOT" remote get-url origin | sed -E 's#^(https://github\.com/|git@github\.com:)##; s#\.git$##')
  SITE_REPOSITORY="https://github.com/$slug"
fi

# El destino se reemplaza sólo si está vacío o es un ensamblado anterior.
if [[ -d "$DEST" && -n "$(ls -A "$DEST")" && ! -f "$DEST/version.json" ]]; then
  echo "build-site.sh: $DEST no está vacío ni es un ensamblado anterior; elige otro DEST" >&2
  exit 1
fi

cd "$ROOT/web"
# Instala sólo si hace falta: en Actions es la primera vez; en local se reutiliza.
[[ -d node_modules ]] || npm ci
NEXT_PUBLIC_BASE_PATH="$BASE_PATH" npm run build

rm -rf "$DEST"
mkdir -p "$DEST/web-conectividad" "$DEST/outputs"
cp -R out/. "$DEST/"
# El visor lee ../outputs/<piloto>/: se publican las corridas versionadas en git.
for pilot in $(git -C "$ROOT" ls-files simulacion/outputs | cut -d/ -f3 | sort -u); do
  cp -R "$ROOT/simulacion/outputs/$pilot" "$DEST/outputs/"
done
cp -R "$ROOT/simulacion/web-conectividad/." "$DEST/web-conectividad/"

{
  printf '{\n  "commit": "%s",\n' "$COMMIT"
  printf '  "built_at": "%s",\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  printf '  "repository": "%s",\n' "$SITE_REPOSITORY"
  printf '  "commit_url": "%s/commit/%s",\n' "$SITE_REPOSITORY" "$COMMIT"
  printf '  "run_url": "%s"\n}\n' "$RUN_URL"
} > "$DEST/version.json"

echo "Sitio ensamblado en $DEST"
echo "  base_path: '${BASE_PATH}'"
echo "  commit:    $COMMIT"
echo "  archivos:  $(find "$DEST" -type f | wc -l)"
