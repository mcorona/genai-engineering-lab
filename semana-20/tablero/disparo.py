"""Week 20, activity 8, step 4: the firing test of the four alarms (ADR 0020 §5). Simulation by default.

    .venv/bin/python semana-20/tablero/disparo.py                                              the plan, no AWS call
    S19_PERFIL=manuel-admin .venv/bin/python semana-20/tablero/disparo.py disparar --si         two writes (admin)
    S19_PERFIL=semana19-lectura .venv/bin/python semana-20/tablero/disparo.py historial --si    read-only, re-runnable

- disparar: reads the four alarms and the topic's subscriptions, and stops unless all four exist, none is in ALARM
  and the email subscription is confirmed. It writes the ledger first, then makes exactly two writes:
  - PutMetricData in LegacyBridge: CostoUSD with Ruta=fija at twice the larger of the per-query and hourly thresholds,
    and TokensEntrada at the tokens threshold plus 10,000. That fires the cost, spend and tokens alarms.
  - SetAlarmState of semana19-throttling to ALARM: PutMetricData cannot write to the AWS/ namespaces.
  A second run in the same folder is refused: the synthetic points stay in the metrics (CloudWatch cannot delete a
  data point), so their time and values are recorded once.
- historial: DescribeAlarmHistory of each alarm since the ledger's start. An alarm passes when it went to ALARM, came
  back to OK, and its two notifications were executed with no failure. Re-run it until the hourly alarm is back.

Cost: PutMetricData, SetAlarmState and DescribeAlarmHistory are inside CloudWatch's 1,000,000 free API requests; no
model is called, so the hard cap is on writes, MAX_ESCRITURAS. Whether the email arrived is Manuel's to confirm.
What reaches the repository is redacted (accounts in ARNs, emails).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
S19 = S20.parent / "semana-19"
for _ruta in (S19, S19 / "infra" / "cdk"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))
import tablero as T  # noqa: E402  (the control stack's names and thresholds)
from comun.redaccion import redactar  # noqa: E402

SALIDA = S20 / "resultados" / "tablero"
REGION = "us-east-1"
MAX_ESCRITURAS = 2               # one PutMetricData, one SetAlarmState
MARGEN_TOKENS = 10_000
RAZON = "Week 20, activity 8: firing test (ADR 0020), synthetic state, not a real throttle"


def _positivo(nombre: str, valor) -> float:
    if not isinstance(valor, (int, float)) or not math.isfinite(valor) or valor <= 0:
        raise ValueError(f"the threshold of {nombre} is not a positive number: {valor!r}")
    return float(valor)


def datos_sinteticos(umbrales: dict[str, float], ahora: datetime) -> list[dict]:
    """The two data points, above the thresholds read from the deployed alarms."""
    costo = 2 * max(_positivo(T.ALARMA_COSTO, umbrales[T.ALARMA_COSTO]),
                    _positivo(T.ALARMA_GASTO_HORA, umbrales[T.ALARMA_GASTO_HORA]))
    tokens = _positivo(T.ALARMA_TOKENS, umbrales[T.ALARMA_TOKENS]) + MARGEN_TOKENS
    return [
        {"MetricName": "CostoUSD", "Dimensions": [{"Name": T.RUTA, "Value": "fija"}], "Timestamp": ahora,
         "Value": round(costo, 6), "Unit": "None"},
        {"MetricName": "TokensEntrada", "Timestamp": ahora, "Value": tokens, "Unit": "Count"},
    ]


def problemas_previos(alarmas: list[dict], suscripciones: list[dict]) -> list[str]:
    """Why the test must not start: a missing alarm, one already in ALARM, or no confirmed email subscription."""
    nombres = {a["AlarmName"]: a for a in alarmas}
    problemas = [f"alarm {n} is missing" for n in T.ALARMAS if n not in nombres]
    problemas += [f"alarm {n} is already in ALARM" for n, a in nombres.items() if a["StateValue"] == "ALARM"]
    confirmadas = [s for s in suscripciones if s["Protocol"] == "email" and s["SubscriptionArn"].startswith("arn:")]
    if not confirmadas:
        problemas.append(f"the email subscription of {T.TEMA} is not confirmed (or there is none)")
    return problemas


def _escribir(ruta: Path, datos: dict) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(redactar(datos), indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


def _tema(sns) -> str:
    (arn,) = [t["TopicArn"] for t in sns.list_topics()["Topics"] if t["TopicArn"].split(":")[-1] == T.TEMA]
    return arn


def disparar(cw, sns, ahora: datetime, salida: Path) -> dict:
    registro_ruta = salida / "disparo.json"
    if registro_ruta.exists():
        raise SystemExit(f"{registro_ruta} exists: the test already ran in this folder (its points stay in the metrics)")
    alarmas = cw.describe_alarms(AlarmNames=list(T.ALARMAS))["MetricAlarms"]
    suscripciones = sns.list_subscriptions_by_topic(TopicArn=_tema(sns))["Subscriptions"]
    problemas = problemas_previos(alarmas, suscripciones)
    if problemas:
        raise SystemExit("not started: " + "; ".join(problemas))
    umbrales = {a["AlarmName"]: a["Threshold"] for a in alarmas}
    datos = datos_sinteticos(umbrales, ahora)
    registro = {"inicio": ahora.isoformat(), "umbrales": umbrales, "datos": datos, "escrituras": 0,
                "estado_previo": {a["AlarmName"]: a["StateValue"] for a in alarmas}}
    _escribir(registro_ruta, registro)   # the ledger first: a crash halfway still leaves the time and the values
    cw.put_metric_data(Namespace=T.metricas.ESPACIO, MetricData=datos)
    registro["escrituras"] = 1
    _escribir(registro_ruta, registro)
    cw.set_alarm_state(AlarmName=T.ALARMA_THROTTLING, StateValue="ALARM", StateReason=RAZON)
    registro["escrituras"] = 2
    assert registro["escrituras"] <= MAX_ESCRITURAS
    _escribir(registro_ruta, registro)
    return registro


def _juicio(items: list[dict], inicio: datetime) -> dict:
    recientes = sorted((h for h in items if h["Timestamp"] >= inicio), key=lambda h: h["Timestamp"])
    estados = [json.loads(h["HistoryData"])["newState"]["stateValue"]
               for h in recientes if h["HistoryItemType"] == "StateUpdate"]
    acciones = [h["HistorySummary"] for h in recientes if h["HistoryItemType"] == "Action"]
    a_alarma = "ALARM" in estados
    return {"a_alarma": a_alarma,
            "de_vuelta_a_ok": a_alarma and "OK" in estados[estados.index("ALARM"):],
            "avisos_enviados": sum(a.startswith("Successfully executed action") for a in acciones),
            "avisos_fallidos": sum(a.startswith("Failed to execute action") for a in acciones)}


def _pasa(j: dict) -> bool:
    return j["a_alarma"] and j["de_vuelta_a_ok"] and j["avisos_enviados"] >= 2 and j["avisos_fallidos"] == 0


def historial(cw, inicio: datetime, salida: Path) -> dict:
    items = {n: cw.describe_alarm_history(AlarmName=n, StartDate=inicio, MaxRecords=100)["AlarmHistoryItems"]
             for n in T.ALARMAS}
    por_alarma = {n: _juicio(i, inicio) for n, i in items.items()}
    informe = {"inicio": inicio.isoformat(), "por_alarma": por_alarma,
               "todas": all(_pasa(j) for j in por_alarma.values()),
               "items": {n: [{k: h[k] for k in ("Timestamp", "HistoryItemType", "HistorySummary")} for h in i]
                         for n, i in items.items()}}
    _escribir(salida / "historial.json", informe)
    return informe


PLAN = f"""Firing test of the four alarms (ADR 0020 §5). No AWS call was made.
  1. disparar --si (admin, S19_PERFIL=manuel-admin): checks the four alarms ({', '.join(T.ALARMAS)}) and the
     confirmed email of {T.TEMA}; then PutMetricData (CostoUSD Ruta=fija, TokensEntrada) above the deployed
     thresholds, and SetAlarmState of {T.ALARMA_THROTTLING} to ALARM. At most {MAX_ESCRITURAS} writes, once per folder.
  2. historial --si (read-only, S19_PERFIL=semana19-lectura): ALARM, the notifications and the return to OK.
     Re-run it until every alarm is back to OK (the hourly one needs up to an hour).
Output: {SALIDA.relative_to(S20.parent)}/disparo.json and historial.json (redacted)."""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fase", nargs="?", choices=["disparar", "historial"])
    ap.add_argument("--si", "--yes", action="store_true", help="act; without it, nothing is called")
    a = ap.parse_args(argv)
    if a.fase is None or not a.si:
        print(PLAN if a.fase is None else f"{a.fase}: add --si to act. {PLAN}")
        return 0
    return _actuar(a.fase)  # pragma: no cover - only with --si


def _actuar(fase: str) -> int:  # pragma: no cover - AWS calls; the logic above is tested with fake clients
    import boto3
    sesion = boto3.Session(profile_name=os.environ.get("S19_PERFIL", "manuel-admin"), region_name=REGION)
    cw = sesion.client("cloudwatch")
    if fase == "disparar":
        disparar(cw, sesion.client("sns"), datetime.now(timezone.utc), SALIDA)
        print(f"written: {SALIDA / 'disparo.json'}; next: historial --si with the read-only profile")
        return 0
    inicio = datetime.fromisoformat(json.loads((SALIDA / "disparo.json").read_text(encoding="utf-8"))["inicio"])
    informe = historial(cw, inicio, SALIDA)
    print(json.dumps(informe["por_alarma"], indent=2))
    return 0 if informe["todas"] else 1


if __name__ == "__main__":
    sys.exit(main())
