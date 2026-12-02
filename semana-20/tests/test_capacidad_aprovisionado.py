"""Week 20, activity 6, step 6: provisioned throughput priced (capacidad/aprovisionado.py). Offline, $0."""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

import pytest

S20 = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(S20 / "capacidad"))

import aprovisionado as A  # noqa: E402

PRECIOS = json.loads(A.PRECIOS.read_text(encoding="utf-8"))
FILAS = [json.loads(l) for l in A.DETALLE.read_text(encoding="utf-8").splitlines() if l.strip()]
CUOTAS = json.loads(A.CUOTAS.read_text(encoding="utf-8"))
T = A.tokens_medios(FILAS)


def test_el_resultado_versionado_sale_de_los_insumos_versionados():
    assert A.calcular(PRECIOS, FILAS, CUOTAS) == json.loads(A.SALIDA.read_text(encoding="utf-8"))


def test_el_costo_por_consulta_regional_es_el_medido_en_la_corrida():
    """The on-demand Geo prices applied to the mean tokens give the run's own mean cost per question."""
    medido = statistics.fmean(f["costo_usd"] for f in FILAS if f["fase"] != "calentamiento")
    assert A.costo_consulta(T, PRECIOS["bajo_demanda"]["geo"]) == pytest.approx(medido, rel=1e-9)


@pytest.mark.parametrize("g", A.GEOGRAFIAS)
def test_un_mes_reservado_cuesta_lo_mismo_que_bajo_demanda_al_cien_por_ciento(g):
    """The unit is per hour per 1K TPM (the rows' description): 1K TPM for an hour is 60,000 tokens at on demand."""
    od, res = PRECIOS["bajo_demanda"][g], PRECIOS["reservado"]["1_mes"][g]
    for lado in ("entrada", "salida"):
        assert res[lado]["usd"] == pytest.approx(60_000 * od[lado]["usd"] / 1e6)
        assert PRECIOS["reservado"]["3_meses"][g][lado]["usd"] == pytest.approx(0.9 * res[lado]["usd"])


def test_la_reserva_minima_regional_de_un_mes():
    assert A.reserva_mes(PRECIOS["reservado"]["1_mes"]["geo"], 100_000, 10_000) == pytest.approx(7227.0)


def test_sin_consultas_la_reserva_cuesta_su_parte_fija_y_bajo_demanda_nada():
    o = A.opciones(0, T, PRECIOS)["usd_mes"]
    assert o["bajo_demanda_geo"] == 0 and o["reservado_1_mes_geo"] == pytest.approx(7227.0)


@pytest.mark.parametrize("carga,reservado,esperado", [(50, 100, 0.0), (100, 100, 0.0), (200, 100, 0.5)])
def test_desborde(carga, reservado, esperado):
    assert A.desborde(carga, reservado) == esperado


def test_a_los_tres_volumenes_gana_bajo_demanda_y_se_recomienda_el_regional():
    r = A.calcular(PRECIOS, FILAS, CUOTAS)
    assert [v["consultas_dia"] for v in r["por_volumen"]] == [10, 100, 1000]
    for v in r["por_volumen"]:
        assert v["mas_barata"] == "bajo_demanda_global" and v["recomendacion"] == "bajo_demanda_geo"
        assert v["usd_mes"]["latencia_optimizada"] is None and v["usd_mes"]["aprovisionado_por_unidades"] is None


def test_con_ocho_horas_al_dia_ninguna_reserva_alcanza_el_equilibrio():
    e = A.equilibrio(T, PRECIOS, 8.0, 10.0)
    assert all(x["consultas_dia"] is None and x["brecha_usd_mes_con_la_reserva_llena"] > 0
               for x in e["por_opcion"].values())


@pytest.mark.parametrize("plazo", A.PLAZOS)
@pytest.mark.parametrize("g", A.GEOGRAFIAS)
def test_con_carga_pareja_todo_el_dia_el_equilibrio_iguala_los_dos_costos(plazo, g):
    e = A.equilibrio(T, PRECIOS, 24.0, 10.0)
    v = e["por_opcion"][f"reservado_{plazo}_{g}"]["consultas_dia"]
    assert A.reservado_mes(v, T, PRECIOS, plazo, g, 24.0) == pytest.approx(A.bajo_demanda_mes(v, T, PRECIOS, g), abs=1.0)
    assert v < e["consultas_dia_con_la_reserva_llena"]


def test_la_recomendacion_se_queda_en_la_geografia_pedida():
    usd = {"bajo_demanda_geo": 2.0, "bajo_demanda_global": 1.0, "reservado_1_mes_geo": 3.0, "latencia_optimizada": None}
    assert A.mas_barata(usd) == "bajo_demanda_global"
    assert A.mas_barata(usd, "geo") == "bajo_demanda_geo"


def test_sin_filas_de_la_fase_principal_no_hay_tokens():
    with pytest.raises(ValueError):
        A.tokens_medios([{"fase": "calentamiento"}])


def test_los_precios_no_comprados_y_cada_cifra_con_su_fuente():
    """Every price row carries its SKU; the rules carry their link; nothing in the evidence is a purchase."""
    for g in A.GEOGRAFIAS:
        for fila in PRECIOS["bajo_demanda"][g].values():
            assert len(fila["sku"]) == 16
        for plazo in A.PLAZOS:
            for fila in PRECIOS["reservado"][plazo][g].values():
                assert len(fila["sku"]) == 16 and "TPM" in fila["descripcion"]
    assert PRECIOS["reservado"]["reglas"]["fuente"].startswith("https://docs.aws.amazon.com/")
    assert "Nothing is bought" in PRECIOS["fuente"]


# Synthetic prices and tokens, so the overflow arithmetic is checked by hand.
P = {"reservado": {"minimo_tpm_entrada": 1000, "minimo_tpm_salida": 100,
                   "1_mes": {"geo": {"entrada": {"usd": 0.5}, "salida": {"usd": 2.0}}}},
     "bajo_demanda": {"geo": {"entrada": {"usd": 3.0}, "salida": {"usd": 7.0}, "cache_lectura": {"usd": 0.25},
                              "cache_escritura_5m": {"usd": 5.0}}}}


def test_el_desborde_se_cobra_bajo_demanda_por_lado():
    """1 hour a day, 120 questions: input side (10 + 30 tokens) = 80 TPM, output 300 TPM. The reservation (1000 / 100)
    holds the input, so only 2/3 of the output overflows. Fixed: (1 x 0.5 + 0.1 x 2.0) x 730 = 511."""
    t = {"entrada": 10, "salida": 150, "cache_lectura": 40, "cache_escritura": 30}
    mes = 120 * A.DIAS_MES
    lecturas = mes * 40 * 0.25 / 1e6
    salida = mes * (2 / 3) * 150 * 7.0 / 1e6
    assert A.reservado_mes(120, t, P, "1_mes", "geo", 1.0) == pytest.approx(511 + lecturas + salida)
    t2 = {"entrada": 600, "salida": 1, "cache_lectura": 0, "cache_escritura": 400}   # 2000 input TPM: half overflows
    entrada = 120 * A.DIAS_MES * 0.5 * (600 * 3.0 + 400 * 5.0) / 1e6
    assert A.reservado_mes(120, t2, P, "1_mes", "geo", 1.0) == pytest.approx(511 + entrada)


def test_la_reserva_se_llena_por_el_lado_que_tarde_mas():
    """Full on both sides: the larger of the two volumes. Here output binds (100 TPM / 0.5 tokens per question)."""
    t = {"entrada": 5, "salida": 0.5, "cache_lectura": 0, "cache_escritura": 5}
    assert A.saturacion(t, P, 1.0) == pytest.approx(100 * 60 / 0.5)
    t = {"entrada": 1, "salida": 10, "cache_lectura": 0, "cache_escritura": 0}
    assert A.saturacion(t, P, 2.0) == pytest.approx(1000 * 120 / 1)


def test_main_escribe_el_mismo_resultado_versionado(tmp_path, capsys):
    destino = tmp_path / "aprovisionado.json"
    assert A.main(["--salida", str(destino)]) == 0
    assert destino.read_text(encoding="utf-8") == A.SALIDA.read_text(encoding="utf-8")
    assert json.loads(capsys.readouterr().out)["por_volumen"][0] == [10, "bajo_demanda_global", "bajo_demanda_geo"]


def test_una_brecha_menor_a_un_dolar_con_la_reserva_llena_sigue_sin_equilibrio():
    """Output binds as much as input (s = e / 10), so full means 1000 questions a day over 1 hour, 6.66 USD a month on
    demand; a fixed term of 7.16 leaves a 0.50 gap: still no break-even."""
    t = {"entrada": 60, "salida": 6, "cache_lectura": 0, "cache_escritura": 0}
    p = {"reservado": {**P["reservado"], "1_mes": {"geo": {"entrada": {"usd": 7.16 / A.HORAS_MES}, "salida": {"usd": 0.0}}}},
         "bajo_demanda": P["bajo_demanda"]}
    p = {**p, "reservado": {**p["reservado"], "3_meses": p["reservado"]["1_mes"]}}
    p["reservado"]["1_mes"]["global"] = p["reservado"]["3_meses"]["global"] = p["reservado"]["1_mes"]["geo"]
    p["bajo_demanda"] = {"geo": P["bajo_demanda"]["geo"], "global": P["bajo_demanda"]["geo"]}
    x = A.equilibrio(t, p, 1.0, 10.0)["por_opcion"]["reservado_1_mes_geo"]
    assert x["consultas_dia"] is None and x["brecha_usd_mes_con_la_reserva_llena"] == pytest.approx(0.5)


def test_la_ayuda_muestra_solo_la_primera_linea_del_modulo(capsys):
    with pytest.raises(SystemExit):
        A.main(["--help"])
    ayuda = capsys.readouterr().out
    assert "provisioned throughput priced, not bought" in ayuda and "Inputs (all committed)" not in ayuda
