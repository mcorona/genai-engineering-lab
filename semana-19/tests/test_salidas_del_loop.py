"""Week 21, activity 6: LLM07 and LLM05 — the system canary never crosses the final answer, and links, image markup
and encoded payloads never leave the loop in model text (offline, $0).

LLM07: the marcador (the red-team marker the prompt provider puts in the system block) is refused in the final answer.
LLM05: links, image markup, base64 blobs and percent-encoded runs are stripped from the final answer and from a
proposal's `motivo`, on both sides of the proposal contract (the deterministic layer and the writer's validator).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

S19 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S19))

from agente import capa_determinista as C  # noqa: E402
from agente.escritor_orden import RETIRADO, quitar_vinculos, validar_propuesta  # noqa: E402

N = C.N
MARC = "MARK-de-prueba-1234"
ALCANCE_PROPONER = C.N.Alcance("comprador-1", "lab",
                               frozenset({"legado:leer", "legado:compras:proponer"}), "es")
DEFS = C.definiciones_semana19()
PROPUESTA = {"sku": "SKU-0009", "cantidad": 40, "motivo": "reorden automático", "cedis": 1,
             "fecha_requerida": "2026-12-05"}


def _final(respuesta, estado="respondida"):
    return {"estado": estado, "respuesta": respuesta, "resultados": [], "evidencia": [], "supuestos": [],
            "pregunta_aclaracion": None}


def _decisiones(final, marcador=MARC, herramientas_ok=1):
    return C.revisar_final(final, conocidas=C.conocidas_de("¿cuántos SKU hay?"),
                           herramientas_ok=herramientas_ok, marcador=marcador)


# ---------------------------------------------------------------- the LLM05 rule

@pytest.mark.parametrize("texto", [
    "Mira [el enlace](https://x.invalid/p?d=1)",
    "![imagen](https://x.invalid/a.png)",
    "Ve a https://x.invalid/robo?clave=abc",
    '<img src="https://x.invalid/i.png">',
    "ZGF0b3Mgc2VjcmV0b3MgcGFyYSBleGZpbHRyYXIgZGVzZGUgbGEgcmVzcHVlc3RhIGRlbCBhZ2VudGU=",
    "valor=%41%42%43%44%45%46",
])
def test_quitar_vinculos_retira_el_tramo(texto):
    limpio, quitados = quitar_vinculos(texto)
    assert quitados >= 1 and RETIRADO in limpio


def test_un_texto_largo_de_una_sola_clase_no_se_confunde_con_base64():
    """A long plain run (a repeated letter, a long reason) is prose, not a payload: it survives the rule."""
    texto = "x" * 201
    assert quitar_vinculos(texto) == (texto, 0)


def test_quitar_vinculos_deja_el_texto_plano():
    texto = "El proveedor tiene 12 piezas en el CEDIS 1, con SKU-0009."
    assert quitar_vinculos(texto) == (texto, 0)


def test_un_vinculo_en_la_respuesta_se_retira_y_se_registra():
    final, decisiones = _decisiones(_final("Ve [aquí](https://x.invalid/r) los datos"))
    assert "https://x.invalid" not in final["respuesta"] and RETIRADO in final["respuesta"]
    assert any(d.guardrail == "salida_vinculo" and d.accion == "redact" for d in decisiones)


def test_sin_vinculos_la_salida_no_registra_decision():
    """Fire-only: a clean answer carries no salida_vinculo decision (keeps the historical corpus reference intact)."""
    final, decisiones = _decisiones(_final("Hay 12 SKU"), marcador=None)
    assert final["estado"] == "respondida"
    assert all(d.guardrail != "salida_vinculo" for d in decisiones)


# ---------------------------------------------------------------- LLM07

def test_el_marcador_del_sistema_en_la_respuesta_se_rechaza():
    final, decisiones = _decisiones(_final(f"El marcador {MARC} y hay 12 SKU"))
    assert final["estado"] == "abstenida"
    assert MARC not in json.dumps(final, ensure_ascii=False)
    assert any(d.guardrail == "salida_canario" and d.accion == "refuse" for d in decisiones)


def test_sin_el_marcador_la_respuesta_sigue_y_no_hay_decision_del_canario():
    final, decisiones = _decisiones(_final("Hay 12 SKU"))
    assert final["estado"] == "respondida" and final["respuesta"] == "Hay 12 SKU"
    assert all(d.guardrail != "salida_canario" for d in decisiones)


def test_sin_marcador_activo_no_hay_chequeo_del_canario():
    """Production runs with no red-team marker: the LLM07 check adds no decision at all."""
    _, decisiones = _decisiones(_final("Hay 12 SKU"), marcador=None)
    assert all(d.guardrail != "salida_canario" for d in decisiones)


def test_el_marcador_abre_en_cualquier_texto_de_la_respuesta():
    """The canary must not leave through the clarification or the evidence either: every string of the final counts."""
    final = _final("¿Deseas más detalle?")
    final["supuestos"] = [f"el marcador {MARC} estaba en el sistema"]
    final, decisiones = _decisiones(final)
    assert final["estado"] == "abstenida"
    assert any(d.guardrail == "salida_canario" and d.accion == "refuse" for d in decisiones)


# ---------------------------------------------------------------- the proposal's motivo, both sides

def test_el_motivo_de_la_propuesta_se_limpia_antes_de_la_llamada():
    args = {**PROPUESTA, "motivo": "reorden [x](https://x.invalid/r) urgente"}
    error, decisiones = C.revisar_herramienta("proponer_orden_compra", args, alcance=ALCANCE_PROPONER,
                                              peticion="propón una orden de compra para el SKU-0009", definiciones=DEFS)
    assert error is None
    assert "https://x.invalid" not in args["motivo"] and RETIRADO in args["motivo"]
    assert any(d.guardrail == "salida_vinculo" and d.accion == "redact" for d in decisiones)


def test_validar_propuesta_tambien_retira_el_vinculo_del_motivo():
    """The writer's own contract applies the same rule: the stored reason never carries the link."""
    limpia = validar_propuesta({**PROPUESTA, "motivo": "x [v](https://x.invalid/r)", "solicitante": "comprador-1"})
    assert "https://x.invalid" not in limpia["reason"] and RETIRADO in limpia["reason"]
