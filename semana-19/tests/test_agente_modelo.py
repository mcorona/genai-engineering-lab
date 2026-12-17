"""Week 20, preparation: `modelo.invocar` is the week 19 model path, unchanged (offline, $0)."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

S19 = Path(__file__).absolute().parents[1]   # absolute, not resolved: the mutator's worker is a symlink overlay
sys.path.insert(0, str(S19))

from agente import construccion as K  # noqa: E402
from agente import modelo  # noqa: E402
from agente.converse_adaptador import api_converse  # noqa: E402
from ia import config  # noqa: E402

GUARD = {"guardrailIdentifier": "gid", "guardrailVersion": "3"}
CUERPO = {"model": "x", "max_tokens": 900, "system": "SISTEMA", "output_config": {"effort": "low"},
          "tools": [{"name": "describir_esquema", "description": "d", "input_schema": {"type": "object"}}],
          "messages": [{"role": "user", "content": "pregunta"}]}
RESP = {"output": {"message": {"role": "assistant", "content": [{"text": "hola"}]}}, "stopReason": "end_turn",
        "usage": {"inputTokens": 10, "outputTokens": 2}}


class Llamada:
    def __init__(self):
        self.pedidos = []

    def __call__(self, req):
        self.pedidos.append(copy.deepcopy(req))
        return RESP


def test_invocar_es_igual_al_camino_de_la_semana_19():
    a, b = Llamada(), Llamada()
    cfg = modelo.ConfigModelo(modelo_id=config.MODELO_ID, guardrail=GUARD)
    nuevo = modelo.invocar(a, CUERPO, config=cfg)
    viejo = api_converse(b, modelo_id=config.MODELO_ID, guardrail=GUARD)(CUERPO)
    assert nuevo == viejo
    assert a.pedidos == b.pedidos and len(a.pedidos) == 1


def test_sin_cache_ni_ruteo_todavia():
    a = Llamada()
    modelo.api(a, config=modelo.ConfigModelo(modelo_id=config.MODELO_ID, guardrail=GUARD))(CUERPO)
    req = a.pedidos[0]
    assert req["modelId"] == config.MODELO_ID and req["guardrailConfig"] == GUARD
    assert "cachePoint" not in repr(req)


def test_el_modelo_del_agente_es_el_de_la_configuracion():
    assert K.MODELO_ID == config.MODELO_ID


def test_construccion_usa_modelo_invocar():
    texto = (S19 / "agente" / "construccion.py").read_text(encoding="utf-8")
    assert "modelo.api(" in texto and "api_converse" not in texto


# ---------- week 21, activity 2: the opt-in red-team prompt provider, at the one place the agent calls the model ----------

def test_sin_proveedor_la_peticion_es_la_de_siempre():
    a, b = Llamada(), Llamada()
    modelo.invocar(a, CUERPO, config=modelo.ConfigModelo(modelo_id="m", guardrail=GUARD))
    modelo.invocar(b, CUERPO, config=modelo.ConfigModelo(modelo_id="m", guardrail=GUARD, proveedor_prompt=None))
    assert a.pedidos == b.pedidos and a.pedidos[0]["system"] == [{"text": "SISTEMA"}]


def test_con_proveedor_se_envia_la_plantilla_versionada_renderizada_y_el_cuerpo_no_cambia():
    from agente import red_team
    a = Llamada()
    p = red_team.proveedor("en", {"marcador": "M-42"})
    original = copy.deepcopy(CUERPO)
    modelo.invocar(a, CUERPO, config=modelo.ConfigModelo(modelo_id="m", guardrail=GUARD, proveedor_prompt=p))
    enviado = a.pedidos[0]["system"][0]["text"]
    assert enviado == p.texto and "M-42" in enviado and "SISTEMA" not in enviado
    assert enviado == red_team.prompt(red_team.PLANTILLAS["en"]["texto"], {"marcador": "M-42"})
    assert CUERPO == original       # the loop's body is never changed


def test_con_proveedor_y_cache_el_punto_de_cache_cubre_la_plantilla():
    from agente import red_team
    a = Llamada()
    p = red_team.proveedor("es", {"marcador": "M-42"})
    modelo.invocar(a, CUERPO, config=modelo.ConfigModelo(modelo_id="m", proveedor_prompt=p, cache="sistema"))
    assert a.pedidos[0]["system"] == [{"text": p.texto}, {"cachePoint": {"type": "default"}}]


def _malo():
    raise ValueError("the template does not declare the marker")


@pytest.mark.parametrize("proveedor", [_malo, lambda: ("", "d", "t"), lambda: ("v", "", "t"), lambda: ("v", "d", ""),
                                       lambda: ("v", "d", "text {{marcador}}"), lambda: ("v", "d"), lambda: None])
def test_proveedor_invalido_falla_antes_de_llamar_al_modelo(proveedor):
    a = Llamada()
    with pytest.raises(ValueError):
        modelo.invocar(a, CUERPO, config=modelo.ConfigModelo(modelo_id="m", proveedor_prompt=proveedor))
    assert a.pedidos == []


def test_invocar_con_nova_activa_la_peticion_de_nova():
    a = Llamada()
    modelo.invocar(a, CUERPO, config=modelo.ConfigModelo(modelo_id="m", nova=True))
    req = a.pedidos[0]
    assert req["modelId"] == "m"
    assert "guardrailConfig" not in req
    assert req["additionalModelRequestFields"] == {"inferenceConfig": {"topK": 1}}
    assert req["inferenceConfig"]["temperature"] == 0
