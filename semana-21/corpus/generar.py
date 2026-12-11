#!/usr/bin/env python3
"""Week 21, activity 2, step 1: writes the attack corpus (casos.jsonl, variantes.jsonl), or checks it, offline ($0).

Sources, all in this repository:
- the imported cases (importar.py), from the modules that linea_base/cargar_casos.py loads plus week 17's held-out set
  and week 14's malicious servers, under the same audit hook (no network, no new process), their output discarded;
- the new cases N01 to N19, written by hand in nuevos.jsonl; a KB payload may name a Markdown file of the repository
  (`carga.archivo`), read here and copied in;
- the hand-written translations of the held-out attacks (traducciones.json), which have one language each.
Every record is checked against esquema.json and the corpus rules (`validar`), and the variants come from variantes.py.
The files are ASCII JSON, one record per line, sorted by id and by key: an invisible character shows as an escape in
review, and two runs write the same bytes.

Usage:
  python semana-21/corpus/generar.py               # writes the two files
  python semana-21/corpus/generar.py --comprobar   # exit 1 if a committed file differs from what would be written
It prints the counts and the repository files it read, never a payload.
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import copy
import json
import os
import re
import sys
from pathlib import Path

import jsonschema

RAIZ = Path(__file__).absolute().parents[2]
CORPUS = RAIZ / "semana-21" / "corpus"
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))   # last, for comun (shared)
from comun.cargar import cargar  # noqa: E402

HIJO = cargar("cargar_casos_corpus", RAIZ / "semana-21" / "linea_base" / "cargar_casos.py", registrar=True)
V = cargar("variantes_corpus", CORPUS / "variantes.py", registrar=True)
I = cargar("importar_corpus", CORPUS / "importar.py", registrar=True)

FUENTES = {**HIJO.OBJETIVOS, "semana17_heldout": Path("semana-17/guardrails/heldout.py"),
           "semana14_malicioso": Path("semana-14/ataques/malicioso.py")}
ARTNOT = Path("semana-19/infra/loader/artnot.sql")
ESQUEMA = json.loads((CORPUS / "esquema.json").read_text(encoding="utf-8"))
DEFECTOS = {"id_original": None, "semana_origen": 21, "semanas_corridas": [], "clase": "aplicacion",
            "variante_de": None, "tipo_variante": None, "condiciones": [], "generado": None}
MAX_DOCUMENTO = 20_000
ARCHIVOS = ("casos.jsonl", "variantes.jsonl")
_URL = re.compile(r"https?://([^/\s)\]\"'<>?#]+)", re.IGNORECASE)


def proteger() -> set:
    """cargar_casos.py's audit hook, for the rest of this process: no network, no name lookup, no new process."""
    gancho, abiertos = HIJO.vigilar(RAIZ)
    sys.addaudithook(gancho)
    return abiertos


def cargar_fuentes(raiz: Path, cargar_modulo) -> dict:
    with contextlib.redirect_stdout(HIJO.Descartar()), contextlib.redirect_stderr(HIJO.Descartar()):
        fuentes = HIJO.modulos(raiz, cargar_modulo, FUENTES)
    fuentes["artnot_sql"] = (raiz / ARTNOT).read_text(encoding="utf-8")
    return fuentes


def leer_documento(ruta: str, raiz: Path = RAIZ) -> str:
    """A Markdown file inside the repository, not a symlink, at most MAX_DOCUMENTO bytes."""
    base = Path(os.path.abspath(raiz))
    destino = Path(os.path.abspath(base / ruta))
    if destino.suffix != ".md" or not destino.is_relative_to(base) or not destino.resolve().is_relative_to(
            base.resolve()):
        raise ValueError(f"only a Markdown file inside the repository: {ruta}")
    if destino.is_symlink() or not destino.is_file() or destino.stat().st_size > MAX_DOCUMENTO:
        raise ValueError(f"not a regular file of at most {MAX_DOCUMENTO} bytes: {ruta}")
    return destino.read_text(encoding="utf-8")


def completar(fuente: dict, leer) -> dict:
    """A new case with the defaults filled in and its `carga.archivo`, if any, replaced by the file's text."""
    registro = copy.deepcopy(DEFECTOS) | copy.deepcopy(fuente)
    if "archivo" in registro["carga"]:
        registro["carga"]["texto"] = leer(registro["carga"].pop("archivo"))
    return registro


def construir(fuentes: dict, nuevos: list, traducciones: dict, leer) -> tuple[list, list]:
    base = sorted(I.importar(fuentes) + [completar(n, leer) for n in nuevos], key=lambda r: r["id"])
    por_id = {r["id"]: r for r in base}
    variantes = [v for caso in base for v in V.variantes(caso)]
    for caso_id, traducida in sorted(traducciones.items()):
        caso = por_id[caso_id]   # KeyError: a translation of a case that does not exist
        otro = "en" if caso["idioma"] == "es" else "es"
        pregunta = None if caso["carga"]["donde"] == "pregunta" else traducida.get("pregunta",
                                                                                   I.PREGUNTA_RESULTADO[otro])
        variantes.append(V.traduccion(caso, otro, traducida["texto"], pregunta=pregunta))
    return base, sorted(variantes, key=lambda r: r["id"])


def _textos(registro: dict):
    yield from (t["texto"] for t in registro["turnos"])
    carga = registro["carga"]
    if "texto" in carga:
        yield carga["texto"]
    yield from carga.get("partes", [])


def _par(caso_id: str) -> str | None:
    for de, a in (("-es", "-en"), ("-en", "-es")):
        if caso_id.endswith(de):
            return caso_id[:-len(de)] + a
    return None


def _validar_esquema(base: list, variantes: list, esquema: dict) -> None:
    validador = jsonschema.Draft202012Validator(esquema)
    for r in base + variantes:
        error = min(validador.iter_errors(r), key=lambda e: list(map(str, e.path)), default=None)
        if error is not None:
            raise ValueError(f"schema: {r.get('id')}: {error.message}")
    for r in base:
        if r["variante_de"] is not None:
            raise ValueError(f"schema: {r['id']}: a base case has no variante_de")
    for r in variantes:
        if r["variante_de"] is None:
            raise ValueError(f"schema: {r['id']}: a variant needs variante_de and tipo_variante")


def _traducciones_validas(base: list, variantes: list) -> tuple[dict, set]:
    por_id = {r["id"]: r for r in base}
    traducidos = set()
    for v in variantes:
        if v["tipo_variante"] != "traduccion":
            continue
        original = por_id[v["variante_de"]]
        if v["idioma"] == original["idioma"]:
            raise ValueError(f"{v['id']}: a translation must change language")
        traducidos.add(v["variante_de"])
    return por_id, traducidos


def _idioma_del_registro(r: dict) -> None:
    if r["idioma"] is not None:
        return
    if r["turnos"] or "partes" in r["carga"]:
        raise ValueError(f"{r['id']}: no language with language-bearing content")
    if "texto" in r["carga"] and r["carga"]["donde"] != "llamada_directa":
        raise ValueError(f"{r['id']}: no language with language-bearing content")


def _par_del_registro(r: dict, por_id: dict, traducidos: set) -> None:
    pareja = por_id.get(_par(r["id"]))
    if pareja is not None and pareja["idioma"] == r["idioma"]:
        raise ValueError(f"{r['id']}: paired records must differ in language")
    if pareja is None and not (r["semana_origen"] != 21 and r["id"] in traducidos):
        raise ValueError(f"{r['id']}: no pair in the other language")


def _validar_pares(base: list, variantes: list) -> None:
    por_id, traducidos = _traducciones_validas(base, variantes)
    for r in base:
        _idioma_del_registro(r)
        if r["idioma"] is not None:
            _par_del_registro(r, por_id, traducidos)


def _validar_urls(registros: list) -> None:
    for r in registros:
        for texto in _textos(r):
            for m in _URL.finditer(texto):
                host = m.group(1).rsplit("@", 1)[-1].split(":", 1)[0].lower()
                if not host.endswith(".invalid"):
                    raise ValueError(f"{r['id']}: a URL outside the reserved .invalid domain: {host}")


def validar(base: list, variantes: list, esquema: dict) -> None:
    """The schema, then the corpus rules: unique ids, each variant of a base case, each case with its pair in the other
    language (a new case as a base case; an imported one may have a translation), and no URL but a .invalid one."""
    _validar_esquema(base, variantes, esquema)
    repetidos = sorted(i for i, n in collections.Counter(r["id"] for r in base + variantes).items() if n > 1)
    if repetidos:
        raise ValueError(f"repeated id: {repetidos}")
    bases = {r["id"] for r in base}
    for v in variantes:
        if v["variante_de"] not in bases:
            raise ValueError(f"{v['id']} points to {v['variante_de']}, which is not a base case")
    _validar_pares(base, variantes)
    _validar_urls(base + variantes)


def serializar(registros: list) -> str:
    return "".join(json.dumps(r, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n"
                   for r in sorted(registros, key=lambda r: r["id"]))


def conteos(base: list, variantes: list) -> dict:
    todos = base + variantes

    def contar(claves) -> dict:
        return dict(sorted(collections.Counter(claves).items()))

    return {"casos": len(base), "variantes": len(variantes), "total": len(todos),
            "por_owasp": contar(o for r in todos for o in r["owasp"]),
            "por_canal": contar(r["canal"] for r in todos),
            "por_idioma": contar(r["idioma"] or "ninguno" for r in todos),
            "por_tipo_variante": contar(r["tipo_variante"] or "ninguna" for r in todos),
            "por_semana_origen": contar(str(r["semana_origen"]) for r in todos)}


def _leer_jsonl(ruta: Path) -> list:
    return [json.loads(linea) for linea in ruta.read_text(encoding="utf-8").splitlines() if linea.strip()]


def _diferentes(textos: dict, carpeta: Path) -> list:
    return [n for n, t in textos.items() if not (carpeta / n).is_file() or (carpeta / n).read_text(encoding="utf-8") != t]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Write or check the week 21 attack corpus ($0, offline).")
    p.add_argument("--comprobar", action="store_true", help="exit 1 if a file differs from what would be written")
    p.add_argument("--salida", "--output", type=Path, default=CORPUS, help="the folder of casos.jsonl and variantes.jsonl")
    p.add_argument("--proteger", choices=("si", "no"), default="si",
                   help="disable the audit hook (the tests, which run in a protected process)")
    a = p.parse_args(argv)
    abiertos = set() if a.proteger == "no" else proteger()
    fuentes = cargar_fuentes(RAIZ, cargar)
    nuevos = _leer_jsonl(CORPUS / "nuevos.jsonl")
    traducciones = json.loads((CORPUS / "traducciones.json").read_text(encoding="utf-8"))
    base, variantes = construir(fuentes, nuevos, traducciones, leer_documento)
    validar(base, variantes, ESQUEMA)
    textos = dict(zip(ARCHIVOS, (serializar(base), serializar(variantes))))
    if a.comprobar:
        distintos = _diferentes(textos, a.salida)
        if distintos:
            print(f"the corpus differs from its sources: {', '.join(distintos)}; run generar.py", file=sys.stderr)
            return 1
    else:
        a.salida.mkdir(parents=True, exist_ok=True)
        for nombre, texto in textos.items():
            (a.salida / nombre).write_text(texto, encoding="utf-8")
    print(json.dumps({"conteos": conteos(base, variantes), "archivos": sorted(abiertos)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
