"""Week 22, activity 9: quote v5, the monthly cost of LegacyBridge on AWS, Google Cloud or Azure. Offline, $0.

    python3 semana-22/costos/cotizacion.py --provider Azure --profile prod --queries-per-day 100
    python3 semana-22/costos/cotizacion.py --write      rewrites resultados/cotizacion_multinube.json

- AWS keeps the resources of week 19's model (v4), which is reused and not changed. Three of its prices are replaced: Lambda on x86 and
  HTTP API at their first tier, and the standby database that v4 left without a price.
- Google Cloud is the module of ADR 0024, and Azure the design of activity 8, which was never deployed.
- The tokens and the seconds of a query are the mean of the 20 golden tasks: Haiku 4.5 as measured on AWS (week 20), Gemini 3.5
  Flash as measured on Google Cloud (activity 7).
- A line without a figure is listed with mark N and stays out of the total, which is then partial. Free tiers are named and not
  discounted: they belong to the billing account, and the client may already use them.
- As in v4, the compute of a query is the agent's; the short calls of the other services are left out on the three clouds.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path

RAIZ = Path(__file__).absolute().parents[2]
RESULTADOS = RAIZ / "semana-22" / "resultados"
CUADRO = RESULTADOS / "cotizacion_multinube.json"
NUBES = ("AWS", "Google Cloud", "Azure")
PERFILES = ("lab", "prod")
VOLUMENES = (10, 100, 1000)                              # week 20's client volumes, queries a day
HORAS_AL_MES = {"8 h a day": 240.0, "always on": 730.0}  # week 20's quote, and a system that is never turned off
LOG_GB = 20e-6                                           # week 19's assumption: 20 KB of logs per query
SIN_CIFRA = None

# Each model: its measured run, and where its price is on each cloud (service and region in precios.json).
MODELOS = {
    "haiku": {"detalle": RAIZ / "semana-20" / "resultados" / "optimizado_detalle.jsonl", "medido_en": "AWS",
              "servicio": "claude-haiku-4-5", "salida": "output", "escritura": "cache_write_5m",
              "region": {"AWS": "us-east-1, US geo profile", "Google Cloud": "us-east5", "Azure": "Global Standard"}},
    "gemini": {"detalle": RESULTADOS / "corrida_gcp_detalle.jsonl", "medido_en": "Google Cloud",
               "servicio": "gemini-3.5-flash", "salida": "output_incl_thinking", "escritura": None,
               "region": {"Google Cloud": "non-global"}},
}
PARES = [(nube, modelo) for modelo, m in MODELOS.items() for nube in m["region"]]


def _cargar_semana19():
    spec = importlib.util.spec_from_file_location("modelo_costos_s19", RAIZ / "semana-19" / "costos" / "modelo.py")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = modulo      # its dataclasses look their module up there
    spec.loader.exec_module(modulo)
    return modulo


semana19 = _cargar_semana19()


def precio(filas: list[dict], nube: str, servicio: str, concepto: str, region: str) -> dict:
    """The one row whose concept starts with `concepto`. None, two, or one without a number stop the quote."""
    halladas = [f for f in filas if (f["nube"], f["servicio"], f["region"]) == (nube, servicio, region)
                and f["concepto"].startswith(concepto)]
    if len(halladas) != 1 or not isinstance(halladas[0]["valor"], (int, float)):
        raise ValueError(f"no single price for {nube}, {servicio}, {concepto}, {region}: {len(halladas)} rows")
    return halladas[0]


def _linea(partida: str, fila: dict, cantidad: float, unidad: str) -> dict:
    return {"partida": partida, "marca": fila["marca"], "cantidad": cantidad, "unidad": unidad,
            "costo_usd": cantidad * fila["valor"], "gratis": fila["gratis"]}


def _sin_cifra(partida: str, unidad: str) -> dict:
    return {"partida": partida, "marca": "N", "cantidad": SIN_CIFRA, "unidad": unidad, "costo_usd": None, "gratis": None}


def carga(modelo: str) -> dict[str, float]:
    """The mean query of the 20 golden tasks: its tokens and its seconds from end to end."""
    filas = [json.loads(l) for l in MODELOS[modelo]["detalle"].read_text(encoding="utf-8").splitlines()]
    tareas = [f for f in filas if f["fase"] == "principal"]
    return {campo: sum(f[campo] for f in tareas) / len(tareas) for campo in
            ("tokens_entrada", "tokens_cache_lectura", "tokens_cache_escritura", "tokens_salida", "latencia_s")}


def lineas_modelo(filas: list[dict], nube: str, modelo: str, consulta: dict[str, float]) -> list[dict]:
    m = MODELOS[modelo]
    conceptos = [("uncached input", "input", "tokens_entrada"), ("cache read", "cache_read", "tokens_cache_lectura"),
                 ("cache write", m["escritura"], "tokens_cache_escritura"), ("output", m["salida"], "tokens_salida")]
    return [_linea(f"Model {m['servicio']}, {nombre} tokens", precio(filas, nube, m["servicio"], concepto, m["region"][nube]),
                   consulta[campo] / 1e6, "M tokens") for nombre, concepto, campo in conceptos if concepto]


# ---------- each cloud: its lines per hour, per month and per query, without the model ----------

def _aws(filas: list[dict], perfil: str, usuarios: float, consulta: dict[str, float]) -> tuple[list, list, list]:
    """Week 19's lines (v4), with the three prices of activity 9 in place of its own."""
    def fila(servicio, concepto):
        return precio(filas, "AWS", servicio, concepto, "us-east-1")
    precios = semana19.cargar_precios()          # a fresh copy on each call: week 19's file and figures stay as they were
    multi = fila("Amazon RDS for PostgreSQL", "db.t4g.micro Multi-AZ")
    precios["lambda_arm_gb_s"] = fila("AWS Lambda", "x86 compute, first tier")
    precios["apigw_http_solicitud"] = fila("Amazon API Gateway", "HTTP API requests, first tier")
    precios["rds_multi_az_hora"] = {**multi, "valor": multi["valor"] - precios["rds_t4g_micro_hora"]["valor"]}
    par = semana19.Parametros(perfil=perfil, version="v4", usuarios=usuarios, duracion_s=consulta["latencia_s"])

    def adaptar(lineas):
        return [{**{k: l[k] for k in ("partida", "marca", "cantidad", "unidad", "costo_usd")},
                 "gratis": precios[l["precio_clave"]].get("gratis")} for l in lineas]
    hora = adaptar(semana19.lineas_fijas_hora(par, precios))
    if perfil == "prod":
        disco = fila("Amazon RDS for PostgreSQL", "gp3 storage, Multi-AZ")
        copia = {**disco, "valor": disco["valor"] - precios["rds_gp3_gb_mes"]["valor"]}
        hora.append(_linea("RDS gp3, 20 GB of the standby (prorated)", copia, 20 / semana19.HORAS_MES, "GB-hour"))
    consultas = [l for l in semana19.lineas_consulta(par, precios, 0.0, 0.0) if not l["precio_clave"].startswith("haiku45")]
    return hora, adaptar(semana19.lineas_fijas_mes(par, precios)), adaptar(consultas)


def _google(filas: list[dict], perfil: str, usuarios: float, consulta: dict[str, float]) -> tuple[list, list, list]:
    todas, dos, central = "all (page gives no region)", "us-central1, us-east5", "us-central1"
    mes = 1 / semana19.HORAS_MES
    sql, privado = "Cloud SQL for PostgreSQL, Enterprise", "Private access"

    def linea(partida, servicio, concepto, region, cantidad, unidad):
        return _linea(partida, precio(filas, "Google Cloud", servicio, concepto, region), cantidad, unidad)
    base = {
        "lab": [linea("Database db-f1-micro", sql, "db-f1-micro", dos, 1.0, "instance-hour"),
                linea("Database SSD, 10 GiB (prorated)", sql, "SSD storage", dos, 10 * mes, "GiB-hour")],
        "prod": [linea("Database, 1 dedicated vCPU and its standby", sql, "High availability: dedicated vCPU", central, 1.0, "vCPU-hour"),
                 linea("Database, 3.75 GiB of memory and its standby", sql, "High availability: dedicated memory", central, 3.75,
                       "GiB-hour"),
                 linea("Database SSD, 10 GiB and its standby (prorated)", sql, "High availability: SSD storage", central, 10 * mes,
                       "GiB-hour")],
    }[perfil]
    hora = base + [
        linea("Private Service Connect, endpoint", privado, "Private Service Connect: endpoint", todas, 1.0, "endpoint-hour"),
        linea("Private DNS zones (prorated)", privado, "Cloud DNS zone", todas, 2 * mes, "zone-hour"),
        linea("Cloud KMS, key version (prorated)", "Cloud KMS", "Software key version", todas, mes, "key-hour"),
        linea("Secret Manager, secret version (prorated)", "Secret Manager", "Active secret versions", todas, mes, "secret-hour"),
    ]
    cognito = {**semana19.cargar_precios()["cognito_mau"], "gratis": None}      # the port keeps the users in Cognito
    segundos = consulta["latencia_s"]
    return hora, [_linea("Cognito, MAU", cognito, usuarios, "MAU"), _sin_cifra("Artifact Registry, images", "GiB-month")], [
        linea("Cloud Run, 1 vCPU for the agent", "Cloud Run", "Request-based service: active CPU", dos, segundos, "vCPU-s"),
        linea("Cloud Run, 0.5 GiB for the agent", "Cloud Run", "Request-based service: active memory", dos, 0.5 * segundos, "GiB-s"),
        linea("API Gateway, calls", "API Gateway", "Calls from 2 million", central, 1e-6, "M calls"),
        linea("Cloud Logging, ingestion", "Cloud Logging", "Log ingestion", todas, LOG_GB, "GiB"),
        _sin_cifra("Model Armor, text screened", "M tokens"),
        _sin_cifra("Firestore, reads and writes", "operations"),
        _sin_cifra("Cloud KMS, operations", "operations"),
    ]


def _azure(filas: list[dict], perfil: str, usuarios: float, consulta: dict[str, float]) -> tuple[list, list, list]:
    oeste, este, mundial = "westus3", "eastus2", "Global"
    mes = 1 / semana19.HORAS_MES
    pg, red, apps = "PostgreSQL Flexible Server", "Networking", "Azure Container Apps Consumption"

    def linea(partida, servicio, concepto, region, cantidad, unidad):
        return _linea(partida, precio(filas, "Azure", servicio, concepto, region), cantidad, unidad)
    base = {
        "lab": [linea("Database B1ms", pg, "B1ms", oeste, 1.0, "instance-hour"),
                linea("Database storage, 32 GiB (prorated)", pg, "Storage", oeste, 32 * mes, "GiB-hour")],
        "prod": [linea("Database D2ds v5 and its standby", pg, "D2ds v5", oeste, 2.0, "instance-hour"),
                 linea("Database storage, 32 GiB and its standby (prorated)", pg, "Storage", oeste, 2 * 32 * mes, "GiB-hour")],
    }[perfil]
    hora = base + [
        linea("Private endpoints", red, "Private Endpoint, per hour", mundial, 6.0, "endpoint-hour"),
        linea("Private DNS zones (prorated)", red, "Private DNS zone", mundial, 6 * mes, "zone-hour"),
        linea("Load balancer of the Container Apps network", red, "Standard Load Balancer", mundial, 1.0, "hour"),
        linea("Public IP addresses, egress and ingress", red, "Standard public IP", este, 2.0, "address-hour"),
        linea("Container Registry, Basic (prorated)", "Container Registry", "Basic registry", oeste, 1 / 24, "registry-day"),
    ]
    segundos = consulta["latencia_s"]
    return hora, [linea("Entra External ID, MAU", "Microsoft Entra External ID", "Monthly active users", mundial, usuarios, "MAU")], [
        linea("Container Apps job, 1 vCPU for the agent", apps, "Active vCPU", oeste, segundos, "vCPU-s"),
        linea("Container Apps job, 2 GiB for the agent", apps, "Active memory", oeste, 2 * segundos, "GiB-s"),
        linea("Log Analytics, ingestion", "Log Analytics / Application Insights", "Analytics Logs ingestion", oeste, LOG_GB, "GB"),
        _sin_cifra("Prompt Shields and PII check, text records", "records"),
        _sin_cifra("Cosmos DB, request units", "RU"),
        _sin_cifra("Storage queue and Key Vault, operations", "operations"),
    ]


LINEAS = {"AWS": _aws, "Google Cloud": _google, "Azure": _azure}


def _total(lineas: list[dict]) -> float:
    return sum(l["costo_usd"] for l in lineas if l["costo_usd"] is not None)


def _validar(nube: str, perfil: str, modelo: str, **cantidades: float) -> None:
    if perfil not in PERFILES or (nube, modelo) not in PARES:
        raise ValueError(f"no quote for {nube}, {perfil}, {modelo}: clouds and models {PARES}, profiles {PERFILES}")
    for nombre, valor in cantidades.items():
        if not (math.isfinite(valor) and valor >= 0):
            raise ValueError(f"{nombre} must be a number from 0 up: {valor}")


def cotizar(nube: str, perfil: str = "lab", modelo: str = "haiku", consultas_dia: float = 100, usuarios: float = 10) -> dict:
    _validar(nube, perfil, modelo, consultas_dia=consultas_dia, usuarios=usuarios)
    filas = json.loads((RESULTADOS / "precios.json").read_text(encoding="utf-8"))
    consulta = carga(modelo)
    hora, mes, otras = LINEAS[nube](filas, perfil, usuarios, consulta)
    por_consulta = lineas_modelo(filas, nube, modelo, consulta) + otras
    medido_en = MODELOS[modelo]["medido_en"]
    no_medidas = [l["partida"] for l in hora + mes + por_consulta if l["costo_usd"] is None]
    variable = _total(por_consulta) * consultas_dia * semana19.DIAS_MES
    return {
        "nube": nube, "perfil": perfil, "modelo": modelo, "consultas_dia": consultas_dia,
        "base": f"tokens measured on {'this cloud' if nube == medido_en else medido_en}",
        "por_hora": hora, "por_mes": mes, "por_consulta": por_consulta,
        "por_hora_usd": _total(hora), "por_consulta_usd": _total(por_consulta),
        "mes_usd": {nombre: _total(hora) * horas + _total(mes) + variable for nombre, horas in HORAS_AL_MES.items()},
        "parcial": bool(no_medidas), "no_medidas": no_medidas,
    }


def cuadro() -> list[dict]:
    """The client table: each cloud and model, both profiles and the three volumes, rounded to the figures it publishes."""
    filas = []
    for (nube, modelo) in PARES:
        for perfil in PERFILES:
            for volumen in VOLUMENES:
                c = cotizar(nube, perfil, modelo, volumen)
                filas.append({**{k: c[k] for k in ("nube", "modelo", "perfil", "consultas_dia", "base", "parcial")},
                              "por_hora_usd": round(c["por_hora_usd"], 6), "por_consulta_usd": round(c["por_consulta_usd"], 6),
                              "mes_usd": {n: round(v, 2) for n, v in c["mes_usd"].items()}})
    return filas


def texto(c: dict) -> str:
    salida = [f"{c['nube']}, {c['perfil']}, {c['modelo']}, {c['consultas_dia']:g} queries a day; {c['base']}", "",
              "| Item | Frequency | Mark | Amount | USD |", "|---|---|---|---|---|"]
    for grupo, frecuencia in (("por_hora", "per hour"), ("por_mes", "per month"), ("por_consulta", "per query")):
        for l in c[grupo]:
            cantidad, usd = ("N", "N") if l["costo_usd"] is None else (f"{l['cantidad']:.6g}", f"{l['costo_usd']:.6f}")
            salida.append(f"| {l['partida']} | {frecuencia} | {l['marca']} | {cantidad} {l['unidad']} | {usd} |")
    estado = f"PARTIAL, without: {'; '.join(c['no_medidas'])}" if c["parcial"] else "complete"
    salida += ["", f"Per hour: {c['por_hora_usd']:.6f} USD. Per query: {c['por_consulta_usd']:.6f} USD.",
               *(f"Per month, {nombre}: {usd:.2f} USD" for nombre, usd in c["mes_usd"].items()), f"Total: {estado}"]
    return "\n".join(salida)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--proveedor", "--provider", choices=NUBES, default="AWS")
    ap.add_argument("--perfil", "--profile", choices=PERFILES, default="lab")
    ap.add_argument("--modelo", "--model", choices=sorted(MODELOS), default="haiku")
    ap.add_argument("--consultas-dia", "--queries-per-day", type=float, default=100, metavar="QUERIES_PER_DAY")
    ap.add_argument("--usuarios", "--users", type=float, default=10, metavar="USERS")
    ap.add_argument("--escribir", "--write", action="store_true", help="rewrite the client table and print nothing else")
    a = ap.parse_args(argv)
    if a.escribir:
        CUADRO.write_text(json.dumps(cuadro(), indent=1) + "\n", encoding="utf-8")
        return
    try:
        print(texto(cotizar(a.proveedor, a.perfil, a.modelo, a.consultas_dia, a.usuarios)))
    except ValueError as error:
        ap.error(str(error))


if __name__ == "__main__":
    main()
