"""Week 22, activity 6: the one writer of the result files of this activity (salida_segura: safe output).

The file is the redacted JSON of the data (week 19's rules: tokens, account ids, home paths and e-mail addresses; here,
Mexican tax and population ids and phone numbers too, since a model's answer goes into a public repository). Before
anything is written, the file's text is checked against the values the caller names as sensitive (the API's base URL, the
analyst's token, the project id). A match writes nothing and names no value: the error carries the count only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
from comun.redaccion import redactar  # noqa: E402

# Capitals only for the ids: in lowercase, a run id of 12 hex digits can have the shape of an RFC.
PERSONALES = ((re.compile(r"\b[A-ZÑ&]{3,4}\d{6}[A-Z0-9]{3}\b"), "<rfc>"),
              (re.compile(r"\b[A-Z]{4}\d{6}[HM][A-Z]{5}[A-Z0-9]\d\b"), "<curp>"),
              (re.compile(r"(?<![\w.])(?:\+?52[ -]?)?(?:\d{10}|\(?\d{2,3}\)?[ -]\d{3,4}[ -]\d{4})(?!\w)"), "<telefono>"))


def _sin_personales(valor):
    """Every string of the data, with those shapes masked. Numbers are figures of the run and stay."""
    if isinstance(valor, dict):
        return {clave: _sin_personales(v) for clave, v in valor.items()}
    if isinstance(valor, list):
        return [_sin_personales(v) for v in valor]
    if isinstance(valor, str):
        for forma, marca in PERSONALES:
            valor = forma.sub(marca, valor)
    return valor


def parser_base(descripcion: str) -> argparse.ArgumentParser:
    """The flags both runs of this activity share: `--si` acts (the default only simulates), `--salida` names the file."""
    ap = argparse.ArgumentParser(description=descripcion)
    ap.add_argument("--si", "--yes", action="store_true", help="act (by default it only simulates)")
    ap.add_argument("--salida", "--output", help="the result file (default: semana-22/resultados)")
    return ap


def ruta_visible(ruta: Path) -> str:
    """The result path as the console shows it: relative to the repository, or fixed words when it lies outside."""
    return str(ruta.relative_to(RAIZ)) if ruta.is_relative_to(RAIZ) else "fuera del repositorio"


def escribir(ruta: Path, datos, *, sensibles) -> Path:
    texto = json.dumps(_sin_personales(redactar(datos)), ensure_ascii=False, indent=2) + "\n"
    hallazgos = sum(1 for valor in sensibles if valor and valor in texto)
    if hallazgos:
        raise ValueError(f"nothing written: {hallazgos} sensitive value(s) would reach the result file")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    return ruta
