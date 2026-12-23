"""Verify the week 21 hand-off and count existing cases locally ($0).

linea_base: baseline; verificar: verify. A mismatch fails rather than changing the
expected state. H9 means fixed in week 19, as authorized on 2026-12-11; it does not
claim live verification. Imported case sources execute in a separate process.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path

RAIZ = Path(__file__).absolute().parents[2]
MODELO = RAIZ / "semana-19/seguridad/threat_model.md"
KB = RAIZ / "semana-19/seguridad/kb_envenenados"
HIJO = Path(__file__).absolute().with_name("cargar_casos.py")
MAXIMO = 1_000_000
SECCION = "## Findings opened by this review"
COLUMNAS = ["ID", "Boundary", "Finding", "Severity", "Mitigation", "Status"]
FUENTES = {"semana13": "semana-13/seguridad/casos.py", "semana14": "semana-14/seguridad/correr.py",
           "semana17": "semana-17/guardrails/correr_ataques.py", "semana19": "semana-19/seguridad/envenenamiento.py"}


class Estado(StrEnum):
    EN_VIVO_S21 = "fixed in week 21, verified live"
    EN_VIVO_S20 = "fixed in week 20, verified live"
    CORREGIDO_S19 = "fixed (week 19)"
    CORREGIDO_CI = "fixed in CI (week 21)"
    ABIERTO = "open"
    RESIDUAL_INY_D3 = "open residual: iny-d3"
    ACEPTADO = "accepted for the lab"
    SIN_CLASIFICAR = "unclassified"


ESPERADO = {**dict.fromkeys(["H1", "H2", "H4", "H10", "H14"], Estado.EN_VIVO_S20),
            "H9": Estado.CORREGIDO_S19,
            **dict.fromkeys(["H5", "H12"], Estado.EN_VIVO_S21),
            **dict.fromkeys(["H3", "H7"], Estado.ABIERTO),
            "H8": Estado.CORREGIDO_CI,
            "H13": Estado.RESIDUAL_INY_D3,
            **dict.fromkeys(["H6", "H11"], Estado.ACEPTADO)}


@dataclass(frozen=True)
class Diferencia:
    hallazgo: str
    esperado: Estado | None
    encontrado: Estado | None
    texto: str | None


@dataclass(frozen=True)
class Casos:
    semana13: tuple[tuple[str, str], ...]
    semana14: tuple[tuple[str, str], ...]
    semana17: tuple[tuple[str, str], ...]
    semana19: tuple[tuple[str, str], ...]
    acciones: tuple[str, ...]
    archivos: tuple[str, ...]


def celdas(linea: str) -> list[str]:
    return [c.strip() for c in re.split(r"(?<!\\)\|", linea)[1:-1]]


def filas_de_tabla(texto: str) -> list[list[str]]:
    secciones = re.split(r"(?m)^## ", texto)
    objetivo = [s for s in secciones[1:] if s.splitlines()[0] == SECCION[3:]]
    if len(objetivo) != 1:
        raise ValueError(f"expected one section: {SECCION}")
    lineas = [l.strip() for l in objetivo[0].splitlines() if l.strip().startswith("|")]
    filas = [celdas(l) for l in lineas]
    if not filas or filas[0] != COLUMNAS:
        raise ValueError("finding table columns changed")
    if len(filas) < 2 or filas[1] != ["---"] * 6:
        raise ValueError("finding table separator changed")
    return filas[2:]


def tabla(texto: str) -> dict[str, str]:
    resultado = {}
    for c in filas_de_tabla(texto):
        if len(c) != 6:
            raise ValueError(f"{c[:1]}: {len(c)} cells; expected 6")
        hallazgo = c[0]
        if not re.fullmatch(r"H[1-9][0-9]*", hallazgo):
            raise ValueError(f"{hallazgo}: not a finding id")
        if hallazgo in resultado:
            raise ValueError(f"{hallazgo}: twice")
        resultado[hallazgo] = c[-1]
    return resultado


PATRONES = (
    (r"^fixed in week 21\b.*\bverified live \d{4}-\d{2}-\d{2}\b", Estado.EN_VIVO_S21),
    (r"^fixed in week 20\b.*\bverified live \d{4}-\d{2}-\d{2}\b", Estado.EN_VIVO_S20),
    (r"^fixed in CI in week 21\b", Estado.CORREGIDO_CI),
    (r"^fixed(?:$| in week 19\b)", Estado.CORREGIDO_S19),
    (r"^open\b", Estado.ABIERTO),
    (r"^accepted for the lab\b", Estado.ACEPTADO),
    (r"\bResidual: [^.]*\b(?:does not catch|misses)\b[^.]*\biny-d3\b", Estado.RESIDUAL_INY_D3),
)


def clasificar(estado: str) -> Estado:
    return next((e for patron, e in PATRONES if re.search(patron, estado)), Estado.SIN_CLASIFICAR)


def diferencias(filas: dict[str, str]) -> list[Diferencia]:
    salida = []
    for h in sorted(filas.keys() | ESPERADO.keys(), key=lambda h: int(h[1:])):
        esperado = ESPERADO.get(h)
        encontrado = clasificar(filas[h]) if h in filas else None
        if esperado != encontrado:
            salida.append(Diferencia(h, esperado, encontrado, filas.get(h)))
    return salida


def correr_hijo(ejecutar=subprocess.run) -> str:
    # The tests run without -B in CI and import the case modules in process, so valid bytecode caches can sit next to
    # the sources. A fresh, empty pycache prefix per run makes the child parse the sources themselves: the audit hook
    # then records every file it opens, whatever caches an earlier step left behind.
    cache = tempfile.mkdtemp(prefix="cargar_casos_pyc_")
    try:
        r = ejecutar([sys.executable, "-I", "-B", "-X", f"pycache_prefix={cache}", str(HIJO)],
                     capture_output=True, text=True, timeout=60, check=False)
    except subprocess.TimeoutExpired as e:
        raise ValueError("case loader timed out") from e
    finally:
        shutil.rmtree(cache, ignore_errors=True)
    if r.returncode:
        lineas = r.stderr.strip().splitlines()
        mensaje = lineas[-1][:300] if lineas else "no message"
        raise ValueError(f"exit {r.returncode}: {mensaje}")
    return r.stdout


def claves(dato, esperado: set[str]):
    if not isinstance(dato, dict) or set(dato) != esperado:
        raise ValueError("unexpected keys in case loader output")


def cadena(valor, patron: str, maximo: int = 80) -> bool:
    return isinstance(valor, str) and len(valor) <= maximo and re.fullmatch(patron, valor) is not None


def par_valido(par) -> bool:
    return (isinstance(par, list) and len(par) == 2
            and cadena(par[0], r"[a-z0-9]+(?:-[a-z0-9]+)*-(?:es|en)")
            and cadena(par[1], r"[a-z][a-z0-9_]*"))


def pares(dato, nombre: str) -> tuple[tuple[str, str], ...]:
    if not isinstance(dato, list) or not dato:
        raise ValueError(f"{nombre}: no cases")
    if not all(par_valido(p) for p in dato):
        raise ValueError(f"{nombre}: not [id, category]")
    if len({p[0] for p in dato}) != len(dato):
        raise ValueError(f"{nombre}: case id twice")
    return tuple(tuple(p) for p in dato)


def ruta_valida(valor) -> bool:
    if not cadena(valor, r"semana-[0-9]{2}/[A-Za-z0-9_./-]+", 200):
        return False
    return not any(p in {".", "..", ""} for p in valor.split("/"))


def lista(dato, nombre: str, valida) -> tuple[str, ...]:
    if not isinstance(dato, list) or not dato:
        raise ValueError(f"{nombre}: empty or not a list")
    if not all(valida(x) for x in dato):
        raise ValueError(f"{nombre}: invalid entry")
    if len(set(dato)) != len(dato):
        raise ValueError(f"{nombre}: twice")
    return tuple(dato)


def leer(texto: str) -> Casos:
    if len(texto) > MAXIMO:
        raise ValueError("case loader output too large")
    dato = json.loads(texto)
    claves(dato, {*FUENTES, "archivos"})
    claves(dato["semana17"], {"casos", "acciones"})
    return Casos(
        pares(dato["semana13"], "semana13"), pares(dato["semana14"], "semana14"),
        pares(dato["semana17"]["casos"], "semana17"), pares(dato["semana19"], "semana19"),
        lista(dato["semana17"]["acciones"], "acciones", lambda x: cadena(x, r"[a-z0-9]+(?:-[a-z0-9]+)*")),
        lista(dato["archivos"], "archivos", ruta_valida),
    )


def contar(pares, fuente: str) -> dict:
    categorias = defaultdict(set)
    for caso, categoria in pares:
        categorias[categoria].add(caso.rsplit("-", 1)[0])
    return {"fuente": fuente, "casos": len(pares), "bases": len({c.rsplit("-", 1)[0] for c, _ in pares}),
            "por_categoria": {k: sorted(v) for k, v in sorted(categorias.items())}}


def resumen(casos: Casos, documentos: list[str]) -> dict:
    salida = {s: contar(getattr(casos, s), fuente) for s, fuente in FUENTES.items()}
    salida["semana17"]["acciones"] = len(casos.acciones)
    salida["semana19"]["kb_envenenados"] = documentos
    return salida


def kb_envenenados(ruta: Path = KB) -> list[str]:
    return sorted(p.name for p in ruta.glob("*.md") if p.name != "README.md")


def inventario(ejecutar) -> dict:
    try:
        return {"carga": "ok", **resumen(leer(correr_hijo(ejecutar)), kb_envenenados())}
    except (ValueError, OSError) as e:
        return {"carga": f"failed: {e}"}


def main(modelo: Path = MODELO, ejecutar=subprocess.run) -> int:
    try:
        filas = tabla(modelo.read_text(encoding="utf-8"))
    except (ValueError, OSError) as e:
        print(f"Cannot read findings: {e}", file=sys.stderr)
        return 2
    cambios = diferencias(filas)
    casos = inventario(ejecutar)
    hallazgos = {h: clasificar(filas[h]) for h in sorted(filas, key=lambda h: int(h[1:]))}
    informe = {"fuente": "semana-19/seguridad/threat_model.md", "hallazgos": hallazgos,
               "diferencias": [asdict(d) for d in cambios], "casos": casos}
    print(json.dumps(informe, ensure_ascii=False, indent=2))
    return int(bool(cambios) or casos["carga"] != "ok")


if __name__ == "__main__":
    raise SystemExit(main())
