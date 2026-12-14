#!/usr/bin/env python3
"""Arma la carpeta comprimida de entrega del Proyecto Semestral.

Contenido (una sola carpeta en la raíz del zip):

    README.md          el README.md del repositorio: cómo usar el software y
                       cómo acceder al sitio desplegado
    informe-final.pdf  copia del PDF definitivo bajo informe/entregables/
    REVISION.txt       commit empaquetado, sitio desplegado y exclusiones
    codigo/            árbol completo del commit, salvo lo declarado en
                       REVISION.txt

Antes de escribir el paquete comprueba que el sitio desplegado se compiló
desde el mismo commit que se empaqueta (lee su version.json); si no coincide,
falla y explica qué hacer. Uso, desde la raíz del repositorio:

    python3 scripts/package-delivery.py [COMMIT]
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import stat
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "https://github.com/CarlosGebard/proyecto-grafos"
SITE = "https://not-narleeek.github.io/proyecto-grafos/"
README = "README.md"
REPORT = "informe/entregables/Grafos_y_Algoritmos___Informe.pdf"
LFS_POINTER = b"version https://git-lfs.github.com/spec/v1"
LFS_MEDIA = "https://media.githubusercontent.com/media/CarlosGebard/proyecto-grafos"
# Documentos fuente de terceros (54 MB): ningún código los lee.
THIRD_PARTY_DOCS = "simulacion/data"
FOLDER = "proyecto-grafos-entrega"

LFS_REASON = "Apuntador de Git LFS (el archivo real no está en git)"
DOCS_REASON = "Documento fuente de terceros (ningún código lo lee)"


def git(*args: str) -> bytes:
    return subprocess.run(
        ["git", "-C", str(ROOT), *args], check=True, capture_output=True
    ).stdout


@dataclass(frozen=True)
class Blob:
    mode: int
    oid: str
    size: int
    path: str


def blobs(commit: str) -> list[Blob]:
    """Todos los blobs del commit, en el orden de git."""
    entries = []
    for record in git("ls-tree", "-r", "-l", "-z", commit).split(b"\0"):
        if record:
            meta, path = record.split(b"\t", 1)
            mode, kind, oid, size = meta.decode().split()
            assert kind == "blob"
            entries.append(Blob(int(mode, 8), oid, int(size), path.decode()))
    return entries


def contents(blobs_: list[Blob]) -> dict[str, bytes]:
    """Contenido de cada blob por oid, con un solo proceso de git."""
    stream = io.BytesIO(
        subprocess.run(
            ["git", "-C", str(ROOT), "cat-file", "--batch"],
            input="".join(f"{b.oid}\n" for b in blobs_).encode(),
            check=True,
            capture_output=True,
        ).stdout
    )
    data = {}
    for b in blobs_:
        oid, _, size = stream.readline().split()
        assert oid.decode() == b.oid
        data[b.oid] = stream.read(int(size))
        stream.read(1)  # salto de línea tras cada blob
    return data


def blob_oid(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def excluded_by(blob: Blob, data: bytes) -> str | None:
    """Motivo por el que un blob no va en el paquete; None si sí va."""
    if data.startswith(LFS_POINTER):
        return LFS_REASON
    if blob.path.startswith(f"{THIRD_PARTY_DOCS}/") and blob.path.endswith(".pdf"):
        return DOCS_REASON
    return None


def permissions(mode: int) -> int:
    """Permisos Unix de la cabecera del zip: el enlace simbólico, tal cual."""
    if stat.S_ISLNK(mode):
        return 0o777
    return 0o755 if mode & 0o111 else 0o644


def deployed_version() -> dict:
    try:
        with urllib.request.urlopen(f"{SITE}version.json", timeout=30) as response:
            return json.load(response)
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        sys.exit(
            f"No se pudo leer {SITE}version.json ({error}).\n"
            "El paquete exige que el sitio desplegado esté en línea."
        )


def revision(commit: str, excluded: dict[str, list[Blob]], site: dict) -> str:
    lines = [
        "Paquete de entrega — Optimización de Cobertura Territorial mediante Grafos",
        "Proyecto Semestral de Grafos y Algoritmos (prof. Karol Suchan)",
        "",
        f"Repositorio público : {REPOSITORY}",
        "Rama                : main",
        f"Commit              : {commit}",
        f"Fecha del commit    : {git('show', '-s', '--format=%ci', commit).decode().strip()}",
        f"Autor del commit    : {git('show', '-s', '--format=%an', commit).decode().strip()}",
        "",
        f"Sitio desplegado    : {SITE}",
        f"                      (visor 3D: {SITE}web-conectividad/)",
        f"Compilado desde     : {site['commit']} el {site['built_at']}",
        f"Ejecución           : {site['run_url'] or 'compilación local'}",
        "",
        "Contenido",
        "  README.md          el README.md del repositorio (idéntico a codigo/README.md)",
        f"  informe-final.pdf  copia de {REPORT}",
        "  REVISION.txt       este archivo",
        "  codigo/            árbol del commit, sin lo siguiente:",
    ]
    for reason, members in excluded.items():
        lines.append(f"    - {reason}:")
        lines.extend(f"        {b.path}" for b in members)
    lfs = excluded.get(LFS_REASON, [None])[0]
    if lfs:
        pointer = dict(
            line.split(" ", 1)
            for line in contents([lfs])[lfs.oid].decode().splitlines()[1:]
        )
        size_mb = round(int(pointer["size"]) / 1_000_000)
        lines += [
            "",
            f"El archivo de datos se descarga de Git LFS ({size_mb} MB):",
            f"  {LFS_MEDIA}/{commit}/{lfs.path}",
            f"  sha256 {pointer['oid'].removeprefix('sha256:')}",
        ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("commit", nargs="?", default="HEAD")
    args = parser.parse_args()
    commit = git("rev-parse", "--verify", f"{args.commit}^{{commit}}").decode().strip()

    site = deployed_version()
    if site["commit"] != commit:
        sys.exit(
            f"El sitio desplegado se compiló desde {site['commit']}, no desde {commit}.\n"
            "Vuelve a publicar (Actions → Publicar sitio → Run workflow) y repite. Si acabas de "
            "publicar, espera: la red de entrega de Pages sirve el version.json anterior hasta 10 minutos."
        )
    if site["repository"] != REPOSITORY:
        sys.exit(f"El sitio declara otro repositorio: {site['repository']}")

    entries = blobs(commit)
    data = contents(entries)
    by_path = {b.path: data[b.oid] for b in entries}
    readme = by_path[README]
    if SITE.encode() not in readme:
        sys.exit(f"{README} no contiene la URL del sitio desplegado ({SITE})")

    excluded: dict[str, list[Blob]] = {}
    kept = []
    for blob in entries:
        reason = excluded_by(blob, data[blob.oid])
        if reason:
            excluded.setdefault(reason, []).append(blob)
        else:
            kept.append(blob)

    stamp = datetime.fromtimestamp(
        int(git("show", "-s", "--format=%ct", commit)), UTC
    ).timetuple()[:6]
    target = ROOT / "dist" / f"entrega-final-{commit[:7]}.zip"
    target.parent.mkdir(exist_ok=True)
    members = [
        (f"{FOLDER}/{README}", 0o100644, readme),
        (f"{FOLDER}/informe-final.pdf", 0o100644, by_path[REPORT]),
        (f"{FOLDER}/REVISION.txt", 0o100644, revision(commit, excluded, site).encode()),
    ]
    members += [(f"{FOLDER}/codigo/{b.path}", b.mode, data[b.oid]) for b in kept]
    with zipfile.ZipFile(target, "w") as archive:
        for name, mode, payload in members:
            info = zipfile.ZipInfo(name, date_time=stamp)
            info.external_attr = (mode | permissions(mode)) << 16
            archive.writestr(info, payload, compress_type=zipfile.ZIP_DEFLATED)

    # El paquete recién escrito debe reproducir el árbol del commit, blob por blob.
    prefix = f"{FOLDER}/codigo/"
    with zipfile.ZipFile(target) as archive:
        for blob in kept:
            if blob_oid(archive.read(prefix + blob.path)) != blob.oid:
                sys.exit(f"{blob.path} no coincide con el commit")
        if archive.read(f"{FOLDER}/informe-final.pdf") != by_path[REPORT]:
            sys.exit("informe-final.pdf no coincide con el del commit")

    print(revision(commit, excluded, site))
    print(
        f"Paquete: {target.relative_to(ROOT)} "
        f"({target.stat().st_size // 1_000_000} MB, {len(members)} archivos)"
    )


if __name__ == "__main__":
    main()
