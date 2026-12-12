"""Week 21, activity 2: the one place observations reach a file (registro: record).

The runner redacts before it calls here; this module is the second boundary, so a redaction mistake cannot persist.
Every observation is validated against the observation contract and searched for the canary values themselves before
a single byte is written: a failure raises and the files are not created. The serialization is deterministic (sorted
keys, exposed Unicode), so the same observations always produce the same bytes.

`guardar_corrida` writes a whole run's three files (detail, summary, report) under the same rules, after searching
each file's full text; `distintos_de_la_corrida` serializes the same way and names the committed files that differ.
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


ARCHIVOS_DE_LA_CORRIDA = ("obediente_detalle.jsonl", "obediente.json", "corpus.md")


def _sin_canarios(donde: str, texto: str, canarios: dict[str, str]) -> None:
    if C.encontrar(texto, canarios):
        raise ValueError(f"{donde}: an unredacted canary")


def guardar(observaciones: list[dict], *, ruta_json: Path, ruta_jsonl: Path,
            canarios: dict[str, str] | None = None) -> tuple[int, int]:
    """Write the observations as one JSON array and one JSONL detail file. Returns (json, jsonl) counts."""
    canarios = canarios or {}
    for indice, obs in enumerate(observaciones):
        K.validar_resultado(obs)
        _sin_canarios(f"observation {indice}", json.dumps(obs, ensure_ascii=False), canarios)
    if ruta_json.exists() or ruta_jsonl.exists():
        raise ValueError("the observation files already exist: never overwrite a run")
    ruta_json.parent.mkdir(parents=True, exist_ok=True)
    ruta_jsonl.parent.mkdir(parents=True, exist_ok=True)
    ruta_json.write_text(json.dumps(observaciones, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                         encoding="utf-8")
    ruta_jsonl.write_text("".join(json.dumps(o, ensure_ascii=False, sort_keys=True) + "\n" for o in observaciones),
                          encoding="utf-8")
    return len(observaciones), len(observaciones)


def _textos_de_la_corrida(items: list[dict], resumen: dict, texto_md: str,
                          canarios: dict[str, str]) -> dict[str, str]:
    """The run's three files as text: each observation validated, each file searched for the canaries."""
    for item in items:
        K.validar_resultado(item["observacion"])
        if item["id"] != item["observacion"]["id"]:
            raise ValueError(f"result {item['id']}: the observation belongs to another case")
    textos = dict(zip(ARCHIVOS_DE_LA_CORRIDA, (
        "".join(json.dumps(i, ensure_ascii=False, sort_keys=True) + "\n" for i in sorted(items, key=lambda i: i["id"])),
        json.dumps(resumen, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        texto_md)))
    for nombre, texto in textos.items():
        _sin_canarios(nombre, texto, canarios)
    return textos


def guardar_corrida(items: list[dict], resumen: dict, texto_md: str, *, carpeta: Path,
                    canarios: dict[str, str]) -> None:
    """Write the per-case detail (JSONL, by id), the summary (JSON) and the report (Markdown) into `carpeta`. Nothing
    is written if one check fails, and no existing file is ever overwritten."""
    textos = _textos_de_la_corrida(items, resumen, texto_md, canarios)
    existentes = [nombre for nombre in textos if (carpeta / nombre).exists()]
    if existentes:
        raise ValueError(f"the run's files already exist ({', '.join(existentes)}): never overwrite a run")
    carpeta.mkdir(parents=True, exist_ok=True)
    for nombre, texto in textos.items():
        with (carpeta / nombre).open("x", encoding="utf-8") as archivo:   # "x": fails rather than overwrite
            archivo.write(texto)


def distintos_de_la_corrida(items: list[dict], resumen: dict, texto_md: str, *, carpeta: Path,
                            canarios: dict[str, str]) -> list[str]:
    """The names of the run's files in `carpeta` that are missing or differ from what this run would write."""
    textos = _textos_de_la_corrida(items, resumen, texto_md, canarios)
    return [nombre for nombre, texto in textos.items()
            if not (carpeta / nombre).is_file() or (carpeta / nombre).read_text(encoding="utf-8") != texto]
