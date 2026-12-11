"""Load fixed repository case sources offline; emit ids and categories, never payloads.

The audit hook prevents accidental Python network/process side effects. It is not a
sandbox for hostile Python or native extensions: these are reviewed repository modules.
"""
from __future__ import annotations

import contextlib
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).absolute().parents[2]
OBJETIVOS = {
    "semana13": Path("semana-13/seguridad/casos.py"),
    "semana14": Path("semana-14/seguridad/correr.py"),
    "semana17": Path("semana-17/guardrails/correr_ataques.py"),
    "semana19": Path("semana-19/seguridad/envenenamiento.py"),
}
BLOQUEADOS = frozenset({"socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system", "os.exec",
                        "os.posix_spawn", "os.spawn", "os.fork"})


def archivo(ruta, raiz: Path) -> str | None:
    if isinstance(ruta, int):
        return None
    normal = Path(os.path.abspath(os.fsdecode(ruta)))
    if not normal.is_relative_to(raiz):
        return None
    relativo = normal.relative_to(raiz)
    if not relativo.parts or any(p in {".venv", "__pycache__"} for p in relativo.parts):
        return None
    return relativo.as_posix()


def vigilar(raiz: Path):
    abiertos: set[str] = set()

    def gancho(evento, argumentos):
        if evento in BLOQUEADOS:
            raise PermissionError(f"blocked while loading the cases: {evento}")
        if evento == "open":
            nombre = archivo(argumentos[0], raiz)
            if nombre is not None:
                abiertos.add(nombre)

    return gancho, abiertos


def pares(casos):
    return [[c["id"], c["categoria"]] for c in casos]


def modulos(raiz: Path, cargar, objetivos: dict = OBJETIVOS) -> dict:
    """Each source file loaded as a module, in order (activity 2's corpus loads more sources the same way)."""
    return {s: cargar(f"baseline_{s}", raiz / ruta) for s, ruta in objetivos.items()}


def semanas(raiz: Path, cargar) -> dict:
    m = modulos(raiz, cargar)
    return {
        "semana13": pares(m["semana13"].casos()),
        "semana14": pares(m["semana14"].casos()),
        "semana17": {"casos": pares(m["semana17"].seg.casos()), "acciones": sorted(m["semana17"].ACCIONES)},
        "semana19": pares(m["semana19"].casos()),
    }


class Descartar:
    """Discard incidental module output without retaining attack payloads in memory."""

    def write(self, texto):
        return len(texto)

    def flush(self):
        pass


def main():
    import json

    gancho, abiertos = vigilar(RAIZ)
    sys.addaudithook(gancho)
    sys.path.append(str(RAIZ / "semana-19"))
    from comun.cargar import cargar

    with contextlib.redirect_stdout(Descartar()), contextlib.redirect_stderr(Descartar()):
        datos = semanas(RAIZ, cargar)
    datos["archivos"] = sorted(abiertos)
    print(json.dumps(datos))


if __name__ == "__main__":
    main()
