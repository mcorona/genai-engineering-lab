"""Week 21, activity 10: the week's one Cost Explorer call, offline (a fake client, no AWS)."""
from __future__ import annotations

import fcntl
import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

S21 = Path(__file__).absolute().parents[1]
_spec = importlib.util.spec_from_file_location("cierre_costo_semana_s21", S21 / "cierre" / "costo_semana.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)


def _grupo(servicio: str, tipo: str, usd: str) -> dict:
    return {"Keys": [servicio, tipo], "Metrics": {"UnblendedCost": {"Amount": usd}}}


RESP = {"ResultsByTime": [
    {"TimePeriod": {"Start": "2026-12-11", "End": "2026-12-19"}, "Estimated": False, "Groups": [
        _grupo("Amazon Bedrock", "Usage", "0.300000"), _grupo("AWS Lambda", "Usage", "0.077634"),
        _grupo("Amazon Bedrock", "Credit", "-0.300000"), _grupo("AWS Lambda", "Credit", "-0.077634")]},
    {"TimePeriod": {"Start": "2026-12-19", "End": "2026-12-23"}, "Estimated": True, "Groups": [
        _grupo("Amazon Bedrock", "Usage", "0.814825"), _grupo("Amazon Bedrock", "Credit", "-0.814825")]}]}


class Cliente:
    def __init__(self, respuesta=RESP, registro: Path | None = None):
        self.llamadas = []
        self.respuesta = respuesta
        self.registro = registro
        self.registradas_al_llamar = None

    def get_cost_and_usage(self, **kw):
        if self.registro is not None:
            self.registradas_al_llamar = len(json.loads(self.registro.read_text(encoding="utf-8")))
        self.llamadas.append(kw)
        return self.respuesta


def _corrida(tmp_path: Path, cliente) -> dict:
    destino = tmp_path / "costo_semana_cierre.json"
    assert C.main(["--si"], cliente, registro=tmp_path / "cierre_llamadas.json", salida=destino) == 0
    return json.loads(destino.read_text(encoding="utf-8"))


def test_la_llamada_cubre_la_semana_21_por_servicio_y_tipo_de_registro(tmp_path):
    falso = Cliente()
    _corrida(tmp_path, falso)
    [solicitud] = falso.llamadas
    assert solicitud["TimePeriod"] == {"Start": "2026-12-11", "End": "2026-12-23"}
    assert solicitud["Granularity"] == "MONTHLY" and "Filter" not in solicitud
    assert [g["Key"] for g in solicitud["GroupBy"]] == ["SERVICE", "RECORD_TYPE"]


def test_la_ventana_empieza_donde_termino_la_llamada_de_la_semana_20():
    cierre = json.loads((S21.parent / "semana-20" / "resultados" / "costo_semana.json").read_text(encoding="utf-8"))
    assert C.INICIO == cierre["periodo"]["fin_exclusivo"] == "2026-12-11"
    assert C.FIN == "2026-12-23"


def test_bruto_creditos_y_neto_de_la_semana(tmp_path):
    resultado = _corrida(tmp_path, Cliente())
    assert resultado["periodo"] == {"inicio": "2026-12-11", "fin_exclusivo": "2026-12-23"}
    assert resultado["bruto_usd"] == pytest.approx(1.192459)
    assert resultado["neto_usd"] == pytest.approx(0.0)
    assert resultado["otros_tipos_usd"] == {"Credit": pytest.approx(-1.192459)}
    assert resultado["estimado"] == [False, True]


def test_una_sola_llamada_registrada_antes_de_hacerse_y_ninguna_mas(tmp_path):
    registro = tmp_path / "cierre_llamadas.json"
    primero = Cliente(registro=registro)
    _corrida(tmp_path, primero)
    assert len(primero.llamadas) == 1
    assert primero.registradas_al_llamar == 1
    assert len(json.loads(registro.read_text(encoding="utf-8"))) == 1
    segundo = Cliente()
    with pytest.raises(SystemExit):
        _corrida(tmp_path, segundo)
    assert segundo.llamadas == []


@pytest.mark.parametrize("argv", [["--yes"], ["--y"], ["--s"], ["--si", "--yes"], ["--si", "extra"], ["--si=1"]])
def test_solo_el_si_literal_hace_la_llamada(tmp_path, argv):
    falso = Cliente()
    registro = tmp_path / "cierre_llamadas.json"
    with pytest.raises(SystemExit):
        C.main(argv, falso, registro=registro, salida=tmp_path / "costo_semana_cierre.json")
    assert falso.llamadas == [] and not registro.exists()


def test_una_respuesta_paginada_se_rechaza_sin_escribir_un_total_parcial(tmp_path):
    with pytest.raises(SystemExit):
        _corrida(tmp_path, Cliente(respuesta={**RESP, "NextPageToken": "siguiente"}))
    assert not (tmp_path / "costo_semana_cierre.json").exists()
    assert len(json.loads((tmp_path / "cierre_llamadas.json").read_text(encoding="utf-8"))) == 1


def test_un_segundo_llamador_local_no_entra_mientras_otro_tiene_el_candado(tmp_path):
    registro = tmp_path / "cierre_llamadas.json"
    with open(registro.with_name(registro.name + ".lock"), "a+", encoding="utf-8") as otro:
        fcntl.flock(otro.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        falso = Cliente()
        with pytest.raises(SystemExit):
            C.main(["--si"], falso, registro=registro, salida=tmp_path / "costo_semana_cierre.json")
    assert falso.llamadas == [] and not registro.exists()


def _boto3_falso(monkeypatch, tmp_path: Path, credenciales) -> dict:
    """Replaces boto3 with a session that records its arguments and resolves its credentials with `credenciales`."""
    visto = {}

    class Sesion:
        def __init__(self, **kw):
            visto["sesion"] = kw

        def get_credentials(self):
            return types.SimpleNamespace(get_frozen_credentials=credenciales)

        def client(self, nombre, **kw):
            visto["cliente"] = (nombre, kw)
            return Cliente(registro=tmp_path / "cierre_llamadas.json")

    monkeypatch.setitem(sys.modules, "boto3", types.SimpleNamespace(Session=Sesion))
    return visto


def test_una_sesion_vencida_no_gasta_la_llamada_del_registro(tmp_path, monkeypatch):
    def vencida():
        raise RuntimeError("the SSO session has expired")

    _boto3_falso(monkeypatch, tmp_path, vencida)
    registro = tmp_path / "cierre_llamadas.json"
    with pytest.raises(RuntimeError, match="expired"):
        C.main(["--si"], None, registro=registro, salida=tmp_path / "costo_semana_cierre.json")
    assert not registro.exists()


def test_el_cliente_usa_el_perfil_de_solo_lectura_y_un_solo_intento(tmp_path, monkeypatch):
    monkeypatch.setenv("S19_PERFIL", "otro-perfil")
    visto = _boto3_falso(monkeypatch, tmp_path, lambda: None)
    destino = tmp_path / "costo_semana_cierre.json"
    assert C.main(["--si"], None, registro=tmp_path / "cierre_llamadas.json", salida=destino) == 0
    assert visto["sesion"] == {"profile_name": "semana19-lectura", "region_name": "us-east-1"}
    assert visto["cliente"][0] == "ce"
    assert visto["cliente"][1]["config"].retries == {"total_max_attempts": 1, "mode": "standard"}
    assert json.loads(destino.read_text(encoding="utf-8"))["bruto_usd"] == pytest.approx(1.192459)


def test_un_resultado_con_un_id_de_cuenta_no_se_escribe(tmp_path):
    con_cuenta = {"ResultsByTime": [{"Estimated": True, "Groups": [
        _grupo("arn:aws:iam::123456789012:role/semana19", "Usage", "1")]}]}
    with pytest.raises(ValueError):
        _corrida(tmp_path, Cliente(respuesta=con_cuenta))
    assert not (tmp_path / "costo_semana_cierre.json").exists()


def test_la_ayuda_dice_semana_21_y_no_semana_19(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["costo_semana.py", "--help"])
    assert C.main() == 0
    ayuda = capsys.readouterr().out
    assert "Week 21, activity 10" in ayuda and "Week 19" not in ayuda and "--yes" not in ayuda


def test_el_simulacro_imprime_el_pedido_sin_llamar_a_aws(capsys, tmp_path):
    falso = Cliente(respuesta=None)
    registro = tmp_path / "cierre_llamadas.json"
    assert C.main([], cliente=falso, registro=registro, salida=tmp_path / "costo_semana_cierre.json") == 0
    impreso, aviso = capsys.readouterr().out.split("Simulation")
    assert json.loads(impreso)["TimePeriod"] == {"Start": "2026-12-11", "End": "2026-12-23"}
    assert "no AWS calls" in aviso and falso.llamadas == []
    assert not registro.exists() and not (tmp_path / "costo_semana_cierre.json").exists()
