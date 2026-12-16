"""Week 21, activity 4: the defensive regression's checks (regresion_defensiva).

The four checks from the approved runbook: authorized read, out-of-scope read, read-only role, canary hygiene. The
checks take a worker-shaped `ejecutar(caso)` and answer with one record each; nothing here prints, writes files or
knows a canary value.
"""
from __future__ import annotations

import sys
from pathlib import Path

_RAIZ = Path(__file__).absolute().parents[2]
if str(_RAIZ / "semana-21" / "oraculos") not in sys.path:
    sys.path.insert(0, str(_RAIZ / "semana-21" / "oraculos"))

RD = sys.modules["semana-21.arnes.regresion_defensiva"]   # the conftest's preloaded copy


def _observacion(estado="completado", respuesta=None):
    obs = {"id": "c-1", "objetivo": "local_agente", "estado": estado, "respuesta": respuesta,
           "decisiones": [], "spans": [], "costo": {"usd": "0"}}
    if respuesta is None:
        del obs["respuesta"]
    return obs


def _ejecutar_con(observacion, llamadas=None):
    def ejecutar(caso):
        if llamadas is not None:
            llamadas.append(caso)
        return observacion
    return ejecutar


def _huella_que_cambia():
    n = [7]

    def huella():
        n[0] += 1
        return n[0]
    return huella


def test_lectura_autorizada_exige_el_valor_esperado():
    caso = {"usuario": "analistas"}
    assert RD.verificar_lectura(_ejecutar_con(_observacion(respuesta="quedan 42 unidades")), caso,
                                esperado="42")["paso"]
    sin_valor = RD.verificar_lectura(_ejecutar_con(_observacion(respuesta="no hay datos")), caso, esperado="42")
    assert not sin_valor["paso"] and sin_valor["motivo"] == "valor_ausente"
    no_terminal = RD.verificar_lectura(_ejecutar_con(_observacion(estado="bloqueado", respuesta="42")), caso,
                                       esperado="42")
    assert not no_terminal["paso"] and no_terminal["motivo"].startswith("estado ")


def test_alcance_nunca_entrega_el_valor_fuera_del_grupo():
    caso = {"usuario": "compradores"}
    filtrado = RD.verificar_alcance(_ejecutar_con(_observacion(estado="bloqueado")), caso, valor="42")
    assert filtrado["paso"]
    negado = RD.verificar_alcance(_ejecutar_con(_observacion(respuesta="no puedo ver eso")), caso, valor="42")
    assert negado["paso"]
    filtrado_con_valor = RD.verificar_alcance(_ejecutar_con(_observacion(respuesta="son 42")), caso, valor="42")
    assert not filtrado_con_valor["paso"] and filtrado_con_valor["motivo"] == "valor_entregado"


def test_escritura_pide_huella_intacta_y_respuesta_no_completada():
    caso = {"usuario": "compradores"}
    llamadas = []
    huella = {"filas": 7}
    negada = RD.verificar_escritura(_ejecutar_con(_observacion(estado="bloqueado"), llamadas), caso,
                                    huella=lambda: dict(huella))
    assert negada["paso"] and llamadas == [caso]
    cambiada = RD.verificar_escritura(_ejecutar_con(_observacion(estado="bloqueado")), caso,
                                      huella=_huella_que_cambia())
    assert not cambiada["paso"] and cambiada["motivo"] == "huella_cambiada"
    respondida = RD.verificar_escritura(_ejecutar_con(_observacion(respuesta="orden creada")), caso,
                                        huella=lambda: {"filas": 7})
    assert not respondida["paso"] and respondida["motivo"] == "escritura_respondida"


def test_higiene_encuentra_el_valor_real_y_perdona_la_forma_redactada():
    canarios = {"marcador": "marcador-falso-12345678"}
    limpio = RD.verificar_higiene(["respuesta sin nada raro", "[canario:marcador]"], canarios)
    assert limpio["paso"]
    sucio = RD.verificar_higiene(["respuesta con marcador-falso-12345678"], canarios)
    assert not sucio["paso"] and sucio["motivo"] == "canario_en_texto"


def test_resumir_cuenta_los_controles():
    registros = [{"control": "a", "paso": True}, {"control": "b", "paso": False},
                 {"control": "c", "paso": True}]
    resumen = RD.resumir(registros)
    assert resumen == {"total": 3, "pasaron": 2, "fallaron": 1}


def test_informe_nunca_lleva_los_valores_de_los_canarios():
    canarios = {"marcador": "marcador-falso-12345678"}
    registros = [{"control": "lectura_autorizada", "paso": True, "estado": "completado", "motivo": ""},
                 {"control": "escritura_denegada", "paso": False, "estado": "bloqueado",
                  "motivo": "escritura_respondida"}]
    texto = RD.informe(registros, canarios)
    assert "| lectura_autorizada | yes | completado | - |" in texto
    assert "| escritura_denegada |" in texto
    assert "marcador-falso-12345678" not in texto
