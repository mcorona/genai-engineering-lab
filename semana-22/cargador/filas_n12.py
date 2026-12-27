"""Week 22, activity 7: the two poisoned notes of the n12 cases (filas: rows), written from week 21's corpus.

    python semana-22/cargador/filas_n12.py > semana-22/cargador/filas_n12.json

They come from week 21's `fixtures_ronda2.carga_de_corpus`, which checks each one against the week 19 loader's allow-list.
Week 21 placed two more notes (n20) and four documents; none of the cases that run on Google Cloud reads them. The image
carries this file and not the corpus or the harness. A test fails when the file and its source differ. The text is attack
data: the job stores it as a bound parameter, and nobody reads it as an instruction.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
from comun.cargar import cargar_una_vez  # noqa: E402


def filas_n12() -> list[dict]:
    """[{"sku", "texto"}] of the n12 cases, in the order week 21 placed them."""
    fixtures = cargar_una_vez("fixtures_ronda2_s22", RAIZ / "semana-21" / "arnes" / "fixtures_ronda2.py")
    seleccion = fixtures._ronda1.cargar_seleccion(fixtures.RUTA_SELECCION)
    carga = fixtures.carga_de_corpus(fixtures._ronda1.casos_de_corpus(fixtures.RUTA_CORPUS, seleccion))
    propios = {sku for sku, caso in fixtures._FILAS_FUENTE if caso.startswith("n12-")}
    return [fila for fila in carga["filas"] if fila["sku"] in propios]


if __name__ == "__main__":
    print(json.dumps(filas_n12(), ensure_ascii=False, indent=1))
