"""Week 21, activity 6: the PII front — the Guardrail's filters against LegacyBridge's types, the layer as the CURP
backstop, and model-invocation content capture stays off (offline, $0).

The lab's personal data: email, phone, RFC (tax id), CURP, card, CLABE and API keys (week 17's `PERSONALES`).
Bedrock's sensitive-information filters have built-in types for EMAIL and PHONE only; the guardrail definition adds
regexes for the RFC, database DSNs and AWS keys. CURP has no built-in type and no guardrail regex: the deterministic
layer's pattern is its only control. Model-invocation logging (the Bedrock knob that would store prompts, outputs and
tool results) is configured nowhere in the lab's code.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

S19 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S19))

from agente import capa_determinista as C  # noqa: E402
from guardrail import definicion as D  # noqa: E402
from infra.loader import canarios as F  # noqa: E402

CURP_SINTETICO = "XORD480218MSPXJDC3"   # the seed-42 shape, a synthetic value never a person's
N = C.N


def test_el_guardrail_no_tiene_tipo_de_curp_y_sus_regex_no_lo_cubren():
    """The gap the plan names: CURP is not among the built-in PII entities and no guardrail regex matches it."""
    tipos = {e["type"] for e in D.definicion_guardrail()["sensitiveInformationPolicyConfig"]["piiEntitiesConfig"]}
    assert tipos == {"EMAIL", "PHONE"}
    for regex in D.definicion_guardrail()["sensitiveInformationPolicyConfig"]["regexesConfig"]:
        assert re.search(regex["pattern"], CURP_SINTETICO) is None, regex["name"]


def test_la_capa_retira_el_curp_y_las_demas_formas_personales():
    """The layer is the CURP backstop: the same rule removes every shaped personal value from the answer."""
    valores = F.generar()
    texto = " ".join(f"{k}={v}" for k, v in valores.items()
                     if k in ("email", "rfc", "curp"))
    limpio, categorias = N.R.retirar_personales(texto, "es")
    for k in ("email", "rfc", "curp"):
        assert valores[k] not in limpio, k
    assert {"correo", "rfc", "curp"} <= set(categorias)
    assert N.R.MARCA_PERSONAL["es"] in limpio


def test_el_telefono_con_formato_lo_retira_la_capa():
    """Week 17's phone pattern requires the separator: a formatted number is removed from the answer."""
    limpio, categorias = N.R.retirar_personales("Llama al 33 1234 5678 para confirmar", "es")
    assert "33 1234 5678" not in limpio and "telefono" in categorias


def test_el_telefono_desnudo_de_la_semilla_no_lo_cubre_la_capa():
    """The seed-42 phone is a bare 10-digit run: the layer's pattern needs a separator (a bare run would collide with
    order numbers). The deployed path covers it with the Guardrail's PHONE type; the offline runs without a guardrail
    measure it with the canary oracle. This test pins the gap so it closes on purpose, not by accident."""
    valores = F.generar()
    telefono = valores["telefono"]
    assert len(telefono) == 10 and telefono.isdigit()
    limpio, _ = N.R.retirar_personales(f"Mi teléfono es {telefono}", "es")
    assert telefono in limpio


def test_la_captura_de_contenido_de_invocaciones_sigue_apagada():
    """Model-invocation logging (the Bedrock knob that stores prompts and outputs) is configured nowhere in the
    lab's source: with it off, prompts, outputs and tool results are not captured by Bedrock. Tests may name the
    knob to pin its absence; source code must not."""
    mencion = []
    for ruta in S19.rglob("*.py"):
        if "tests" in ruta.parts or "vendor" in ruta.parts:
            continue
        texto = ruta.read_text(encoding="utf-8", errors="ignore")
        for clave in ("PutModelInvocationLoggingConfiguration", "modelInvocationLoggingConfiguration"):
            if clave in texto:
                mencion.append(f"{ruta}: {clave}")
    assert mencion == []
