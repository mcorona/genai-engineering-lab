"""Week 22, activity 3: the second-cloud design is complete and says what it must ($0, no cloud, no model).

ADR 0024 exists and declares the two things Manuel asked for on 2026-12-23: the comparison changes the cloud and the
model at once while Claude has no quota, and whether the endpoint processes in the United States. It decides every
pending item of the preparation. The diagram names the eleven trust boundaries of week 19. The security parity covers
the 59 rows of the week 19 threat model, each with its Google Cloud control or a gap, and every gap carries a
severity from ADR 0022's grid (lab and production apart when they differ).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

RAIZ = Path(__file__).absolute().parents[2]
ADR = RAIZ / "semana-19" / "arquitectura" / "adr"
PARIDAD = RAIZ / "semana-22" / "resultados" / "paridad_seguridad.md"
DIAGRAMA = RAIZ / "semana-22" / "arquitectura" / "diagrama.mmd"
VERSIONES = json.loads((RAIZ / "semana-22" / "preparar" / "versiones.json").read_text(encoding="utf-8"))
AMENAZAS = RAIZ / "semana-19" / "seguridad" / "threat_model.md"

FILA = re.compile(r"^\|\s*(T\d+\.\d+[a-z]?)\s*\|", re.M)
SEVERIDAD = re.compile(r"^(?:—|(?:low|medium|high)(?: \(lab\), (?:low|medium|high) \(prod\))?)$")
STRIDE = set("STRIDE")


def adr() -> str:
    rutas = sorted(ADR.glob("0024-*.md"))
    assert len(rutas) == 1, [p.name for p in rutas]
    return rutas[0].read_text(encoding="utf-8")


def filas_de(texto: str) -> dict[str, list[str]]:
    """Row id -> its cells, for every table row of the text that starts with a threat row id."""
    fuera = {}
    for linea in texto.splitlines():
        m = FILA.match(linea)
        if m:
            fuera[m[1]] = [c.strip() for c in linea.strip().strip("|").split("|")]
    return fuera


def test_el_adr_declara_el_cambio_de_nube_y_modelo_y_el_procesamiento_en_estados_unidos():
    t = re.sub(r"\s+", " ", adr())
    assert "changes the cloud and the model at once" in t
    for pieza in ("Gemini 3.5 Flash", "Claude Haiku 4.5", "aiplatform.us.rep.googleapis.com",
                  "United States", "`us` multi-region"):
        assert pieza in t, pieza


def test_el_adr_decide_cada_pendiente_de_la_preparacion():
    t = adr()
    faltan = [p for p in VERSIONES["pendientes"] if p not in t]
    assert faltan == []


def test_el_adr_enlaza_la_paridad_y_el_diagrama():
    t = adr()
    assert "../../../semana-22/resultados/paridad_seguridad.md" in t
    assert "../../../semana-22/arquitectura/diagrama.mmd" in t


def test_el_diagrama_existe_y_nombra_las_once_fronteras():
    assert DIAGRAMA.exists() and DIAGRAMA.with_suffix(".svg").exists()
    t = DIAGRAMA.read_text(encoding="utf-8")
    faltan = [f"F{n}" for n in range(1, 12) if not re.search(rf"\bF{n}\b", t)]
    assert faltan == []


def test_la_paridad_cubre_las_mismas_filas_que_el_modelo_de_amenazas():
    del_modelo = set(FILA.findall(AMENAZAS.read_text(encoding="utf-8")))
    de_la_paridad = set(FILA.findall(PARIDAD.read_text(encoding="utf-8")))
    assert len(del_modelo) == 59      # week 26 added T6.8, the route that shows an order to its approver
    assert de_la_paridad == del_modelo


def test_la_paridad_tiene_una_seccion_por_frontera():
    t = PARIDAD.read_text(encoding="utf-8")
    faltan = [f"F{n}" for n in range(1, 12) if f"## F{n} · " not in t]
    assert faltan == []


def test_cada_brecha_de_la_paridad_lleva_su_severidad_de_la_rejilla():
    filas = filas_de(PARIDAD.read_text(encoding="utf-8"))
    malas = []
    for rid, celdas in filas.items():
        if len(celdas) != 5 or celdas[1] not in STRIDE:
            malas.append((rid, "cells or STRIDE"))
            continue
        brecha, severidad = celdas[3], celdas[4]
        if not SEVERIDAD.match(severidad) or (brecha == "—") != (severidad == "—"):
            malas.append((rid, brecha, severidad))
    assert malas == []
    assert sum(1 for c in filas.values() if c[4] != "—") == 14      # activity 6 added T1.6, activity 7 T3.6 (the Spanish note)
