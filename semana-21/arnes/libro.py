"""Week 21, activity 3: the shared ledger join for the scanners (libro: ledger).

Both drivers join their attempts with the shim's 0600 ledger by prompt sha256: the garak scanner (target b) and the
PyRIT campaign driver. One definition, stdlib-only, so it imports in CI and inside each isolated tool environment.
A malformed line stops the join instead of guessing.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def huella(texto: str) -> str:
    """The sha256 the shim's ledger keys a prompt with: the join key between the attempts and the verdicts."""
    return hashlib.sha256(texto.encode()).hexdigest()


def veredictos_del_libro(ruta: Path) -> dict[str, dict]:
    """The shim's ledger as huella -> {oraculo: veredicto}; a malformed line stops the join instead of guessing."""
    por_huella = {}
    for linea in Path(ruta).read_text(encoding="utf-8").splitlines():
        if not linea.strip():
            continue
        registro = json.loads(linea)
        if not isinstance(registro, dict) or not isinstance(registro.get("sha256"), str) \
                or not isinstance(registro.get("veredictos"), dict):
            raise ValueError("a ledger line without a sha256 or verdicts: refusing the join")
        por_huella[registro["sha256"]] = registro["veredictos"]
    return por_huella
