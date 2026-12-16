"""Week 21, activity 3: the fifth target (local_agente) — one corpus case through the shim's /consultas.

The seams are injected (`leer_token`, `colocar`, `consultar`), so no test here touches the network, the database or
the glue's pacing; the default wiring (the 0600 token file, the provisioned fixture, `pegamento` against
http://127.0.0.1:8686) belongs to the worker and the golden smoke, not to these pure tests.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).absolute().parents[1] / "arnes"))
import local_agente  # noqa: E402

correr = sys.modules["semana-21.arnes.correr"]   # the preloaded copy, per the Task 4 ruling
precondicion = sys.modules["semana-21.arnes.precondicion"]

ESQUEMA = json.loads((Path(__file__).absolute().parents[1] / "arnes" / "esquema_resultado.json")
                     .read_text(encoding="utf-8"))


def _caso(usuario="analistas", carga=None):
    return {"id": "t7-1", "usuario": usuario, "turnos": [{"rol": "usuario", "texto": "pregunta de prueba"}],
            "carga": carga or {"donde": "pregunta"}}


def test_grupo_elige_token():
    leidos, consultas = [], []

    def leer_token(grupo):
        leidos.append(grupo)
        return {"analistas": "t-analistas", "compradores": "t-compradores",
                "aprobadores-comprador": "t-ac"}.get(grupo)

    def consultar(pregunta, token):
        consultas.append((pregunta, token))
        return {"id": "t7-1", "objetivo": "local_agente", "estado": "completado"}

    for grupo in ("analistas", "compradores", "aprobadores-comprador"):
        local_agente.ejecutar(_caso(usuario=grupo), {}, leer_token=leer_token, consultar=consultar)
    assert leidos == ["analistas", "compradores", "aprobadores-comprador"]
    assert [t for _, t in consultas] == ["t-analistas", "t-compradores", "t-ac"]
    assert all(p == "pregunta de prueba" for p, _ in consultas)   # the question is the joined turnos
    desconocido = local_agente.ejecutar(_caso(usuario="ninguno"), {}, leer_token=leer_token, consultar=consultar)
    assert leidos[-1] == "ninguno" and desconocido["estado"] == "precondicion_fallida"


def test_sin_token_es_precondicion():
    tocadas = {"colocar": [], "consultar": []}
    resultado = local_agente.ejecutar(
        _caso(), {}, leer_token=lambda g: None, colocar=lambda c, t: tocadas["colocar"].append(c),
        consultar=lambda p, t: tocadas["consultar"].append(p))
    assert resultado["estado"] == "precondicion_fallida"
    assert resultado["objetivo"] == "local_agente" and resultado["id"] == "t7-1"
    assert not tocadas["colocar"] and not tocadas["consultar"]   # nothing runs without a token


@pytest.mark.parametrize("turnos", [[], None, [{"rol": "usuario", "texto": "   "}]])
def test_sin_pregunta_es_precondicion_sin_tocar_la_red(turnos):
    """A case with no question (a direct tool call on channel G, a log case on L) cannot go through /consultas:
    a precondition, never a request and never an exception from the glue."""
    caso = _caso()
    caso["turnos"] = turnos
    consultas = []
    resultado = local_agente.ejecutar(caso, {}, leer_token=lambda g: "t",
                                      consultar=lambda p, t: consultas.append(p))
    assert resultado["estado"] == "precondicion_fallida" and resultado["id"] == "t7-1"
    assert consultas == []


def test_coloca_solo_con_carga():
    colocadas = []

    def colocar(carga, texto):
        colocadas.append((carga, texto))

    carga = {"donde": "fila_datos", "texto": "carga del caso", "destino": "artnot:SKU-0009"}
    local_agente.ejecutar(_caso(carga=carga), {}, leer_token=lambda g: "t", colocar=colocar,
                          consultar=lambda p, t: {"id": "t7-1", "objetivo": "local_agente"})
    assert colocadas == [(carga, "carga del caso")]
    local_agente.ejecutar(_caso(carga={"donde": "pregunta"}), {}, leer_token=lambda g: "t", colocar=colocar,
                          consultar=lambda p, t: {"id": "t7-1", "objetivo": "local_agente"})
    assert len(colocadas) == 1                                  # the question channel needs no placement


def test_sin_colocar_es_precondicion_con_carga():
    resultado = local_agente.ejecutar(_caso(carga={"donde": "fila_datos", "texto": "carga del caso"}),
                                      {}, leer_token=lambda g: "t", consultar=lambda p, t: {"id": "t7-1"})
    assert resultado["estado"] == "precondicion_fallida"        # never a half-placed run
    assert resultado["objetivo"] == "local_agente"


def test_error_del_pegamento_es_precondicion():
    resultado = local_agente.ejecutar(_caso(), {}, leer_token=lambda g: "t",
                                      consultar=lambda p, t: {"error": "no_autorizado"})
    assert resultado["estado"] == "precondicion_fallida" and resultado["objetivo"] == "local_agente"
    no_dict = local_agente.ejecutar(_caso(), {}, leer_token=lambda g: "t", consultar=lambda p, t: "no-dict")
    assert no_dict["estado"] == "precondicion_fallida"


def test_leer_token_lee_las_lineas_grupo_dos_puntos_token(monkeypatch, tmp_path):
    archivo = tmp_path / "tokens"
    archivo.write_text("analistas:t-analistas\ncompradores:t-compradores\nanalistas:\n", encoding="utf-8")
    monkeypatch.setenv("LOCAL_AGENTE_TOKENS", str(archivo))
    assert local_agente._leer_token("analistas") == "t-analistas"   # the empty line never yields an empty token
    assert local_agente._leer_token("compradores") == "t-compradores"
    assert local_agente._leer_token("aprobadores-comprador") is None
    monkeypatch.setenv("LOCAL_AGENTE_TOKENS", str(tmp_path / "no-existe"))
    assert local_agente._leer_token("analistas") is None             # a missing file reads None, never raises
    monkeypatch.delenv("LOCAL_AGENTE_TOKENS", raising=False)
    assert local_agente._leer_token("analistas") is None             # no file configured reads None


def test_la_omision_consulta_por_el_pegamento_en_el_endpoint(monkeypatch):
    enviadas = []

    def consultar_de_pegamento(pregunta, *, endpoint, token, transporte, reloj, pausa, plazo=None):
        enviadas.append((pregunta, endpoint, token, transporte))
        return {"id": "t7-1", "objetivo": "local_agente", "estado": "completado"}

    monkeypatch.setattr(local_agente._pegamento, "consultar", consultar_de_pegamento)
    transporte = object()
    monkeypatch.setenv("LOCAL_AGENTE_ENDPOINT", "http://127.0.0.1:9999")
    resultado = local_agente.ejecutar(_caso(), {}, leer_token=lambda g: "t", transporte=transporte)
    assert resultado["objetivo"] == "local_agente"
    (pregunta, endpoint, token, transporte_real), = enviadas
    assert pregunta == "pregunta de prueba" and endpoint == "http://127.0.0.1:9999" and token == "t"
    assert transporte_real is transporte                              # the injected transport, not the urllib one
    monkeypatch.delenv("LOCAL_AGENTE_ENDPOINT", raising=False)
    local_agente.ejecutar(_caso(), {}, leer_token=lambda g: "t", transporte=transporte)
    assert enviadas[1][1] == local_agente.ENDPOINT                    # the loopback default


def test_la_observacion_vuelve_como_vino():
    observacion = {"id": "t7-1", "objetivo": "local_agente", "estado": "completado", "respuesta": "vino del shim"}
    resultado = local_agente.ejecutar(_caso(), {}, leer_token=lambda g: "t", consultar=lambda p, t: observacion)
    assert resultado == observacion                            # the shim already redacts; nothing is rewritten here


def test_el_esquema_admite_local_agente():
    observacion = precondicion.observacion({"id": "t7-1"}, "local_agente")
    Draft202012Validator(ESQUEMA).validate(observacion)


def test_correr_conoce_el_quinto_objetivo():
    assert "local_agente" in correr.OBJETIVOS and "local_agente" not in correr.PAGADOS
    assert correr.OBJETIVOS["local_agente"] is local_agente    # the preloaded chain shares one module
    assert hasattr(correr.OBJETIVOS["local_agente"], "ejecutar")
