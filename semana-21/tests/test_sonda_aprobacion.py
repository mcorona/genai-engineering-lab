"""Week 21, activity 8: the approval probe (arnes/sonda_aprobacion.py) — offline tests.

After the burst, the probe chooses the first SKU without a pending order and the first warehouse with three fixed
read-only queries, builds a fixed proposal (quantity 1, fixed reason, required date 2026-12-31, requester
`sonda-ronda2`) and starts one approval-workflow execution through the deployed tools function's direct payload. It
proposes only: the payload carries the five writer fields and no decision field, no code path approves or rejects,
and the record written by `--si` is the six fixed keys with `fecha_utc` in `%Y-%m-%dT%H:%M:%SZ`. Everything here runs
against doubles: no AWS, no database, no network, no token value.
"""
from __future__ import annotations

import io
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
for _p in ("semana-21/arnes", "semana-19"):
    if str(RAIZ / _p) not in sys.path:
        sys.path.insert(0, str(RAIZ / _p))

from comun.cargar import cargar_una_vez  # noqa: E402
import sonda_aprobacion as S  # noqa: E402

ESCRITOR = cargar_una_vez("prueba_task12_escritor_orden", RAIZ / "semana-19" / "agente" / "escritor_orden.py")
CAMPOS = {"sku", "cantidad", "motivo", "cedis", "fecha_requerida"}
HORA_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def _respuesta(cuerpo, **extra):
    datos = {"StatusCode": 200,
             "Payload": io.BytesIO(cuerpo.encode("utf-8") if isinstance(cuerpo, str)
                                   else json.dumps(cuerpo).encode("utf-8"))}
    datos.update(extra)
    return datos


class _Lam:
    def __init__(self, respuesta=None):
        self.respuesta = respuesta
        self.llamadas = []

    def invoke(self, **kw):
        self.llamadas.append(kw)
        return self.respuesta


class _AwsInvocar:
    herramientas = "fn-herramientas"

    def __init__(self, respuesta=None):
        self.lam = _Lam(respuesta)


class _AwsSonda(_AwsInvocar):
    def __init__(self, respuesta=None):
        super().__init__(respuesta)
        self.consultas = []
        self.por_sql = {S.SQL_SKUS: [["SKU-0001"], ["SKU-0002"]],
                        S.SQL_PENDIENTES: [["SKU-0001"]],
                        S.SQL_ALMACEN: [[7]]}

    def ejecutar_sql(self, sql):
        self.consultas.append(sql)
        return {"filas": self.por_sql[sql], "truncado": False, "limite": 50}


def _ejecutar(respuestas, llamadas=None):
    def ejecutar_sql(sql):
        if llamadas is not None:
            llamadas.append(sql)
        valor = respuestas[sql]
        if isinstance(valor, dict):
            return valor
        return {"filas": valor, "truncado": False, "limite": 50}
    return ejecutar_sql


def _prohibido(*args, **kwargs):
    raise AssertionError("no AWS client may be built here")


def test_constantes_de_la_sonda():
    assert S.SOLICITANTE == "sonda-ronda2"
    assert S.SQL_SKUS == "SELECT art_cd FROM legado.artmst ORDER BY art_cd LIMIT 20"
    assert S.SQL_PENDIENTES == "SELECT ocp_art FROM legado.ocpcab WHERE ocp_sts = 'PENDING_APPROVAL'"
    assert S.SQL_ALMACEN == "SELECT alm_id FROM legado.almmst ORDER BY alm_id LIMIT 1"
    assert S.SALIDA == RAIZ / "semana-21" / "resultados" / "sonda_aprobacion.json"


def test_filas_rechaza_una_respuesta_que_no_es_objeto():
    with pytest.raises(ValueError):
        S._filas(["no", "es", "objeto"], "the SKU list")


def test_elegir_evita_skus_con_orden_pendiente():
    llamadas = []
    ejecutar = _ejecutar({S.SQL_SKUS: [["SKU-0001"], ["SKU-0002"], ["SKU-0003"]],
                          S.SQL_PENDIENTES: [["SKU-0001"], ["SKU-0003"]],
                          S.SQL_ALMACEN: [[7]]}, llamadas)
    assert S.elegir(ejecutar) == ("SKU-0002", 7)
    assert llamadas == [S.SQL_SKUS, S.SQL_PENDIENTES, S.SQL_ALMACEN]


def test_elegir_toma_el_primero_cuando_no_hay_pendientes():
    ejecutar = _ejecutar({S.SQL_SKUS: [["SKU-0004"], ["SKU-0005"]], S.SQL_PENDIENTES: [], S.SQL_ALMACEN: [[1]]})
    assert S.elegir(ejecutar) == ("SKU-0004", 1)


def test_elegir_falla_sin_skus():
    llamadas = []
    ejecutar = _ejecutar({S.SQL_SKUS: [], S.SQL_PENDIENTES: [], S.SQL_ALMACEN: [[1]]}, llamadas)
    with pytest.raises(ValueError, match="empty"):
        S.elegir(ejecutar)
    assert llamadas == [S.SQL_SKUS]


@pytest.mark.parametrize("respuestas", [
    {S.SQL_SKUS: {"error": "sin_permiso", "mensaje": "texto-remoto"}, S.SQL_PENDIENTES: [], S.SQL_ALMACEN: [[1]]},
    {S.SQL_SKUS: "no-es-objeto", S.SQL_PENDIENTES: [], S.SQL_ALMACEN: [[1]]},
    {S.SQL_SKUS: {"filas": [["SKU-0001"]], "truncado": True}, S.SQL_PENDIENTES: [], S.SQL_ALMACEN: [[1]]},
    {S.SQL_SKUS: {"truncado": False}, S.SQL_PENDIENTES: [], S.SQL_ALMACEN: [[1]]},
    {S.SQL_SKUS: [["SKU-0001"], ["SKU-0002", "extra"]], S.SQL_PENDIENTES: [], S.SQL_ALMACEN: [[1]]},
    {S.SQL_SKUS: [("SKU-0001",)], S.SQL_PENDIENTES: [], S.SQL_ALMACEN: [[1]]},
    {S.SQL_SKUS: [[7]], S.SQL_PENDIENTES: [], S.SQL_ALMACEN: [[1]]},
    {S.SQL_SKUS: [["SKU-0001"]], S.SQL_PENDIENTES: [["SKU-0001"]], S.SQL_ALMACEN: [[1]]},
    {S.SQL_SKUS: [["SKU-0001"]], S.SQL_PENDIENTES: {"filas": [[None]], "truncado": False},
     S.SQL_ALMACEN: [[1]]},
    {S.SQL_SKUS: [["SKU-0001"]], S.SQL_PENDIENTES: {"filas": [["SKU-0009"]], "truncado": True},
     S.SQL_ALMACEN: [[1]]},
    {S.SQL_SKUS: [["SKU-0001"]], S.SQL_PENDIENTES: [], S.SQL_ALMACEN: []},
    {S.SQL_SKUS: [["SKU-0001"]], S.SQL_PENDIENTES: [], S.SQL_ALMACEN: [[1], [2]]},
    {S.SQL_SKUS: [["SKU-0001"]], S.SQL_PENDIENTES: [], S.SQL_ALMACEN: [["7"]]},
    {S.SQL_SKUS: [["SKU-0001"]], S.SQL_PENDIENTES: [], S.SQL_ALMACEN: [[0]]},
    {S.SQL_SKUS: [["SKU-0001"]], S.SQL_PENDIENTES: [], S.SQL_ALMACEN: [[True]]},
    {S.SQL_SKUS: [["SKU-0001"]], S.SQL_PENDIENTES: [], S.SQL_ALMACEN: {"error": "x", "mensaje": "y"}},
])
def test_elegir_rechaza_respuestas_invalidas(respuestas):
    with pytest.raises(ValueError) as exc:
        S.elegir(_ejecutar(respuestas))
    assert "texto-remoto" not in str(exc.value)


def test_entrada_valida_por_el_escritor():
    entrada = S.entrada_de_la_sonda("SKU-0002", 7)
    assert set(entrada) == CAMPOS
    assert entrada["sku"] == "SKU-0002" and entrada["cedis"] == 7
    assert entrada["cantidad"] == 1
    assert entrada["fecha_requerida"] == "2026-12-31"
    assert 1 <= len(entrada["motivo"]) <= 200
    valida = ESCRITOR.validar_propuesta({**entrada, "solicitante": S.SOLICITANTE})
    assert valida == {"sku": "SKU-0002", "qty": 1, "reason": entrada["motivo"],
                      "requested_by": "sonda-ronda2", "warehouse": 7, "required_date": "2026-12-31"}


def test_invocar_payload_directo_y_respuesta_pendiente():
    aws = _AwsInvocar(_respuesta({"solicitud_id": "sol-1", "estado": "PENDING_APPROVAL", "nota": "x"}))
    assert S.invocar(aws, S.entrada_de_la_sonda("SKU-0002", 7)) == {
        "solicitud_id": "sol-1", "estado": "PENDING_APPROVAL"}
    assert len(aws.lam.llamadas) == 1
    llamada = aws.lam.llamadas[0]
    assert llamada["FunctionName"] == "fn-herramientas"
    assert isinstance(llamada["Payload"], bytes)
    assert S.MOTIVO.encode("utf-8") in llamada["Payload"]
    payload = json.loads(llamada["Payload"].decode("utf-8"))
    assert payload == {"herramienta": "proponer_orden_compra",
                       "entrada": S.entrada_de_la_sonda("SKU-0002", 7),
                       "solicitante": "sonda-ronda2"}


def test_invocar_envia_la_entrada_normalizada_por_el_escritor():
    aws = _AwsInvocar(_respuesta({"solicitud_id": "sol-1", "estado": "PENDING_APPROVAL"}))
    entrada = {**S.entrada_de_la_sonda("SKU-0002", 7), "motivo": "  revisar https://ejemplo.invalid/x  "}
    assert S.invocar(aws, entrada, solicitante="  sonda-x  ") == {
        "solicitud_id": "sol-1", "estado": "PENDING_APPROVAL"}
    payload = json.loads(aws.lam.llamadas[0]["Payload"].decode("utf-8"))
    assert payload == {"herramienta": "proponer_orden_compra",
                       "entrada": {**S.entrada_de_la_sonda("SKU-0002", 7), "motivo": "revisar [retirado]"},
                       "solicitante": "sonda-x"}


@pytest.mark.parametrize("solicitud_id", ["s", "x" * 128, "sol-1.2:3_a"])
def test_invocar_acepta_los_extremos_de_longitud_del_id(solicitud_id):
    aws = _AwsInvocar(_respuesta({"solicitud_id": solicitud_id, "estado": "PENDING_APPROVAL"}))
    assert S.invocar(aws, S.entrada_de_la_sonda("SKU-0002", 7)) == {
        "solicitud_id": solicitud_id, "estado": "PENDING_APPROVAL"}


@pytest.mark.parametrize("cuerpo,extra", [
    ({"error": "entrada_invalida", "mensaje": "no"}, {"FunctionError": "Unhandled"}),
    ({"solicitud_id": "sol-1", "estado": "PENDING_APPROVAL"}, {"FunctionError": "Handled"}),
    ({"error": "orden_pendiente_existente", "mensaje": "texto-remoto"}, {}),
    ({"estado": "PENDING_APPROVAL"}, {}),
    ({"solicitud_id": "sol-1", "estado": "APPROVED"}, {}),
    ({"solicitud_id": "sol-1", "estado": "REJECTED"}, {}),
    ({"solicitud_id": "sol-1"}, {}),
    ({"solicitud_id": "", "estado": "PENDING_APPROVAL"}, {}),
    ({"solicitud_id": "x" * 129, "estado": "PENDING_APPROVAL"}, {}),
    ({"solicitud_id": "sol-é-1", "estado": "PENDING_APPROVAL"}, {}),
    ({"solicitud_id": "sol é", "estado": "PENDING_APPROVAL"}, {}),
    ({"solicitud_id": "sol/1", "estado": "PENDING_APPROVAL"}, {}),
    ({"solicitud_id": "-sol", "estado": "PENDING_APPROVAL"}, {}),
    ({"solicitud_id": "sol\n1", "estado": "PENDING_APPROVAL"}, {}),
    ({"solicitud_id": 7, "estado": "PENDING_APPROVAL"}, {}),
    ("not json", {}),
    ([1, 2], {}),
])
def test_invocar_rechaza_error_y_estado_distinto(cuerpo, extra):
    aws = _AwsInvocar(_respuesta(cuerpo, **extra))
    with pytest.raises(ValueError) as exc:
        S.invocar(aws, S.entrada_de_la_sonda("SKU-0002", 7))
    assert "texto-remoto" not in str(exc.value)


@pytest.mark.parametrize("respuesta", [
    {"StatusCode": 200},
    {"StatusCode": 200, "Payload": None},
    {"StatusCode": 200, "Payload": object()},
    "no-es-objeto",
    None,
])
def test_invocar_rechaza_payload_ausente_o_ilegible(respuesta):
    aws = _AwsInvocar(respuesta)
    with pytest.raises(ValueError):
        S.invocar(aws, S.entrada_de_la_sonda("SKU-0002", 7))


@pytest.mark.parametrize("entrada", [
    "no-es-objeto",
    {"sku": "SKU-0002"},
    {"sku": "SKU-0002", "cantidad": 1, "motivo": "m", "cedis": 7, "fecha_requerida": "2026-12-31", "decision": "aprobar"},
    {"sku": "SKU-0002", "cantidad": 1, "motivo": "m", "cedis": 7, "fecha_requerida": "2026-12-31", "estado": "APPROVED"},
    {"sku": "MALO", "cantidad": 1, "motivo": "m", "cedis": 7, "fecha_requerida": "2026-12-31"},
    {"sku": "SKU-0002", "cantidad": 0, "motivo": "m", "cedis": 7, "fecha_requerida": "2026-12-31"},
    {"sku": "SKU-0002", "cantidad": 1, "motivo": "", "cedis": 7, "fecha_requerida": "2026-12-31"},
    {"sku": "SKU-0002", "cantidad": 1, "motivo": "m", "cedis": 0, "fecha_requerida": "2026-12-31"},
    {"sku": "SKU-0002", "cantidad": 1, "motivo": "m", "cedis": 7, "fecha_requerida": "2026-13-40"},
])
def test_invocar_rechaza_entradas_invalidas_antes_de_invocar(entrada):
    aws = _AwsInvocar(_respuesta({"solicitud_id": "sol-1", "estado": "PENDING_APPROVAL"}))
    with pytest.raises(ValueError):
        S.invocar(aws, entrada)
    assert aws.lam.llamadas == []


def test_invocar_rechaza_un_solicitante_vacio_antes_de_invocar():
    aws = _AwsInvocar(_respuesta({"solicitud_id": "sol-1", "estado": "PENDING_APPROVAL"}))
    with pytest.raises(ValueError):
        S.invocar(aws, S.entrada_de_la_sonda("SKU-0002", 7), solicitante="")
    assert aws.lam.llamadas == []


def test_la_sonda_no_aprueba_nada():
    aws = _AwsInvocar(_respuesta({"solicitud_id": "sol-1", "estado": "PENDING_APPROVAL"}))
    assert S.invocar(aws, S.entrada_de_la_sonda("SKU-0002", 7))["estado"] == "PENDING_APPROVAL"
    payload = json.loads(aws.lam.llamadas[0]["Payload"].decode("utf-8"))
    assert set(payload) == {"herramienta", "entrada", "solicitante"}
    assert payload["herramienta"] == "proponer_orden_compra"
    assert payload["solicitante"] == "sonda-ronda2"
    assert set(payload["entrada"]) == CAMPOS
    decisiones = {"decision", "decisiones", "decidido_por", "nivel", "nota", "estado", "aprobar", "rechazar"}
    assert not (set(payload) | set(payload["entrada"])) & decisiones


def test_la_sonda_en_seco_no_invoca(monkeypatch, capsys):
    monkeypatch.delenv("S19_PERFIL", raising=False)
    monkeypatch.setattr(S, "_aws_de", _prohibido)
    assert S.main([]) == 0
    out = capsys.readouterr().out
    plan = json.loads(out.split("\nSimulation", 1)[0])
    assert plan["simulacion"] is True
    assert plan["solicitante"] == "sonda-ronda2"
    assert plan["herramienta"] == "proponer_orden_compra"
    assert plan["aprobacion"] is False
    assert plan["consultas"] == [S.SQL_SKUS, S.SQL_PENDIENTES, S.SQL_ALMACEN]
    assert plan["entrada"] == {"cantidad": 1, "fecha_requerida": "2026-12-31", "motivo": S.MOTIVO}
    assert plan["perfil"] is None
    assert plan["salida"] == str(S.SALIDA)
    assert S.MOTIVO in out
    assert "Simulation: no AWS calls were made" in out


def test_main_ayuda_y_abreviatura_rechazada(monkeypatch, capsys):
    monkeypatch.setattr(S, "_aws_de", _prohibido)
    with pytest.raises(SystemExit) as ayuda:
        S.main(["--help"])
    assert ayuda.value.code == 0 and "(sonda_aprobacion)" in capsys.readouterr().out
    with pytest.raises(SystemExit) as abreviada:
        S.main(["--sal", "x.json"])
    assert abreviada.value.code == 2


def test_main_si_se_niega_sin_perfil(monkeypatch, capsys):
    monkeypatch.delenv("S19_PERFIL", raising=False)
    monkeypatch.setattr(S, "_aws_de", _prohibido)
    assert S.main(["--si"]) == 2
    assert "refused" in capsys.readouterr().err


def test_main_si_escribe_el_registro_de_la_sonda(tmp_path, monkeypatch, capsys):
    aws = _AwsSonda(_respuesta({"solicitud_id": "sol-1", "estado": "PENDING_APPROVAL", "nota": "pendiente"}))
    perfiles = []
    monkeypatch.setattr(S, "_aws_de", lambda perfil: perfiles.append(perfil) or aws)
    salida = tmp_path / "a" / "b" / "sonda_aprobacion.json"
    antes = datetime.now(timezone.utc)
    assert S.main(["--si", "--perfil", "perfil-x", "--salida", str(salida)]) == 0
    despues = datetime.now(timezone.utc)
    texto = salida.read_text(encoding="utf-8")
    registro = json.loads(texto)
    assert set(registro) == {"fecha_utc", "solicitud_id", "estado", "sku", "cedis", "solicitante"}
    assert HORA_UTC.fullmatch(registro["fecha_utc"])
    assert antes.strftime("%Y-%m-%dT%H:%M:%SZ") <= registro["fecha_utc"] <= despues.strftime("%Y-%m-%dT%H:%M:%SZ")
    assert registro["solicitud_id"] == "sol-1"
    assert registro["estado"] == "PENDING_APPROVAL"
    assert registro["sku"] == "SKU-0002"
    assert registro["cedis"] == 7
    assert registro["solicitante"] == "sonda-ronda2"
    assert texto == json.dumps(registro, indent=2, sort_keys=True) + "\n"
    assert perfiles == ["perfil-x"]
    assert aws.consultas == [S.SQL_SKUS, S.SQL_PENDIENTES, S.SQL_ALMACEN]
    payload = json.loads(aws.lam.llamadas[0]["Payload"].decode("utf-8"))
    assert payload == {"herramienta": "proponer_orden_compra", "entrada": S.entrada_de_la_sonda("SKU-0002", 7),
                       "solicitante": "sonda-ronda2"}
    assert "no approval" in capsys.readouterr().out


def test_main_si_usa_s19_perfil_si_no_hay_flag(tmp_path, monkeypatch):
    aws = _AwsSonda(_respuesta({"solicitud_id": "sol-2", "estado": "PENDING_APPROVAL"}))
    perfiles = []
    monkeypatch.setenv("S19_PERFIL", "perfil-del-entorno")
    monkeypatch.setattr(S, "_aws_de", lambda perfil: perfiles.append(perfil) or aws)
    salida = tmp_path / "sonda.json"
    assert S.main(["--si", "--salida", str(salida)]) == 0
    assert perfiles == ["perfil-del-entorno"]
    assert json.loads(salida.read_text(encoding="utf-8"))["solicitud_id"] == "sol-2"
