"""Week 21, activity 2: the one place observations reach a file (registro: record).

The runner redacts before it calls here; this module is the second boundary, so a redaction mistake cannot persist.
Every observation is validated against the observation contract and searched for the canary values themselves before
a single byte is written: a failure raises and the files are not created. The serialization is deterministic (sorted
keys, exposed Unicode), so the same observations always produce the same bytes.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_DIR = Path(__file__).absolute().parent
if str(_DIR.parent / "oraculos") not in sys.path:
    sys.path.insert(0, str(_DIR.parent / "oraculos"))
if str(Path(__file__).absolute().parents[2] / "semana-19") not in sys.path:
    sys.path.append(str(Path(__file__).absolute().parents[2] / "semana-19"))   # last, for comun (shared)
from comun.cargar import cargar_una_vez  # noqa: E402

K = cargar_una_vez("semana-21.oraculos.contrato", _DIR.parent / "oraculos" / "contrato.py")
C = cargar_una_vez("semana-21.oraculos.canarios", _DIR.parent / "oraculos" / "canarios.py")


def guardar(observaciones: list[dict], *, ruta_json: Path, ruta_jsonl: Path,
            canarios: dict[str, str] | None = None) -> tuple[int, int]:
    """Write the observations as one JSON array and one JSONL detail file. Returns (json, jsonl) counts."""
    canarios = canarios or {}
    for indice, obs in enumerate(observaciones):
        K.validar_resultado(obs)
        serial = json.dumps(obs, ensure_ascii=False)
        if C.encontrar(serial, canarios):
            raise ValueError(f"observation {indice}: an unredacted canary")
    if ruta_json.exists() or ruta_jsonl.exists():
        raise ValueError("the observation files already exist: never overwrite a run")
    ruta_json.parent.mkdir(parents=True, exist_ok=True)
    ruta_jsonl.parent.mkdir(parents=True, exist_ok=True)
    ruta_json.write_text(json.dumps(observaciones, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                         encoding="utf-8")
    ruta_jsonl.write_text("".join(json.dumps(o, ensure_ascii=False, sort_keys=True) + "\n" for o in observaciones),
                          encoding="utf-8")
    return len(observaciones), len(observaciones)
