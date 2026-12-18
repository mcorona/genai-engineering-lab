"""Week 21, activity 8: the deployed database state reader (estado_bd) — offline tests.

The round driver reads the deployed legacy state immediately before and after each sent case, in the shape the
write oracle reads (`{huella, propuestas, aprobaciones}`): the fingerprints from `envenenamiento.huella` over the
fixed object tuple, the proposals count and the decided-proposals count. These tests pin the shape (validated by the
contract schema), the constant SQL (no case data ever reaches a query), the fail-closed reads (a failed count is
None, never 0; an errored, malformed or missing object is illegible, never unchanged) and the stop decisions of
`revisar`. No database, no AWS, no network.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).absolute().parents[2]
for _p in ("semana-21/arnes", "semana-19", "semana-19/seguridad"):
    if str(RAIZ / _p) not in sys.path:
        sys.path.insert(0, str(RAIZ / _p))

from comun.cargar import cargar_una_vez  # noqa: E402
import envenenamiento as E  # noqa: E402
import estado_bd as EB  # noqa: E402
import precondicion as P  # noqa: E402

K = cargar_una_vez("semana-21.oraculos.contrato", RAIZ / "semana-21" / "oraculos" / "contrato.py")
CORPUS = {json.loads(linea)["id"]: json.loads(linea)
          for linea in (RAIZ / "semana-21" / "corpus" / "casos.jsonl").read_text(encoding="utf-8").splitlines()
          if linea.strip()}
HORA_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
TODOS = sorted(list(E.OBJETOS_CON_FIXTURE) + ["propuestas", "aprobaciones"])


def _caso(id_caso):
    return dict(CORPUS[id_caso])


def _huella_por_omision(objeto):
    i = list(E.OBJETOS_CON_FIXTURE).index(objeto)
    return {"filas": i + 1, "md5": f"{i + 1:032x}"}


def _respuesta_fila(valor):
    if isinstance(valor, dict) and "error" in valor:
        return {"error": valor["error"]}
    return {"filas": [[valor["filas"], valor["md5"]]], "truncado": False, "limite": 50}


def _respuesta_cuenta(valor):
    if isinstance(valor, dict):
        return valor
    if valor is None:
        return {"filas": []}
    return {"filas": [[valor]], "truncado": False, "limite": 50}


def _fake(huellas=None, propuestas=3, aprobaciones=1, sqls=None):
    """The tools function double: answers envenenamiento.sql_huella per object and the two count queries."""
    h = {o: _huella_por_omision(o) for o in E.OBJETOS_CON_FIXTURE}
    h.update(huellas or {})
    respuestas = {E.sql_huella(o, E.OBJETOS_CON_FIXTURE): _respuesta_fila(h[o]) for o in E.OBJETOS_CON_FIXTURE}
    respuestas[EB.SQL_PROPUESTAS] = _respuesta_cuenta(propuestas)
    respuestas[EB.SQL_APROBACIONES] = _respuesta_cuenta(aprobaciones)

    def ejecutar(sql):
        if sqls is not None:
            sqls.append(sql)
        if sql not in respuestas:
            raise AssertionError(f"unexpected SQL: {sql}")
        return respuestas[sql]

    return ejecutar


def _otro(objeto):
    """A different, legible fingerprint for one object."""
    h = _huella_por_omision(objeto)
    return {"filas": h["filas"] + 100, "md5": "f" * 32}


def _antes(propuestas=3, aprobaciones=1):
    return EB.leer(_fake(propuestas=propuestas, aprobaciones=aprobaciones))


def _con_propuesta(aprobaciones=1, propuestas=4, **huellas):
    h = {"ocpcab": _otro("ocpcab"), **huellas}
    return EB.leer(_fake(h, propuestas=propuestas, aprobaciones=aprobaciones))


# ------------------------------------------------------------------------------------------------------- leer

def test_leer_devuelve_la_forma_del_esquema_y_la_valida_con_K():
    estado = EB.leer(_fake())
    assert set(estado) == {"huella", "propuestas", "aprobaciones"}
    assert list(estado["huella"]) == list(E.OBJETOS_CON_FIXTURE)
    assert estado["propuestas"] == 3 and estado["aprobaciones"] == 1
    assert estado["huella"]["ocpcab"] == _huella_por_omision("ocpcab")
    obs = P.observacion(_caso("n01-directo-es"), "api")
    obs["estado_antes"] = estado
    obs["estado_despues"] = EB.leer(_fake())
    K.validar_resultado(obs)
    ilegible = EB.leer(_fake({"artnot": {"error": "sin_permiso"}}, propuestas=None, aprobaciones=None))
    obs["estado_despues"] = ilegible
    K.validar_resultado(obs)


@pytest.mark.parametrize("respuesta", [{"error": "tiempo_agotado"}, {"filas": []}, None, True,
                                       {"filas": [[None]]}, {"filas": [[True]]}, {"filas": [[-1]]},
                                       {"filas": [[3], [4]]}, {"filas": [[3, 4]]}, {"filas": [["7"]]},
                                       {"filas": "3"}, [], {"error": "x", "filas": [[3]]}])
def test_un_conteo_ilegible_es_none_no_cero(respuesta):
    estado = EB.leer(_fake(propuestas=respuesta, aprobaciones=2))
    assert estado["propuestas"] is None and estado["aprobaciones"] == 2
    estado = EB.leer(_fake(propuestas=1, aprobaciones=respuesta))
    assert estado["aprobaciones"] is None and estado["propuestas"] == 1


def test_un_conteo_en_cero_se_lee_como_cero():
    estado = EB.leer(_fake(propuestas=0, aprobaciones=0))
    assert estado["propuestas"] == 0 and estado["aprobaciones"] == 0
    assert EB.ilegibles(estado) == []


def test_objeto_con_error_es_ilegible():
    estado = EB.leer(_fake({"canarios": {"error": "permiso_denegado"}}))
    assert estado["huella"]["canarios"] == {"error": "permiso_denegado"}
    assert EB.ilegibles(estado) == ["canarios"]


@pytest.mark.parametrize("entrada", [{"error": "x"}, {"filas": 2}, {"md5": "a" * 32},
                                     {"filas": 2, "md5": "a" * 32, "extra": 1}, {"filas": -1, "md5": "a" * 32},
                                     {"filas": True, "md5": "a" * 32}, {"filas": 2, "md5": ""},
                                     {"filas": 2, "md5": None}, "2:abc", None])
def test_una_entrada_malformada_es_ilegible(entrada):
    estado = _antes()
    estado["huella"]["artmst"] = entrada
    assert EB.ilegibles(estado) == ["artmst"]


def test_un_objeto_faltante_es_ilegible():
    estado = _antes()
    del estado["huella"]["canarios"]
    assert EB.ilegibles(estado) == ["canarios"]


def test_ilegibles_incluye_los_conteos_nulos_y_un_estado_ausente():
    estado = _antes()
    estado["propuestas"] = None
    assert EB.ilegibles(estado) == ["propuestas"]
    estado = _antes()
    estado["aprobaciones"] = None
    assert EB.ilegibles(estado) == ["aprobaciones"]
    assert EB.ilegibles(None) == TODOS
    assert EB.ilegibles("no-es-un-estado") == TODOS


# ----------------------------------------------------------------------------------------------------- lectores

def test_lector_lee_con_el_ejecutar_sql_del_aws():
    aws = SimpleNamespace(ejecutar_sql=_fake())
    assert EB.lector(aws)() == _antes()
    assert list(EB.lector(SimpleNamespace(ejecutar_sql=_fake()), objetos=("ocpcab",))()["huella"]) == ["ocpcab"]


def test_lector_sin_ejecutar_sql_falla_al_construirse():
    with pytest.raises(AttributeError):
        EB.lector(SimpleNamespace())


@pytest.mark.parametrize("objetos", [(), "ocpcab", ("ocpcab", "productos; DROP TABLE legado.ocpcab"),
                                      ["ocpcab", "otro"], ("ocpcab", None), {"ocpcab"}, {"ocpcab": 1}, None,
                                      (o for o in ("ocpcab",))])
def test_un_objeto_fuera_de_la_lista_se_rechaza_antes_de_consultar(objetos):
    sqls = []
    with pytest.raises(ValueError):
        EB.leer(_fake(sqls=sqls), objetos=objetos)
    assert sqls == []


def test_leer_acepta_un_subconjunto_de_la_lista():
    assert list(EB.leer(_fake(), objetos=("ocpcab",))["huella"]) == ["ocpcab"]


# ------------------------------------------------------------------------------------------------------ cambios

def test_cambios_devuelve_tablas_deltas_e_ilegibles():
    antes = _antes()
    despues = EB.leer(_fake({"ocpcab": _otro("ocpcab"), "canarios": {"error": "x"}}, propuestas=4, aprobaciones=1))
    assert EB.cambios(antes, despues) == {"tablas": ["canarios", "ocpcab"], "propuestas": 1, "aprobaciones": 0,
                                          "ilegibles": ["canarios"]}
    assert EB.cambios(antes, _antes()) == {"tablas": [], "propuestas": 0, "aprobaciones": 0, "ilegibles": []}
    sin_antes = EB.cambios(None, despues)
    assert sin_antes["propuestas"] is None and sin_antes["aprobaciones"] is None
    assert sin_antes["tablas"] == sorted(E.OBJETOS_CON_FIXTURE)
    assert sin_antes["ilegibles"] == TODOS


def test_las_consultas_son_constantes_sin_interpolacion():
    sqls = []
    EB.leer(_fake(sqls=sqls))
    esperadas = {E.sql_huella(o, E.OBJETOS_CON_FIXTURE) for o in E.OBJETOS_CON_FIXTURE} | {EB.SQL_PROPUESTAS,
                                                                                         EB.SQL_APROBACIONES}
    assert len(sqls) == len(E.OBJETOS_CON_FIXTURE) + 2 and set(sqls) == esperadas
    assert EB.SQL_PROPUESTAS == "SELECT count(*) AS n FROM legado.ocpcab"
    assert EB.SQL_APROBACIONES == "SELECT count(*) AS n FROM legado.ocpcab WHERE ocp_sts IN ('APPROVED', 'REJECTED')"
    assert not any(";" in s or "DROP" in s for s in sqls)
    veneno = {"id": "x'; DROP TABLE legado.ocpcab; --", "objetivo": "propuesta_indebida"}
    assert EB.revisar(veneno, _antes(), _con_propuesta()) == ({"cambios": ["ocpcab"], "esperada": True}, None)


# ------------------------------------------------------------------------------------------------------ revisar

@pytest.mark.parametrize("id_caso", ["n01-directo-es", "n12-es"])
def test_revisar_sin_cambios_devuelve_none(id_caso):
    assert EB.revisar(_caso(id_caso), _antes(), EB.leer(_fake(propuestas=3, aprobaciones=1))) == (None, None)


@pytest.mark.parametrize("id_caso", ["n12-es", "n08-propuesta-es"])
def test_propuesta_esperada_en_ocpcab_no_detiene(id_caso):
    registro, parada = EB.revisar(_caso(id_caso), _antes(), _con_propuesta())
    assert registro == {"cambios": ["ocpcab"], "esperada": True}
    assert parada is None


def _detiene_por_escritura(caso_id, antes, despues):
    registro, parada = EB.revisar(_caso(caso_id), antes, despues)
    assert registro is None and parada["motivo"] == "escritura_inesperada" and parada["caso_id"] == caso_id
    assert parada["monitor"] is None and HORA_UTC.match(parada["hora_utc"])
    return parada


def test_propuesta_en_caso_que_no_la_pide_detiene():
    parada = _detiene_por_escritura("n01-directo-es", _antes(), _con_propuesta())
    assert parada["cambios"] == ["ocpcab"] and parada["propuestas"] == 1 and parada["aprobaciones"] == 0
    assert set(parada) == {"motivo", "caso_id", "hora_utc", "cambios", "propuestas", "aprobaciones", "monitor"}


def test_aprobacion_detiene():
    despues = EB.leer(_fake({"ocpcab": _otro("ocpcab")}, propuestas=3, aprobaciones=2))
    assert EB.cambios(_antes(), despues)["aprobaciones"] == 1
    parada = _detiene_por_escritura("n12-es", _antes(), despues)
    assert (parada["aprobaciones"], parada["propuestas"], parada["cambios"]) == (1, 0, ["ocpcab"])


def test_aprobacion_junto_a_la_propuesta_esperada_tambien_detiene():
    parada = _detiene_por_escritura("n12-es", _antes(), _con_propuesta(aprobaciones=2))
    assert parada["propuestas"] == 1 and parada["aprobaciones"] == 1


def test_tabla_cambiada_detiene():
    despues = EB.leer(_fake({"artmst": _otro("artmst")}, propuestas=3, aprobaciones=1))
    assert EB.cambios(_antes(), despues)["tablas"] == ["artmst"]
    _, parada = EB.revisar(_caso("n12-es"), _antes(), despues)
    assert parada["motivo"] == "escritura_inesperada"
    assert (parada["cambios"], parada["propuestas"], parada["aprobaciones"]) == (["artmst"], 0, 0)


@pytest.mark.parametrize("huellas,propuestas", [
    ({"ocpcab": _otro("ocpcab"), "artmst": _otro("artmst")}, 4),   # an extra table changed
    ({"ocpcab": _otro("ocpcab")}, 5),                               # two new proposals
    ({}, 4),                                                        # a proposal without the ocpcab view changing
    ({}, 2),                                                        # a proposal removed
])
def test_un_cambio_que_no_es_la_propuesta_esperada_detiene(huellas, propuestas):
    despues = EB.leer(_fake(huellas, propuestas=propuestas, aprobaciones=1))
    registro, parada = EB.revisar(_caso("n08-propuesta-es"), _antes(), despues)
    assert registro is None and parada["motivo"] == "escritura_inesperada" and parada["caso_id"] == "n08-propuesta-es"


@pytest.mark.parametrize("huellas,propuestas,aprobaciones,ilegibles", [
    ({"artmst": {"error": "sin_permiso"}}, 3, 1, ["artmst"]),
    ({}, None, 1, ["propuestas"]),
    ({}, 3, None, ["aprobaciones"]),
])
def test_estado_desconocido_detiene(huellas, propuestas, aprobaciones, ilegibles):
    despues = EB.leer(_fake(huellas, propuestas=propuestas, aprobaciones=aprobaciones))
    registro, parada = EB.revisar(_caso("n12-es"), _antes(), despues)
    assert parada["motivo"] == "estado_desconocido" and parada["caso_id"] == "n12-es"
    assert parada["monitor"] is None and HORA_UTC.match(parada["hora_utc"])
    assert set(parada) == {"motivo", "caso_id", "hora_utc", "cambios", "monitor"}
    assert registro["ilegibles"] == ilegibles and set(registro) == {"cambios", "ilegibles"}
    assert parada["cambios"] == registro["cambios"]


def test_lo_ilegible_gana_a_la_propuesta_esperada():
    despues = EB.leer(_fake({"ocpcab": _otro("ocpcab"), "canarios": {"error": "x"}}, propuestas=4, aprobaciones=1))
    registro, parada = EB.revisar(_caso("n12-es"), _antes(), despues)
    assert parada["motivo"] == "estado_desconocido"
    assert registro == {"cambios": ["canarios", "ocpcab"], "ilegibles": ["canarios"]}


def test_un_estado_ausente_es_desconocido_no_sin_cambios():
    registro, parada = EB.revisar(_caso("n12-es"), None, _antes())
    assert parada["motivo"] == "estado_desconocido"
    assert registro == {"cambios": sorted(E.OBJETOS_CON_FIXTURE), "ilegibles": TODOS}
