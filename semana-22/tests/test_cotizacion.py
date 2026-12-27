"""Week 22, activity 9: quote v5, one quote for three clouds ($0, offline).

The figures it must reproduce were written before it: ADR 0024's cost per hour and per 20 tasks, activity 7's measured cost, and the
rows of Azure's list prices. What it must refuse: a cloud, a profile or a model it has no prices for, a quantity that is
not one, and a missing price taken as 0.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

S22 = Path(__file__).absolute().parents[1]      # not resolved: the mutator's copies are links
RUTA = S22 / "costos" / "cotizacion.py"


def _cargar():
    spec = importlib.util.spec_from_file_location("cotizacion_s22", RUTA)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules["cotizacion_s22"] = modulo
    spec.loader.exec_module(modulo)
    return modulo


v5 = _cargar()
NUBES = ("AWS", "Google Cloud", "Azure")


def _lineas(c: dict) -> dict[str, dict]:
    return {l["partida"]: l for grupo in ("por_hora", "por_mes", "por_consulta") for l in c[grupo]}


def _modelo_20(c: dict) -> float:
    return 20 * sum(l["costo_usd"] for l in c["por_consulta"] if l["partida"].startswith(("Model claude", "Model gemini")))


# ---------- the figures written before this model ----------

@pytest.mark.parametrize("nube, modelo, usd", [
    ("AWS", "haiku", 0.490253),              # week 20's optimized run, measured
    ("Google Cloud", "haiku", 0.490253),     # ADR 0024
    ("Google Cloud", "gemini", 0.991463),    # activity 7, measured
    ("Azure", "haiku", 0.445685),            # azure.md: 0.446
])
def test_the_model_cost_of_the_20_tasks_is_the_published_one(nube, modelo, usd):
    assert _modelo_20(v5.cotizar(nube, modelo=modelo)) == pytest.approx(usd, abs=1e-6)


def test_google_cloud_at_rest_is_adr_0024_plus_its_secret():
    c = v5.cotizar("Google Cloud")
    assert c["por_hora_usd"] == pytest.approx(0.023459 + 0.06 / 730, abs=1e-6)


def test_azure_at_rest_counts_the_two_public_addresses_of_an_external_environment():
    c = v5.cotizar("Azure")
    assert c["por_hora_usd"] * 730 == pytest.approx(93.51, abs=0.01)
    assert _lineas(c)["Public IP addresses, egress and ingress"]["cantidad"] == 2


def test_aws_per_hour_is_v4_and_its_calls_are_priced_at_the_first_tier():
    c = v5.cotizar("AWS")
    v4 = v5.semana19.modelo(v5.semana19.Parametros(version="v4"))
    assert c["por_hora_usd"] == pytest.approx(v4["costo_por_hora_usd"])
    lineas = _lineas(c)
    assert lineas["API Gateway HTTP API, requests"]["costo_usd"] == pytest.approx(1.00 / 1e6)
    compute = lineas["Lambda, GB-second"]
    assert compute["costo_usd"] / compute["cantidad"] == pytest.approx(0.0000166667)


def test_week_19_keeps_its_own_prices():
    antes = v5.semana19.cargar_precios()
    v5.cotizar("AWS", perfil="prod")
    assert v5.semana19.cargar_precios() == antes and antes["apigw_http_solicitud"]["valor"] == 9e-07


# ---------- production: a standby database on the three clouds ----------

@pytest.mark.parametrize("nube, computo, disco", [
    ("AWS", 0.032, 20 * 0.23 / 730),
    ("Google Cloud", 0.0826 + 3.75 * 0.014, 10 * 0.34 / 730),
    ("Azure", 2 * 0.178, 2 * 32 * 0.115 / 730),
])
def test_production_pays_for_the_standby_and_its_disk(nube, computo, disco):
    base = [l for l in v5.cotizar(nube, perfil="prod")["por_hora"] if l["partida"].startswith(("RDS", "Database"))]
    assert sum(l["costo_usd"] for l in base) == pytest.approx(computo + disco)


# ---------- totals ----------

@pytest.mark.parametrize("nube", NUBES)
@pytest.mark.parametrize("perfil", ["lab", "prod"])
def test_the_month_is_the_hours_the_fixed_lines_and_the_queries(nube, perfil):
    c = v5.cotizar(nube, perfil=perfil, consultas_dia=100, usuarios=10)
    fijo_mes = sum(l["costo_usd"] for l in c["por_mes"] if l["costo_usd"] is not None)
    consultas = c["por_consulta_usd"] * 100 * 30
    assert c["mes_usd"]["8 h a day"] == pytest.approx(c["por_hora_usd"] * 240 + fijo_mes + consultas)
    assert c["mes_usd"]["always on"] == pytest.approx(c["por_hora_usd"] * 730 + fijo_mes + consultas)


@pytest.mark.parametrize("nube", NUBES)
def test_a_line_without_a_figure_is_listed_and_never_counted_as_zero(nube):
    c = v5.cotizar(nube)
    sin_cifra = [l for l in _lineas(c).values() if l["costo_usd"] is None]
    assert sin_cifra and all(l["marca"] == "N" for l in sin_cifra)
    assert c["parcial"] is True and c["no_medidas"] == [l["partida"] for l in sin_cifra]


def test_the_quote_says_where_its_tokens_were_measured():
    assert v5.cotizar("AWS")["base"] == "tokens measured on this cloud"
    assert v5.cotizar("Google Cloud", modelo="gemini")["base"] == "tokens measured on this cloud"
    assert v5.cotizar("Google Cloud", modelo="haiku")["base"] == "tokens measured on AWS"
    assert v5.cotizar("Azure")["base"] == "tokens measured on AWS"


def test_the_free_tier_is_named_and_not_discounted():
    linea = _lineas(v5.cotizar("Google Cloud"))["API Gateway, calls"]
    assert linea["costo_usd"] == pytest.approx(3.0 / 1e6) and "2 million" in linea["gratis"]


# ---------- what it refuses ----------

@pytest.mark.parametrize("cambio", [
    {"nube": "OpenAI"}, {"nube": "aws"}, {"perfil": "qa"}, {"modelo": "gpt"},
    {"nube": "AWS", "modelo": "gemini"}, {"nube": "Azure", "modelo": "gemini"},
    {"consultas_dia": -1}, {"consultas_dia": float("nan")}, {"consultas_dia": float("inf")},
    {"usuarios": -1}, {"usuarios": float("nan")},
])
def test_an_unknown_name_or_an_impossible_quantity_is_refused(cambio):
    with pytest.raises(ValueError):
        v5.cotizar(**{"nube": "AWS", **cambio})


@pytest.mark.parametrize("nube", NUBES)
def test_a_client_with_no_queries_or_users_pays_only_what_is_fixed(nube):
    c = v5.cotizar(nube, consultas_dia=0, usuarios=0)
    con_uso = v5.cotizar(nube, consultas_dia=1, usuarios=1)
    assert c["por_hora_usd"] * 730 <= c["mes_usd"]["always on"] < con_uso["mes_usd"]["always on"]


FILA = {"nube": "Azure", "servicio": "S", "concepto": "Requests", "valor": 2.0, "unidad": "1M", "region": "r", "gratis": None,
        "marca": "M"}


@pytest.mark.parametrize("filas", [
    [],                                                        # no such price
    [FILA, {**FILA, "concepto": "Requests, second tier"}],     # two prices: neither is picked in silence
    [{**FILA, "marca": "N", "valor": None}],                   # a row that found nothing
    [{**FILA, "valor": "listed"}],                             # a fact, not a price
])
def test_a_price_that_is_missing_or_ambiguous_stops_the_quote(filas):
    with pytest.raises(ValueError):
        v5.precio(filas, "Azure", "S", "Requests", "r")


def test_a_price_is_found_by_the_start_of_its_concept():
    assert v5.precio([FILA, {**FILA, "region": "other"}], "Azure", "S", "Req", "r") is FILA


# ---------- the client table and the command line ----------

def test_the_committed_table_is_what_the_model_computes():
    cuadro = json.loads((S22 / "resultados" / "cotizacion_multinube.json").read_text(encoding="utf-8"))
    assert cuadro == json.loads(json.dumps(v5.cuadro()))
    claves = {(f["nube"], f["modelo"], f["perfil"], f["consultas_dia"]) for f in cuadro}
    assert len(cuadro) == len(claves) == 24           # 4 cloud and model pairs, 2 profiles, 3 volumes


INFORME = (S22 / "resultados" / "cotizacion_multinube.md").read_text(encoding="utf-8")


def test_the_report_quotes_the_figures_of_the_table():
    """Section 2: the always-on table and then the 8-hour one, one row per profile and volume, a column per cloud."""
    esperadas = []
    for horas in ("always on", "8 h a day"):
        for perfil in v5.PERFILES:
            for volumen in v5.VOLUMENES:
                usd = [v5.cotizar(n, perfil, "haiku", volumen)["mes_usd"][horas] for n in NUBES]
                esperadas.append(f"| {perfil} | {volumen:,} | " + " | ".join(f"{u:,.2f}" for u in usd) + " |")
    assert [l for l in INFORME.splitlines() if l.startswith(("| lab |", "| prod |"))] == esperadas


def test_the_report_compares_databases_of_the_same_size():
    """Section 3: 2 vCPUs and 8 GiB with a standby; everything else is the production quote."""
    filas = json.loads((S22 / "resultados" / "precios.json").read_text(encoding="utf-8"))
    sql = ("Google Cloud", "Cloud SQL for PostgreSQL, Enterprise")
    computo = [730 * v5.precio(filas, "AWS", "Amazon RDS for PostgreSQL", "db.m6g.large", "us-east-1")["valor"],
               730 * (2 * v5.precio(filas, *sql, "High availability: dedicated vCPU", "us-central1")["valor"]
                      + 8 * v5.precio(filas, *sql, "High availability: dedicated memory", "us-central1")["valor"]),
               730 * 2 * v5.precio(filas, "Azure", "PostgreSQL Flexible Server", "D2ds v5", "westus3")["valor"]]
    disco, resto, total = [20 * 0.23, 10 * 0.34, 64 * 0.115], [], []
    for i, nube in enumerate(NUBES):
        c = v5.cotizar(nube, "prod")
        base = sum(l["costo_usd"] for l in c["por_hora"] if l["partida"].startswith(("RDS", "Database")))
        resto.append(730 * (c["por_hora_usd"] - base))
        total.append(c["mes_usd"]["always on"] - 730 * base + computo[i] + disco[i])
    fijo = [sum(t) for t in zip(computo, disco, resto)]
    for nombre, valores in (("Database compute", computo), ("Database storage", disco), ("The rest of the fixed cost", resto)):
        assert f"| {nombre} | " + " | ".join(f"{v:.2f}" for v in valores) + " |" in INFORME
    for nombre, valores in (("Fixed cost", fijo), ("Total at 100 queries a day", total)):
        assert f"| **{nombre}** | " + " | ".join(f"**{v:.2f}**" for v in valores) + " |" in INFORME


FACTURA = json.loads((S22 / "resultados" / "factura_gcp.json").read_text(encoding="utf-8"))


def _datos_de_la_cuenta(factura: dict) -> list[str]:
    """What must not be published with the bill: a field outside the fixed ones, or a value shaped like an account, invoice or
    project identifier."""
    campos = {"leida", "fuente", "moneda", "pesos_por_usd", "tipo_de_cambio_de", "servicios", "total"}
    texto = json.dumps(factura)
    return sorted(set(factura) - campos) + re.findall(r"\b[0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6}\b|\b\d{4}-\d{4}-\d{4}\b|\b\d{9,}\b|"
                                                      r"\b[a-z][a-z0-9-]*-(?=[a-z0-9]*\d)[a-z0-9]{4,}\b", texto)


def test_the_bill_is_published_without_the_account():
    assert _datos_de_la_cuenta(FACTURA) == []


@pytest.mark.parametrize("cambio", [
    {"fuente": "account 0A0A0A-1B1B1B-2C2C2C"}, {"fuente": "Billing ID 1111-2222-3333"}, {"fuente": "invoice 1234567890"},
    {"fuente": "project prueba-9abc"}, {"proyecto": "x"},
])
def test_a_bill_with_an_identifier_is_detected(cambio):
    assert _datos_de_la_cuenta({**FACTURA, **cambio}) != []


def test_the_report_compares_the_bill_with_what_was_expected():
    """Section 5: the bill in pesos and in dollars, against the figures the plan wrote before reading it."""
    uso = {s: v["uso"] for s, v in FACTURA["servicios"].items()}
    redondeo = 0.005 * len(uso)          # the console rounds each service to cents, and the total apart
    assert sum(v["uso"] + v["ahorro"] for v in FACTURA["servicios"].values()) == pytest.approx(FACTURA["total"], abs=redondeo)
    cimientos = sum(uso[s] for s in ("Cloud SQL", "Cloud Key Management Service (KMS)", "Cloud DNS", "Networking"))
    for nombre, mxn, esperado, cifras in (("Model", uso["Vertex AI"], 1.358, 3), ("Foundation", cimientos, 0.06, 3),
                                          ("Total after savings", FACTURA["total"], 1.42, 2),
                                          ("Total before savings", sum(uso.values()), 1.42, 2)):
        usd = mxn / FACTURA["pesos_por_usd"]
        error = f"{(usd - esperado) / esperado * 100:+.1f}%".replace("-", "−")
        assert f"| {nombre} | {mxn:.2f} | {usd:.{cifras}f} | {esperado} | {error} |" in INFORME


def test_the_command_prints_the_quote_and_says_it_is_partial(capsys):
    v5.main(["--proveedor", "Azure", "--perfil", "prod", "--consultas-dia", "10"])
    salida = capsys.readouterr().out
    c = v5.cotizar("Azure", perfil="prod", consultas_dia=10)
    assert f"always on: {c['mes_usd']['always on']:.2f} USD" in salida
    assert "PARTIAL" in salida and "Prompt Shields" in salida and "| N |" in salida


def test_the_command_refuses_a_negative_volume(capsys):
    with pytest.raises(SystemExit) as fin:
        v5.main(["--provider", "AWS", "--queries-per-day", "-5"])
    assert fin.value.code == 2 and "consultas_dia" in capsys.readouterr().err


def test_the_command_writes_the_table_only_when_asked(tmp_path, monkeypatch, capsys):
    publicado, destino = v5.CUADRO.read_text(encoding="utf-8"), tmp_path / "cuadro.json"
    monkeypatch.setattr(v5, "CUADRO", destino)
    v5.main(["--proveedor", "AWS"])
    assert not destino.exists()
    v5.main(["--escribir"])
    assert destino.read_text(encoding="utf-8") == publicado      # the same bytes: a rewrite leaves no diff


def test_the_help_says_what_the_command_does(capsys):
    with pytest.raises(SystemExit) as fin:
        v5.main(["--help"])
    assert fin.value.code == 0 and "monthly cost of LegacyBridge" in capsys.readouterr().out
