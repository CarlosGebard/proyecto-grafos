/**
 * Procedencia de la publicación: `version.json` en la raíz del sitio lo
 * escribe `scripts/build-site.sh` (commit, repositorio y fecha). Servida en
 * desarrollo el archivo no existe y la línea del pie no se muestra.
 */

import { publicAsset } from "@/lib/utils";

export type BuildInfo = {
  commit: string;
  built_at: string;
  repository: string;
  commit_url: string;
};

export async function fetchBuildInfo(): Promise<BuildInfo | null> {
  // Siempre revalidar: la red de entrega cachea el archivo y el pie debe mostrar el commit vigente.
  const response = await fetch(publicAsset("/version.json"), { cache: "no-cache" }).catch(() => null);
  return response?.ok ? ((await response.json()) as BuildInfo) : null;
}

/** «commit abc1234 · compilado el 4 dic 2026, 15:30» (hora de Santiago). */
export function describeBuild(info: BuildInfo): string {
  const date = new Intl.DateTimeFormat("es-CL", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "America/Santiago",
  }).format(new Date(info.built_at));
  // Un árbol sin commit (paquete de entrega) declara «sin-commit»: se muestra tal cual.
  const commit = info.commit.length === 40 ? info.commit.slice(0, 7) : info.commit;
  return `commit ${commit} · compilado el ${date}`;
}
