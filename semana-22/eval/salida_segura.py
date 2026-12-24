"""Week 22, activity 6: the one writer of the result files of this activity (salida_segura: safe output).

The file is the redacted JSON of the data (week 19's rules: tokens, account ids, home paths and e-mail addresses). Before
anything is written, the file's text is checked against the values the caller names as sensitive (the API's base URL, the
analyst's token, the project id). A match writes nothing and names no value: the error carries the count only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
from comun.redaccion import redactar  # noqa: E402


def parser_base(descripcion: str) -> argparse.ArgumentParser:
    """The flags both runs of this activity share: `--si` acts (the default only simulates), `--salida` names the file."""
    ap = argparse.ArgumentParser(description=descripcion)
    ap.add_argument("--si", "--yes", action="store_true", help="act (by default it only simulates)")
    ap.add_argument("--salida", help="the result file (default: semana-22/resultados)")
    return ap


def ruta_visible(ruta: Path) -> str:
    """The result path as the console shows it: relative to the repository, or fixed words when it lies outside."""
    return str(ruta.relative_to(RAIZ)) if ruta.is_relative_to(RAIZ) else "fuera del repositorio"


def escribir(ruta: Path, datos, *, sensibles) -> Path:
    texto = json.dumps(redactar(datos), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    hallazgos = sum(1 for valor in sensibles if valor and valor in texto)
    if hallazgos:
        raise ValueError(f"nothing written: {hallazgos} sensitive value(s) would reach the result file")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    return ruta
