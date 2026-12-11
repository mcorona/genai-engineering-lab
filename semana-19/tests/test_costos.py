"""Week 19, activity 2: offline tests of the cost model ($0, no AWS, no model)."""
from __future__ import annotations

import importlib.util
import json
import re
import shlex
import sys
from pathlib import Path

import pytest

S19 = Path(__file__).resolve().parents[1]
COSTOS = S19 / "costos"


def cargar(ruta: Path, nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = m
    spec.loader.exec_module(m)
    return m


modelo = cargar(COSTOS / "modelo.py", "modelo_s19")
PRECIOS = json.loads((COSTOS / "precios.json").read_text(encoding="utf-8"))["precios"]


def correr(**kw):
    return modelo.modelo(modelo.Parametros(**kw))


def test_la_suma_de_partidas_da_el_total():
    r = correr(perfil="lab", consultas_dia=100, horas_dia=8)
    fijas_h = sum(l["costo_usd"] for l in r["fijas_por_hora"] if l["costo_usd"] is not None)
    fijas_m = sum(l["costo_usd"] for l in r["fijas_por_mes"] if l["costo_usd"] is not None)
    cons = sum(l["costo_usd"] for l in r["por_consulta"] if l["costo_usd"] is not None)
    assert r["costo_por_hora_usd"] == pytest.approx(fijas_h)
    assert r["costo_por_consulta_usd"] == pytest.approx(cons)
    assert r["total_mes_usd"] == pytest.approx(fijas_m + fijas_h * 30 * 8 + cons * r["consultas_mes"])


def test_cambiar_un_precio_cambia_el_resultado_de_forma_predecible(monkeypatch):
    base = correr(perfil="lab", consultas_dia=0, horas_dia=24)
    original = modelo.cargar_precios

    def con_rds_doble():
        p = json.loads(json.dumps(original()))
        p["rds_t4g_micro_hora"]["valor"] = p["rds_t4g_micro_hora"]["valor"] * 2
        return p

    monkeypatch.setattr(modelo, "cargar_precios", con_rds_doble)
    doble = correr(perfil="lab", consultas_dia=0, horas_dia=24)
    # Only the RDS instance changes: 0.016 USD per hour, 24 h per day, 30 days.
    assert doble["total_mes_usd"] - base["total_mes_usd"] == pytest.approx(0.016 * 24 * 30)


@pytest.mark.parametrize("consultas", [0, 1, 50, 500])
def test_prod_nunca_cuesta_menos_que_lab(consultas):
    lab = correr(perfil="lab", consultas_dia=consultas, horas_dia=8)
    prod = correr(perfil="prod", consultas_dia=consultas, horas_dia=8)
    assert prod["total_mes_usd"] >= lab["total_mes_usd"]


def test_cero_consultas_es_solo_el_costo_fijo():
    r = correr(perfil="lab", consultas_dia=0, horas_dia=8)
    assert r["consultas_mes"] == 0
    assert r["total_mes_usd"] == pytest.approx(r["costo_fijo_mes_usd"])


def test_creditos_no_dejan_numeros_negativos():
    r = correr(perfil="lab", consultas_dia=10, horas_dia=1, creditos_usd=10_000.0)
    assert r["total_mes_neto_usd"] == 0.0
    assert r["creditos_aplicados_usd"] <= r["total_mes_usd"]


def test_partidas_n_no_suman_y_marcan_parcial():
    lab = correr(perfil="lab", consultas_dia=10, horas_dia=8, version="v1")
    prod = correr(perfil="prod", consultas_dia=10, horas_dia=8, version="v1")
    # v1, lab: everything measured. Prod: only RDS Multi-AZ stays N, and it is not added to the total.
    assert lab["parcial"] is False and lab["partidas_no_medidas"] == []
    assert prod["parcial"] is True
    assert prod["partidas_no_medidas"] == ["RDS Multi-AZ, additional instance"]
    # v2 lists ApplyGuardrail as N (price and units not measured), outside the total.
    v2 = correr(perfil="lab", consultas_dia=10, horas_dia=8)
    assert v2["parcial"] is True and v2["partidas_no_medidas"] == ["ApplyGuardrail, text units",
                                                                    "ApplyGuardrail on retrieved passages, text units",
                                                                    "KMS requests (Decrypt, GenerateDataKey)"]
    assert all(l["costo_usd"] is None for g in ("fijas_por_hora", "fijas_por_mes", "por_consulta") for l in prod[g] if l["marca"] == "N")


def test_todo_precio_tiene_fuente_y_marca_valida():
    for clave, p in PRECIOS.items():
        assert p.get("fuente"), f"{clave} has no source"
        assert p["marca"] in {"M", "D", "N"}, f"{clave} has an invalid mark"
        assert p.get("fecha"), f"{clave} has no date"
        if p["valor"] is None:
            assert p["marca"] == "N", f"{clave} has no value, so it must be N"


def test_el_modelo_solo_usa_precios_con_fuente():
    usados = {l["precio_clave"] for g in ("fijas_por_hora", "fijas_por_mes", "por_consulta")
              for l in correr(perfil="prod", consultas_dia=5, horas_dia=8)[g]}
    assert usados <= set(PRECIOS), "the model uses a price key that does not exist"


def test_percentiles_en_orden():
    p50 = modelo.tokens_s13("tokens_in", "p50")
    p95 = modelo.tokens_s13("tokens_in", "p95")
    mx = modelo.tokens_s13("tokens_in", "max")
    assert 0 < p50 <= p95 <= mx


def test_perfiles_conocidos_y_error_si_no_existe():
    assert set(modelo.PERFILES) == {"lab", "prod"}
    with pytest.raises(ValueError):
        correr(perfil="qa")


def test_estimacion_base_de_la_actividad_3_es_kms_mas_endpoints_mas_presupuesto():
    lab = modelo.estimacion_base_hora("lab")
    assert lab["parcial"] is False
    assert lab["por_hora_usd"] == pytest.approx(2 / 730 + 2 * 0.01)
    presupuesto = [l for l in lab["lineas"] if l["partida"].startswith("AWS Budgets")][0]
    assert presupuesto["costo_usd"] == 0.0


def test_v1_se_conserva_y_v2_usa_los_tokens_del_agente_desplegado():
    """Activity 8, step 4: v1 (p95 of week 13) is kept as it was; v2 takes the mean of the deployed agent's 57 tasks,
    the same tasks Cost Explorer billed, so its model cost per query equals the spans' mean."""
    v1 = correr(perfil="lab", version="v1")
    assert round(v1["costo_por_consulta_usd"], 8) == 0.07989162 and v1["parametros"]["percentil_tokens"] == "p95"
    v2 = correr(perfil="lab")
    assert v2["parametros"]["version"] == "v2" and v2["parametros"]["percentil_tokens"] == "media"
    filas = modelo.filas_desplegado()
    assert len(filas) == 57
    media = sum(f["costo_usd"] for f in filas) / len(filas)
    haiku = sum(l["costo_usd"] for l in v2["por_consulta"] if l["partida"].startswith("Haiku"))
    assert haiku == pytest.approx(media, rel=1e-6)
    assert v2["costo_por_hora_usd"] == v1["costo_por_hora_usd"]   # the per-hour part did not change
    with pytest.raises(ValueError):
        correr(version="v5")   # v4 exists since week 20, activity 9


def test_tokens_del_desplegado_por_estadistico(tmp_path):
    (tmp_path / "crudo_eval.json").write_text(json.dumps({"calentamiento": [{"tokens_entrada": 100, "tokens_salida": 10}],
        "filas": [{"tokens_entrada": 300, "tokens_salida": 30}, {"estado": "no_corrida"}]}), encoding="utf-8")
    (tmp_path / "aprobacion_e2e.json").write_text(json.dumps({"tareas": [{"tokens_entrada": 200, "tokens_salida": 20}]}),
                                                  encoding="utf-8")
    assert modelo.tokens_desplegado("tokens_in", "media", tmp_path) == 200
    assert modelo.tokens_desplegado("tokens_out", "max", tmp_path) == 30
    assert modelo.tokens_desplegado("tokens_in", "p50", tmp_path) == 200


# Week 20, activity 6 (H2): what Retrieve adds to a query, from the Price List (M) or marked N

def test_retrieve_suma_la_consulta_a_s3_vectors_con_su_sku_y_deja_el_guardrail_de_los_pasajes_en_n():
    precios = modelo.cargar_precios()
    lineas = {l["partida"]: l for l in modelo.lineas_consulta(modelo.Parametros(), precios, 1000.0, 100.0)}
    consulta = lineas["S3 Vectors, QueryVectors requests"]
    assert consulta["marca"] == "M" and consulta["costo_usd"] == pytest.approx(1.0 * 2.5e-06)
    assert precios["s3vectors_consulta_solicitud"]["sku"] == "T87JYVZ5U6YCR6UD"
    pasajes = lineas["ApplyGuardrail on retrieved passages, text units"]
    assert pasajes["marca"] == "N" and pasajes["costo_usd"] is None
    p = precios["guardrail_politicas_pagadas_unidad_texto"]
    assert p["valor"] == pytest.approx(0.00015 + 0.00015 + 0.0001 + 0.0001)
    assert sorted(p["skus"]) == sorted(["8Z4D5YJ9KP2G3SFM", "V3DRG4UQ9AK3UEHC", "BWGV6PGXE535JNYG", "ZKCCTPJXTF33WCT5"])


def test_v4_cobra_por_consulta_lo_que_v3_y_por_hora_las_partidas_contadas_del_stack():
    """Week 20, activity 9 (ADR 0021): v4 is v3 per query; per hour it counts 3 interface endpoints, 3 customer managed
    keys and the Secrets Manager secret, where v3 (week 19's lab profile) has 2, 2 and none."""
    v3, v4 = correr(version="v3"), correr(version="v4")
    assert v4["costo_por_consulta_usd"] == v3["costo_por_consulta_usd"]
    h3 = {l["partida"]: l for l in v3["fijas_por_hora"]}
    h4 = {l["partida"]: l for l in v4["fijas_por_hora"]}
    endpoints = "VPC interface endpoints (endpoints x AZ-hour)"
    assert (h3[endpoints]["cantidad"], h4[endpoints]["cantidad"]) == (2.0, 3.0)
    kms = "KMS, customer managed keys (prorated)"
    assert h4[kms]["cantidad"] == pytest.approx(3 / modelo.HORAS_MES)
    secreto = h4["Secrets Manager, secrets (prorated)"]
    assert secreto["cantidad"] == pytest.approx(1 / modelo.HORAS_MES) and secreto["precio_clave"] == "secretsmanager_secreto_mes"
    assert "Secrets Manager, secrets (prorated)" not in h3
    extra = sum(l["costo_usd"] or 0 for l in v4["fijas_por_hora"]) - sum(l["costo_usd"] or 0 for l in v3["fijas_por_hora"])
    precio_secreto = PRECIOS["secretsmanager_secreto_mes"]["valor"] or 0
    assert extra == pytest.approx(PRECIOS["endpoint_interfaz_hora_az"]["valor"] + (1 + precio_secreto) / modelo.HORAS_MES)


def test_v4_no_cambia_v1_a_v3():
    for v in ("v1", "v2", "v3"):
        assert round(correr(version=v)["costo_por_hora_usd"], 6) == 0.04189


def test_v4_prod_sigue_los_adr_0003_y_0006():
    """Prod as decided: endpoints in 3 AZs (ADR 0006), the three of today; Multi-AZ database (ADR 0003, N)."""
    h = {l["partida"]: l for l in correr(perfil="prod", version="v4")["fijas_por_hora"]}
    assert h["VPC interface endpoints (endpoints x AZ-hour)"]["cantidad"] == 9.0
    assert h["KMS, customer managed keys (prorated)"]["cantidad"] == pytest.approx(3 / modelo.HORAS_MES)
    assert "RDS Multi-AZ, additional instance" in h and "Secrets Manager, secrets (prorated)" in h


def test_cada_version_dice_como_cobra_una_consulta():
    assert set(modelo.POR_CONSULTA) == set(modelo.VERSIONES)
    assert set(modelo.POR_CONSULTA.values()) <= {"v1", "v2", "v3"}


def test_the_readmes_estimate_example_is_the_models_real_output(monkeypatch, capsys):
    """README "Estimate your workload": its command, run as the CLI, prints exactly the example under it."""
    seccion = (S19 / "README.md").read_text(encoding="utf-8").split("## Estimate your workload\n", 1)[1]
    comando, salida = re.findall(r"```(?:sh|text)\n(.*?)```", seccion.split("\n## ", 1)[0], re.S)
    argv = shlex.split(comando)
    assert argv[:2] == ["python3", "semana-19/costos/modelo.py"]   # only the cost model runs, in this process
    monkeypatch.setattr(sys, "argv", argv[1:])
    modelo.main()
    assert capsys.readouterr().out == salida
