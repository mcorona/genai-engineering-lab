"""Week 20, activity 8 (ADR 0020): the cost-per-query dashboard and the four alarms of the control stack, as data.

No CDK here. app.py turns these dicts into CloudFormation resources (AWS::CloudWatch::Alarm properties, a dashboard
body), and tests/test_tablero.py reads them without synthesizing. The metric names and dimensions come from
agente/metricas.py, the module that writes them, so a widget cannot name a metric the agent does not emit.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

if str(Path(__file__).resolve().parents[2]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from agente import metricas  # noqa: E402  (only `math`: importable in the CDK-only CI job)

TABLERO = "semana19-tablero"
TEMA = "semana19-alertas"
ALIAS_LLAVE = "alias/semana19-alertas"
ALARMA_COSTO = "semana19-costo-por-consulta"
ALARMA_GASTO_HORA = "semana19-gasto-por-hora"
ALARMA_THROTTLING = "semana19-throttling"
ALARMA_TOKENS = "semana19-tokens-por-consulta"
ALARMAS = (ALARMA_COSTO, ALARMA_GASTO_HORA, ALARMA_THROTTLING, ALARMA_TOKENS)

# Activity 3's p95 of tokens per task (81,677.15, the 20 main tasks) plus about 10%, below techo_semana20's 100,000.
UMBRAL_TOKENS = 90_000
# The UmbralGastoHoraUsd parameter's default: 10% of Manuel's USD 10 weekly cap in a single hour.
UMBRAL_GASTO_HORA_USD = 1.0

# CloudWatch free tier (pricing page, read 2026-12-07): 10 alarm metrics; 3 dashboards of up to 50 metrics each.
ALARMAS_GRATIS = 10
METRICAS_GRATIS_POR_TABLERO = 50
TOPE_METRICAS_TABLERO = 30
# A SEARCH returns every series with data in the past two weeks: deployed on 2026-12-08, 14 Bedrock ModelId values
# and 6 HTTP APIs, left by earlier deploys. Each SEARCH is wrapped in SORT(..., SUM, DESC, N), so its widget shows
# at most N series, the N with the largest sum in the window (CloudWatch metric math, SORT with a limit).
SERIES_POR_BUSQUEDA = {"AWS/Bedrock": 3, "AWS/ApiGateway": 1}
_BUSQUEDA = re.compile(r"SORT\(SEARCH\('\{(?P<espacio>[^,}]+)[^']*'[^)]*\), SUM, DESC, (?P<series>\d+)\)")

CINCO_MIN = 300
HORA = 3600
RUTA = "Ruta"
RUTAS = metricas.DIMENSIONES[RUTA]
TOKENS = ("TokensEntrada", "TokensSalida", "TokensCacheLectura", "TokensCacheEscritura")
REGION_FACTURACION = "us-east-1"
ENLACE_PRESUPUESTOS = "https://us-east-1.console.aws.amazon.com/costmanagement/home#/budgets"


# ---------------------------------------------------------------- alarms (AWS::CloudWatch::Alarm properties)


def _consulta(id_: str, espacio: str, nombre: str, estadistica: str, periodo: int,
              dimensiones: dict[str, str] | None = None) -> dict:
    metrica = {"Namespace": espacio, "MetricName": nombre}
    if dimensiones:
        metrica["Dimensions"] = [{"Name": k, "Value": v} for k, v in dimensiones.items()]
    return {"Id": id_, "ReturnData": False,
            "MetricStat": {"Metric": metrica, "Period": periodo, "Stat": estadistica}}


def _por_ruta(nombre: str, estadistica: str, periodo: int) -> list[dict]:
    return [_consulta(f"m_{r}", metricas.ESPACIO, nombre, estadistica, periodo, {RUTA: r}) for r in RUTAS]


def _llenas(ids: list[str]) -> list[str]:
    """FILL(m, 0) for each id: a route with no query in the period counts as 0, not as missing."""
    return [f"FILL({i}, 0)" for i in ids]


def _alarma(nombre: str, descripcion: str, consultas: list[dict], expresion: str, operador: str, umbral,
            accion) -> dict:
    return {
        "AlarmName": nombre, "AlarmDescription": descripcion,
        "Metrics": [*consultas, {"Id": "e", "Expression": expresion, "Label": nombre, "ReturnData": True}],
        "ComparisonOperator": operador, "Threshold": umbral,
        "EvaluationPeriods": 1, "DatapointsToAlarm": 1, "TreatMissingData": "notBreaching",
        "ActionsEnabled": True, "AlarmActions": [accion], "OKActions": [accion],
    }


def alarmas(*, umbral_consulta_usd: float, umbral_hora_usd, accion) -> list[dict]:
    """The four alarms of ADR 0020 §3. `umbral_consulta_usd` is the agent's per-task budget for the deploy
    (perillas.tope_de_la_tarea); `umbral_hora_usd` may be a CloudFormation parameter; `accion` is the topic ARN."""
    costo = _por_ruta("CostoUSD", "Maximum", CINCO_MIN)
    gasto = _por_ruta("CostoUSD", "Sum", HORA)
    throttles = [_consulta("m_bedrock", "AWS/Bedrock", "InvocationThrottles", "Sum", CINCO_MIN),
                 _consulta("m_lambda", "AWS/Lambda", "Throttles", "Sum", CINCO_MIN)]
    tokens = [_consulta(f"m_{n[6:].lower()}", metricas.ESPACIO, n, "Maximum", CINCO_MIN) for n in TOKENS]
    ids = lambda cs: [c["Id"] for c in cs]  # noqa: E731
    return [
        _alarma(ALARMA_COSTO, "A query cost more than the agent's per-task budget (the largest one in 5 minutes).",
                costo, f"MAX([{', '.join(_llenas(ids(costo)))}])", "GreaterThanThreshold", umbral_consulta_usd,
                accion),
        _alarma(ALARMA_GASTO_HORA, "The agent spent more than the authorized hourly rate, both routes together.",
                gasto, " + ".join(_llenas(ids(gasto))), "GreaterThanThreshold", umbral_hora_usd, accion),
        _alarma(ALARMA_THROTTLING, "Bedrock or Lambda throttled at least one request in 5 minutes.",
                throttles, " + ".join(_llenas(ids(throttles))), "GreaterThanOrEqualToThreshold", 1, accion),
        _alarma(ALARMA_TOKENS, "A query used more tokens (input, output and cache) than activity 3's p95 plus 10%. "
                               "With several queries in 5 minutes the sum of maximums is an upper bound.",
                tokens, " + ".join(_llenas(ids(tokens))), "GreaterThanThreshold", UMBRAL_TOKENS, accion),
    ]


def metricas_de_alarma(alarma: dict) -> int:
    """Alarm metrics billed for one alarm: each metric its expression reads."""
    return sum(1 for m in alarma["Metrics"] if "MetricStat" in m)


def metricas_nombradas_en_alarmas(alarmas_: list[dict]) -> list[tuple[str, str, dict]]:
    salida = []
    for a in alarmas_:
        for m in a["Metrics"]:
            if "MetricStat" in m:
                met = m["MetricStat"]["Metric"]
                salida.append((met["Namespace"], met["MetricName"],
                               {d["Name"]: d["Value"] for d in met.get("Dimensions", [])}))
    return salida


# ---------------------------------------------------------------- dashboard body


def _fila(nombre: str, opciones: dict, ruta: str | None = None) -> list:
    dimensiones = [RUTA, ruta] if ruta else []
    return [metricas.ESPACIO, nombre, *dimensiones, opciones]


def _grafica(titulo: str, filas: list, region: str, periodo: int = CINCO_MIN, **extra) -> dict:
    return {"type": "metric", "width": 12, "height": 6,
            "properties": {"title": titulo, "region": region, "view": "timeSeries", "stat": "Average",
                           "period": periodo, "metrics": filas, **extra}}


def _widgets(region: str, arns_alarmas: list, presupuesto_usd: float, arn_pronostico: str) -> list[dict]:
    costo = [_fila("CostoUSD", {"stat": p, "label": f"{r} {p}"}, r) for r in RUTAS for p in ("p50", "p95")]
    gasto = [*[_fila("CostoUSD", {"stat": "Sum", "id": f"m_{r}", "visible": False}, r) for r in RUTAS],
             [{"expression": " + ".join(_llenas([f"m_{r}" for r in RUTAS])), "label": "USD per hour", "id": "e"}]]
    tokens = [_fila(n, {"label": n}) for n in TOKENS]
    entrada, lectura, escritura = "m_entrada", "m_cachelectura", "m_cacheescritura"
    aciertos = [_fila("TokensEntrada", {"stat": "Sum", "id": entrada, "visible": False}),
                _fila("TokensCacheLectura", {"stat": "Sum", "id": lectura, "visible": False}),
                _fila("TokensCacheEscritura", {"stat": "Sum", "id": escritura, "visible": False}),
                [{"expression": f"100 * {lectura} / ({entrada} + {lectura} + {escritura})",
                  "label": "cache read / prompt (%)", "id": "e"}]]
    consultas = [_fila("CostoUSD", {"stat": "SampleCount", "label": r}, r) for r in RUTAS]
    modelos = [[{"expression": _busqueda("AWS/Bedrock", "ModelId", "Invocations"),
                 "label": "", "id": "e"}]]
    exito = [_fila("Respondida", {"label": r}, r) for r in RUTAS]
    latencia = [_fila("LatenciaMs", {"stat": p, "label": p}) for p in ("p50", "p95")]
    throttles = [["AWS/Bedrock", "InvocationThrottles", {"stat": "Sum", "label": "Bedrock"}],
                 ["AWS/Lambda", "Throttles", {"stat": "Sum", "label": "Lambda (account)"}],
                 [{"expression": _busqueda("AWS/ApiGateway", "ApiId,Stage", "4xx"),
                   "label": "HTTP API 4xx (429 included)", "id": "e"}]]
    texto = (f"## Budget\n\nAWS Budget `semana19`: USD {presupuesto_usd:g} per month (50% and 100% actual, 100% "
             f"forecast, by email; the deny action at 100%). Weekly cap: USD 10, checked by hand.\n\n"
             f"No CloudWatch metric carries the forecast (ADR 0020): the widget beside this one reads it from AWS "
             f"Budgets when the dashboard loads. [Open the budgets page]({ENLACE_PRESUPUESTOS})")
    return [
        _grafica("Cost per query (USD), p50 and p95 by route", costo, region),
        _grafica("Spend per hour (USD), both routes", gasto, region, HORA),
        _grafica("Tokens per query (average)", tokens, region),
        _grafica("Cache hit ratio (%)", aciertos, region),
        _grafica("Queries by route", consultas, region),
        _grafica("Calls by model (Bedrock Invocations by ModelId)", modelos, region),
        _grafica("Success rate by route (Respondida, average)", exito, region),
        _grafica("Latency per query (ms)", latencia, region),
        _grafica("Throttled requests", throttles, region, stat="Sum"),
        {"type": "text", "width": 6, "height": 6, "properties": {"title": "Budget", "markdown": texto}},
        # Week 20, activity 9: option (c), Manuel's choice of 2026-12-08. A custom widget calls the function on load
        # and on refresh (DescribeBudget); it adds no metric.
        {"type": "custom", "width": 6, "height": 6,
         "properties": {"title": "Budget: actual and forecast", "endpoint": arn_pronostico,
                        "updateOn": {"refresh": True, "resize": False, "timeRange": False}}},
        {"type": "alarm", "width": 24, "height": 4, "properties": {"title": "Alarms", "alarms": list(arns_alarmas)}},
    ]


def cuerpo_del_tablero(*, region: str, arns_alarmas: list, presupuesto_usd: float, arn_pronostico: str) -> dict:
    """The dashboard body (CloudWatch dashboard body structure), two widgets per row."""
    widgets = _widgets(region, arns_alarmas, presupuesto_usd, arn_pronostico)
    x = y = 0
    for w in widgets:
        if x + w["width"] > 24:
            x, y = 0, y + 6
        w["x"], w["y"] = x, y
        x += w["width"]
    return {"widgets": widgets}


def _filas(cuerpo: dict):
    for w in cuerpo["widgets"]:
        yield from w["properties"].get("metrics", [])


def metricas_nombradas(cuerpo: dict) -> list[tuple[str, str, dict]]:
    """(namespace, metric, dimensions) of every metric row; expression rows are not metrics."""
    salida = []
    for f in _filas(cuerpo):
        partes = [p for p in f if not isinstance(p, dict)]
        if partes:
            espacio, nombre, *dims = partes
            salida.append((espacio, nombre, dict(zip(dims[::2], dims[1::2]))))
    return salida


def _busqueda(espacio: str, dimensiones: str, metrica: str) -> str:
    """A SEARCH over one namespace, limited to its SERIES_POR_BUSQUEDA series."""
    consulta = f"SEARCH('{{{espacio},{dimensiones}}} MetricName=\"{metrica}\"', 'Sum', {CINCO_MIN})"
    return f"SORT({consulta}, SUM, DESC, {SERIES_POR_BUSQUEDA[espacio]})"


def series_de_la_busqueda(expresion: str) -> int:
    """The series a SEARCH expression can show; ValueError unless it carries its namespace's limit."""
    m = _BUSQUEDA.fullmatch(expresion)
    if not m or SERIES_POR_BUSQUEDA.get(m["espacio"]) != int(m["series"]):
        raise ValueError(f"a SEARCH without its limit cannot be counted: {expresion}")
    return int(m["series"])


def metricas_del_tablero(cuerpo: dict) -> int:
    """Metrics the dashboard shows: each metric row, plus each SEARCH at its limit."""
    expresiones = [f[0]["expression"] for f in _filas(cuerpo) if isinstance(f[0], dict)]
    busquedas = sum(series_de_la_busqueda(e) for e in expresiones if "SEARCH(" in e)
    return len(metricas_nombradas(cuerpo)) + busquedas


# ---------------------------------------------------------------- the check the plan asks for


def _dimensiones_validas(nombre: str, dimensiones: dict) -> bool:
    if nombre not in metricas.POR_RUTA:
        return dimensiones == {}
    return set(dimensiones) == {RUTA} and dimensiones[RUTA] in RUTAS


def fuera_del_codigo(nombradas: list[tuple[str, str, dict]]) -> list[tuple[str, str, dict]]:
    """The LegacyBridge metrics named that the agent does not emit: an unknown name, or a dimension set other than
    the one agente/metricas.py writes for that name. Service namespaces (AWS/*) are not checked here."""
    return [m for m in nombradas
            if m[0] == metricas.ESPACIO and (m[1] not in metricas.METRICAS or not _dimensiones_validas(m[1], m[2]))]
