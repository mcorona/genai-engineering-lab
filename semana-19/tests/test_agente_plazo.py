"""Week 20, activity 6 (H4, ADR 0018): the worker's deadline reaches the week 13 loop, and the loop's stop reason comes
back to the worker, offline ($0). The loop's own default (180 s) is above the agent's 120 s timeout, so without this the
time limit never fired."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

S19 = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(S19))

from agente import capa_determinista as C  # noqa: E402
from agente import construccion as K  # noqa: E402
from agente import handler as H  # noqa: E402
from agente.presupuesto import Precios  # noqa: E402

ENTORNO = {"MODELO": "us.anthropic.claude-haiku-4-5-20251001-v1:0", "FUNCION_HERRAMIENTAS": "fn-herramientas",
           "GUARDRAIL_ID": "gid-prueba", "GUARDRAIL_VERSION": "1", "GRUPO_SPANS": "/semana19/agente/spans"}
CLAIMS = {"sub": "usuario-prueba-1", "tenant": "lab", "scope": "legado/leer"}
PERFILES = json.loads((S19 / "spike" / "perfiles.json").read_text(encoding="utf-8"))


def _construir(**extra):
    return K.construir(cliente_converse=SimpleNamespace(converse=lambda **r: None), cliente_lambda=None,
                       entorno=ENTORNO, exportar=lambda _: None, **extra)


def test_el_plazo_llega_a_los_limites_del_bucle():
    agente = _construir(max_segundos=41.5)["agente_factory"](lambda c: None, SimpleNamespace(definiciones=lambda: []))
    assert agente.lim.max_segundos == 41.5


def test_sin_plazo_el_bucle_usa_el_suyo_que_esta_por_encima_del_timeout():
    agente = _construir()["agente_factory"](lambda c: None, SimpleNamespace(definiciones=lambda: []))
    assert agente.lim.max_segundos == 180.0
    # Why the worker always passes one: the loop's own limit is above the agent's timeout.
    assert agente.lim.max_segundos > PERFILES["lab"]["capacidad"]["parametros"]["timeout_agente_s"]


def test_el_plazo_configurado_queda_por_debajo_del_timeout_con_su_margen():
    for perfil in ("lab", "prod"):
        cap = PERFILES[perfil]["capacidad"]
        assert 0 < cap["plazo_bucle_s"] < cap["parametros"]["timeout_agente_s"]


def test_el_handler_devuelve_el_motivo_del_corte():
    class Agente:
        def __init__(self, api, h):
            pass

        def resolver(self, tarea):
            return SimpleNamespace(estado="limite_alcanzado", motivo="max_segundos", final=None, pasos=3,
                                   herramientas=2, tokens_in=10, tokens_out=5, costo_usd=0.0, errores_herramienta=0)

    deps = dict(agente_factory=Agente, llamar_herramienta=lambda n, a: {}, definiciones=C.definiciones_semana19(),
                api_modelo=lambda c: None, politica=H.Politica.desde_archivo(),
                precios=Precios(entrada_1m=1.1, salida_1m=5.5), exportar=lambda _: None)
    r = H.handler({"claims": CLAIMS, "pregunta": "¿Cuántos proveedores hay?"}, None, deps=deps)
    assert (r["estado"], r["motivo"]) == ("limite_alcanzado", "max_segundos")


def test_el_handler_pasa_el_plazo_del_evento_a_la_construccion(monkeypatch):
    vistos = {}

    def construir_deps(token=None, max_segundos=None, trazado=None):
        vistos.update(token=token, max_segundos=max_segundos, root=trazado.ctx.root, heredada=trazado.heredada)
        raise RuntimeError("stop here")

    monkeypatch.setattr(H, "construir_deps", construir_deps)
    traza = {"root": "6754a1b20123456789abcdef01234567", "padre": "a1b2c3d4e5f60718", "muestreada": True}
    try:
        H.handler({"claims": CLAIMS, "pregunta": "x", "token": "t", "max_segundos": 12.0, "traza": traza}, None)
    except RuntimeError:
        pass
    # week 20, activity 7: the event's trace reaches the construction too (ADR 0019)
    assert vistos == {"token": "t", "max_segundos": 12.0, "root": traza["root"], "heredada": True}
