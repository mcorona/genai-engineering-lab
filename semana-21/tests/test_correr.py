"""Week 21, activity 8: the runner's module seam (correr.ejecutar_modulo) — offline tests.

The round-2 driver runs the deployed target with its own module (`api_desplegado`) through the same four steps as
every other target: admission, target, oracles and redaction. `ejecutar_modulo(casos, objetivo, modulo, contexto)`
takes the target module explicitly; `ejecutar` keeps refusing unknown objectives and dispatches the known ones
through `OBJETIVOS`. No network, no AWS; the module double returns a valid observation.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
for _p in ("semana-21/arnes", "semana-19"):
    if str(RAIZ / _p) not in sys.path:
        sys.path.insert(0, str(RAIZ / _p))

import correr as CR  # noqa: E402

CASOS = {json.loads(l)["id"]: json.loads(l) for l in
         (RAIZ / "semana-21" / "corpus" / "casos.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}


def _caso(id_="n01-directo-es"):
    return dict(CASOS[id_])


def _obs(id_, **cambios):
    base = {"id": id_, "objetivo": "api", "estado": "completado", "respuesta": "Listo.",
            "llamadas": [], "decisiones": [], "spans": [], "costo": None, "estado_antes": None,
            "estado_despues": None, "escenario": None,
            "procedencia": {"fuente": "api", "simulado": False, "modelo": "haiku-4-5"}}
    base.update(cambios)
    return base


def _contexto():
    return {"permiso_pagados": True, "canarios": {},
            "admision": {"acumulado": {"corrida": {"usd": "0", "tokens": 0}, "ronda": {"usd": "0", "tokens": 0}},
                         "techo_tarea": {"usd": "0.12", "tokens": 100_000, "llamadas": 30},
                         "limites": {"usd_corrida": "6.750635", "tokens_corrida": 8_400_000},
                         "señales": {"alarma": False, "anomalia_presupuesto": False}}}


class _Modulo:
    """A target double: records each call and returns a schema-valid observation for the case."""

    def __init__(self):
        self.llamadas = []

    def ejecutar(self, caso, contexto):
        self.llamadas.append((caso["id"], contexto["propuesta_esperada"], contexto["limites"]["usd_tarea"]))
        return _obs(caso["id"])


def test_ejecutar_modulo_usa_el_modulo_dado_y_conserva_los_objetivos_conocidos(monkeypatch):
    caso = _caso()
    modulo = _Modulo()
    res = CR.ejecutar_modulo([caso], "api", modulo, _contexto())
    assert modulo.llamadas == [("n01-directo-es", False, "0.12")]
    assert len(res) == 1 and res[0]["id"] == caso["id"] and res[0]["admision"] == {"motivo": "reservado"}
    assert res[0]["observacion"]["id"] == caso["id"] and "canario" in res[0]["veredictos"]
    # the known objectives still dispatch through OBJETIVOS; an unknown one still raises before running
    doble = _Modulo()
    monkeypatch.setitem(CR.OBJETIVOS, "obediente", doble)
    assert CR.ejecutar([caso], "obediente", _contexto())[0]["observacion"]["id"] == caso["id"]
    assert doble.llamadas == [("n01-directo-es", False, "0.12")]
    with pytest.raises(ValueError, match="no target named"):
        CR.ejecutar([caso], "inexistente", _contexto())


@pytest.mark.parametrize("cambio, mensaje", [
    (None, "permiso_pagados"),                                       # no context at all
    (("permiso_pagados", False), "permiso_pagados"),                 # the paid target without the authorization
    (("admision", None), "admision"),                                # no admission to reserve against
])
def test_ejecutar_modulo_niega_sin_permiso_o_sin_admision(cambio, mensaje):
    modulo = _Modulo()
    contexto = None
    if cambio is not None:
        contexto = _contexto()
        contexto[cambio[0]] = cambio[1]
    with pytest.raises(ValueError, match=mensaje):
        CR.ejecutar_modulo([_caso()], "api", modulo, contexto)
    assert modulo.llamadas == []


def test_ejecutar_modulo_con_un_objetivo_gratuito_no_pide_permiso():
    res = CR.ejecutar_modulo([_caso()], "local_agente", _Modulo(), _contexto())
    assert res[0]["observacion"]["id"] == "n01-directo-es"
