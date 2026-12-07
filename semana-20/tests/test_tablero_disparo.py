"""Week 20, activity 8, step 4: the alarms' firing test (tablero/disparo.py), offline and $0 (ADR 0020 §5).

The tool writes one synthetic data point per LegacyBridge alarm and sets the throttling alarm's state, then reads the
alarm history. These tests use fake clients: what it checks before writing, what it writes, that it writes at most
twice and only once per folder, how the history is judged, and that nothing reaching the repo carries the account.
"""
from __future__ import annotations

import json
import math
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

S20 = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(S20 / "tablero"))

import disparo as D  # noqa: E402

T = D.T   # the control stack's names and thresholds (semana-19/infra/cdk/tablero.py)
CUENTA = "123456789012"
TEMA_ARN = f"arn:aws:sns:us-east-1:{CUENTA}:{T.TEMA}"
AHORA = datetime(2026, 12, 8, 18, 0, tzinfo=timezone.utc)
UMBRALES = {T.ALARMA_COSTO: 0.12, T.ALARMA_GASTO_HORA: 1.0, T.ALARMA_THROTTLING: 1.0, T.ALARMA_TOKENS: 90_000.0}


def _alarmas(estado: str = "OK", umbrales: dict | None = None, faltan: tuple = ()) -> list[dict]:
    return [{"AlarmName": n, "AlarmArn": f"arn:aws:cloudwatch:us-east-1:{CUENTA}:alarm:{n}", "Threshold": u,
             "StateValue": estado} for n, u in (umbrales or UMBRALES).items() if n not in faltan]


class CloudWatch:
    def __init__(self, alarmas=None, historial=()):
        self.alarmas = _alarmas() if alarmas is None else alarmas
        self.historial = list(historial)
        self.escrituras: list[tuple[str, dict]] = []

    def describe_alarms(self, **kw):
        assert kw == {"AlarmNames": list(T.ALARMAS)}
        return {"MetricAlarms": self.alarmas, "CompositeAlarms": []}

    def describe_alarm_history(self, **kw):
        assert kw["AlarmName"] in T.ALARMAS and kw["StartDate"] <= AHORA
        return {"AlarmHistoryItems": [h for h in self.historial if h["AlarmName"] == kw["AlarmName"]]}

    def put_metric_data(self, **kw):
        self.escrituras.append(("put_metric_data", kw))

    def set_alarm_state(self, **kw):
        self.escrituras.append(("set_alarm_state", kw))


class Sns:
    def __init__(self, suscripciones=("arn:aws:sns:us-east-1:123456789012:semana19-alertas:abc",)):
        self.suscripciones = suscripciones

    def list_topics(self):
        return {"Topics": [{"TopicArn": TEMA_ARN}, {"TopicArn": f"arn:aws:sns:us-east-1:{CUENTA}:otro"}]}

    def list_subscriptions_by_topic(self, **kw):
        assert kw == {"TopicArn": TEMA_ARN}
        return {"Subscriptions": [{"Protocol": "email", "SubscriptionArn": s} for s in self.suscripciones]}


# ---------------------------------------------------------------- what is written


def test_los_datos_sinteticos_superan_cada_umbral_desplegado_y_son_metricas_del_codigo():
    datos = D.datos_sinteticos(UMBRALES, AHORA)
    por_nombre = {d["MetricName"]: d for d in datos}
    assert set(por_nombre) == {"CostoUSD", "TokensEntrada"}
    costo = por_nombre["CostoUSD"]
    assert costo["Dimensions"] == [{"Name": "Ruta", "Value": "fija"}]
    assert costo["Value"] > UMBRALES[T.ALARMA_COSTO] and costo["Value"] > UMBRALES[T.ALARMA_GASTO_HORA]
    assert por_nombre["TokensEntrada"]["Value"] > UMBRALES[T.ALARMA_TOKENS]
    assert "Dimensions" not in por_nombre["TokensEntrada"]
    assert all(d["Timestamp"] == AHORA for d in datos)
    nombradas = [("LegacyBridge", d["MetricName"], {x["Name"]: x["Value"] for x in d.get("Dimensions", [])})
                 for d in datos]
    assert T.fuera_del_codigo(nombradas) == []


def test_un_umbral_por_hora_mas_alto_sube_el_dato_de_costo():
    datos = D.datos_sinteticos({**UMBRALES, T.ALARMA_GASTO_HORA: 5.0}, AHORA)
    (costo,) = [d for d in datos if d["MetricName"] == "CostoUSD"]
    assert costo["Value"] > 5.0


@pytest.mark.parametrize("malo", [math.nan, math.inf, -1.0, 0.0])
def test_un_umbral_que_no_es_un_numero_positivo_detiene_el_disparo(malo):
    with pytest.raises(ValueError):
        D.datos_sinteticos({**UMBRALES, T.ALARMA_COSTO: malo}, AHORA)


# ---------------------------------------------------------------- before writing


def test_sin_problemas_cuando_las_cuatro_estan_en_ok_y_el_correo_confirmado():
    assert D.problemas_previos(_alarmas(), Sns().list_subscriptions_by_topic(TopicArn=TEMA_ARN)["Subscriptions"]) == []


@pytest.mark.parametrize("alarmas, suscripciones, parte", [
    (_alarmas(faltan=(T.ALARMA_TOKENS,)), ("arn:x:abc",), "missing"),
    (_alarmas(estado="ALARM"), ("arn:x:abc",), "already in ALARM"),
    (_alarmas(), ("PendingConfirmation",), "not confirmed"),
    (_alarmas(), (), "not confirmed"),
])
def test_cada_problema_previo_se_nombra(alarmas, suscripciones, parte):
    subs = [{"Protocol": "email", "SubscriptionArn": s} for s in suscripciones]
    problemas = D.problemas_previos(alarmas, subs)
    assert problemas and any(parte in p for p in problemas)


def test_con_un_problema_previo_no_escribe_nada(tmp_path):
    cw = CloudWatch(alarmas=_alarmas(estado="ALARM"))
    with pytest.raises(SystemExit):
        D.disparar(cw, Sns(), AHORA, tmp_path)
    assert cw.escrituras == []
    assert not (tmp_path / "disparo.json").exists()


# ---------------------------------------------------------------- the writes


def test_dispara_con_dos_escrituras_y_deja_el_registro_redactado(tmp_path):
    cw = CloudWatch()
    D.disparar(cw, Sns(), AHORA, tmp_path)
    assert [e[0] for e in cw.escrituras] == ["put_metric_data", "set_alarm_state"]
    put, estado = cw.escrituras[0][1], cw.escrituras[1][1]
    assert put["Namespace"] == "LegacyBridge" and len(put["MetricData"]) == 2
    assert estado["AlarmName"] == T.ALARMA_THROTTLING and estado["StateValue"] == "ALARM"
    texto = (tmp_path / "disparo.json").read_text(encoding="utf-8")
    registro = json.loads(texto)
    assert registro["inicio"] == AHORA.isoformat() and registro["escrituras"] == 2
    assert CUENTA not in texto and not re.search(r"\b\d{12}\b", texto)


def test_una_segunda_corrida_en_la_misma_carpeta_no_escribe(tmp_path):
    D.disparar(CloudWatch(), Sns(), AHORA, tmp_path)
    cw = CloudWatch()
    with pytest.raises(SystemExit):
        D.disparar(cw, Sns(), AHORA + timedelta(hours=2), tmp_path)
    assert cw.escrituras == []


def test_el_registro_se_escribe_antes_de_la_primera_escritura(tmp_path):
    class Falla(CloudWatch):
        def put_metric_data(self, **kw):
            raise RuntimeError("throttled")

    with pytest.raises(RuntimeError):
        D.disparar(Falla(), Sns(), AHORA, tmp_path)
    registro = json.loads((tmp_path / "disparo.json").read_text(encoding="utf-8"))
    assert registro["inicio"] == AHORA.isoformat() and registro["escrituras"] == 0


# ---------------------------------------------------------------- the history


def _estado(nombre, viejo, nuevo, minutos):
    return {"AlarmName": nombre, "HistoryItemType": "StateUpdate", "Timestamp": AHORA + timedelta(minutes=minutos),
            "HistoryData": json.dumps({"oldState": {"stateValue": viejo}, "newState": {"stateValue": nuevo}}),
            "HistorySummary": f"Alarm updated from {viejo} to {nuevo}"}


def _accion(nombre, minutos, exito=True):
    resumen = ("Successfully executed action " if exito else "Failed to execute action ") + TEMA_ARN
    return {"AlarmName": nombre, "HistoryItemType": "Action", "Timestamp": AHORA + timedelta(minutes=minutos),
            "HistoryData": "{}", "HistorySummary": resumen}


def _ciclo(nombre, exito=True):
    return [_estado(nombre, "OK", "ALARM", 2), _accion(nombre, 2, exito), _estado(nombre, "ALARM", "OK", 8),
            _accion(nombre, 8, exito)]


def test_el_historial_completo_pasa(tmp_path):
    cw = CloudWatch(historial=[h for n in T.ALARMAS for h in _ciclo(n)])
    informe = D.historial(cw, AHORA, tmp_path)
    assert informe["todas"] is True
    assert all(v == {"a_alarma": True, "de_vuelta_a_ok": True, "avisos_enviados": 2, "avisos_fallidos": 0}
               for v in informe["por_alarma"].values())
    texto = (tmp_path / "historial.json").read_text(encoding="utf-8")
    assert CUENTA not in texto


@pytest.mark.parametrize("quitar, por_que", [
    (lambda h: h["HistoryItemType"] == "StateUpdate" and "to OK" in h["HistorySummary"], "never back to OK"),
    (lambda h: h["HistoryItemType"] == "Action", "no notification"),
])
def test_una_alarma_incompleta_no_pasa(tmp_path, quitar, por_que):
    historial = [h for n in T.ALARMAS for h in _ciclo(n)
                 if not (h["AlarmName"] == T.ALARMA_TOKENS and quitar(h))]
    informe = D.historial(CloudWatch(historial=historial), AHORA, tmp_path)
    assert informe["todas"] is False, por_que
    assert informe["por_alarma"][T.ALARMA_COSTO]["de_vuelta_a_ok"] is True


def test_un_aviso_fallido_no_pasa_aunque_el_estado_cambie(tmp_path):
    """A publish that KMS or the topic policy refuses shows only in the history ("Failed to execute action")."""
    historial = [h for n in T.ALARMAS for h in _ciclo(n, exito=n != T.ALARMA_GASTO_HORA)]
    informe = D.historial(CloudWatch(historial=historial), AHORA, tmp_path)
    assert informe["todas"] is False
    assert informe["por_alarma"][T.ALARMA_GASTO_HORA]["avisos_fallidos"] == 2


def test_un_solo_aviso_fallido_entre_dos_enviados_no_pasa(tmp_path):
    historial = [h for n in T.ALARMAS for h in _ciclo(n)] + [_accion(T.ALARMA_TOKENS, 9, exito=False)]
    informe = D.historial(CloudWatch(historial=historial), AHORA, tmp_path)
    assert informe["por_alarma"][T.ALARMA_TOKENS]["avisos_enviados"] == 2
    assert informe["todas"] is False


def test_lo_anterior_al_inicio_no_cuenta(tmp_path):
    viejo = [{**h, "Timestamp": AHORA - timedelta(days=1)} for n in T.ALARMAS for h in _ciclo(n)]
    informe = D.historial(CloudWatch(historial=viejo), AHORA, tmp_path)
    assert informe["todas"] is False


# ---------------------------------------------------------------- the command line


def test_sin_si_solo_imprime_el_plan_y_no_llama_a_aws(capsys, monkeypatch):
    monkeypatch.setitem(sys.modules, "boto3", None)   # any import of boto3 would fail
    assert D.main([]) == 0
    salida = capsys.readouterr().out
    assert "disparar --si" in salida and "historial --si" in salida


@pytest.mark.parametrize("args", [["disparar"], ["historial"]])
def test_una_fase_sin_si_no_llama_a_aws(capsys, monkeypatch, args):
    monkeypatch.setitem(sys.modules, "boto3", None)
    assert D.main(args) == 0
    assert "--si" in capsys.readouterr().out
