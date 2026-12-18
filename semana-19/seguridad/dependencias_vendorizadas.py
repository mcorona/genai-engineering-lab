"""List the tracked distributions shipped in vendor folders for the H8 scan.

Each Lambda asset has its own dependency graph. Write one requirements.txt per vendor folder under a fresh
output directory. Do not import packages or use build artifacts as evidence of what the repository ships.
"""
from __future__ import annotations

import argparse
import re
import subprocess
from email.parser import HeaderParser
from pathlib import Path


def _pin(metadata: Path) -> str:
    carpeta = metadata.parent.name
    cabeceras = HeaderParser().parsestr(metadata.read_text(encoding="utf-8"))
    nombres = cabeceras.get_all("Name", [])
    versiones = cabeceras.get_all("Version", [])
    if len(nombres) != 1 or len(versiones) != 1:
        raise ValueError(f"{carpeta}: expected one Name and one Version")
    nombre, version = nombres[0], versiones[0]
    if not re.fullmatch(r"[a-zA-Z0-9]+(?:[-_.][a-zA-Z0-9]+)*", nombre) or not re.fullmatch(
            r"[0-9][a-zA-Z0-9]*(?:[.+_-][a-zA-Z0-9]+)*", version):
        raise ValueError(f"{carpeta}: invalid pin")
    if carpeta.lower() != f"{nombre.replace('-', '_')}-{version}.dist-info".lower():
        raise ValueError(f"{carpeta}: pin differs from directory")
    return f"{nombre}=={version}"


def _metadatos(raiz: Path) -> list[Path]:
    resultado = subprocess.run(["git", "-C", str(raiz), "ls-files", "-z", "--", "*.dist-info/*"],
                               capture_output=True, check=True)
    archivos = {Path(r) for r in resultado.stdout.decode("utf-8").split("\0") if r}
    carpetas = {p.parent for p in archivos if p.parent.suffix == ".dist-info" and p.parent.parent.name == "vendor"}
    rutas = []
    for carpeta in sorted(carpetas):
        relativa = carpeta / "METADATA"
        ruta = raiz / relativa
        if relativa not in archivos or ruta.resolve() != ruta or not ruta.is_file():
            raise ValueError("Missing or linked vendor metadata")
        rutas.append(ruta)
    return rutas


def listar(raiz: Path) -> dict[str, list[str]]:
    """Vendor directory (relative to raiz, POSIX) -> sorted pins."""
    raiz = raiz.resolve(strict=True)
    listas: dict[str, list[str]] = {}
    for metadata in _metadatos(raiz):
        clave = metadata.parent.parent.relative_to(raiz).as_posix()
        if not re.fullmatch(r"[a-zA-Z0-9_./-]+", clave):
            raise ValueError("Invalid vendor path")
        listas.setdefault(clave, []).append(_pin(metadata))
    return {clave: sorted(pines) for clave, pines in listas.items()}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--salida", "--output", required=True, type=Path)
    p.add_argument("--raiz", "--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = p.parse_args(argv)
    listas = listar(args.raiz)
    args.salida.mkdir(mode=0o700)
    for clave, pines in listas.items():
        destino = args.salida / clave / "requirements.txt"
        destino.parent.mkdir(parents=True)
        with destino.open("x", encoding="utf-8") as archivo:
            archivo.writelines(f"{pin}\n" for pin in pines)
        print(destino)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
