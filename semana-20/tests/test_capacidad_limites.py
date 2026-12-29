"""Week 20, activity 6 (H1, H4): the API throttling, the agent's concurrency and its deadlines, derived from the model
quota and the measured steps ($0, offline). The last tests rebuild the values in spike/perfiles.json from the committed
measurement and quota files, so a value cannot drift from its math."""
from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

import pytest

S20 = Path(__file__).absolute().parents[1]
PERFILES = S20.parent / "semana-19" / "spike" / "perfiles.json"


def _cargar():
    spec = importlib.util.spec_from_file_location("capacidad_limites", S20 / "capacidad" / "limites.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m          # dataclasses look the module up while the class is built
    spec.loader.exec_module(m)
    return m


L = _cargar()

PARAMETROS = {"percentil": 0.95, "margen_cuota": 0.8, "sondeo_s": 1.0, "holgura_sondeo": 2.0,
              "aprobaciones_rps": 1.0, "timeout_agente_s": 120, "factor_paso": 1.5, "escritura_s": 5,
              "edad_maxima_evento_s": 60, "margen_lectura_s": 30, "concurrencia_consultas": 5}
CUOTAS = {"rpm": 50.0, "tpm": 5_000_000.0, "burndown_salida": 5}


def fila(pasos, entrada=1000, salida=100, lectura=0, escritura=0, latencia=10.0, pasos_ms=(1000.0,), fase="principal"):
    return {"fase": fase, "pasos": pasos, "tokens_entrada": entrada, "tokens_salida": salida,
            "tokens_cache_lectura": lectura, "tokens_cache_escritura": escritura, "latencia_s": latencia,
            "pasos_modelo": [{"ms": ms} for ms in pasos_ms]}


def test_los_tokens_que_cuentan_para_la_cuota_no_incluyen_las_lecturas_de_cache():
    assert L.tokens_cuota(fila(1, entrada=1000, salida=100, escritura=500), 5) == 1000 + 500 + 5 * 100
    assert L.tokens_cuota(fila(1, entrada=1000, salida=100, escritura=500, lectura=90_000), 5) == 2000


def test_una_correccion_del_idioma_cuenta_como_otra_solicitud():
    m = L.medir([fila(2, pasos_ms=(1000.0, 1000.0, 3000.0))], 0.95, burndown=5)
    assert m.llamadas_max == 3 and m.paso_max_s == 3.0
    assert L.medir([{**fila(2), "pasos_modelo": None}], 0.95, burndown=5).llamadas_max == 2


def test_la_medicion_usa_solo_la_fase_principal():
    filas = [fila(99, latencia=999.0, fase="calentamiento"), fila(2, latencia=10.0), fila(4, latencia=20.0)]
    m = L.medir(filas, 0.95, burndown=5)
    assert (m.llamadas_mediana, m.llamadas_max) == (3.0, 4)
    assert m.llamadas_p95 == pytest.approx(3.9)
    assert m.latencia_p95_s == pytest.approx(19.5)


def test_la_tasa_de_post_sale_de_la_menor_cota_de_la_cuota_con_su_margen():
    m = L.Medicion(llamadas_mediana=5, llamadas_p95=10.0, llamadas_max=12, tokens_cuota_p95=40_000,
                   tokens_cuota_max=50_000, latencia_p95_s=60.0, paso_max_s=10.0)
    c = L.cotas(m, CUOTAS)
    assert c == {"solicitudes_qpm": 5.0, "tokens_qpm": 125.0}
    r = L.calcular(PARAMETROS, m, CUOTAS)
    assert r["throttling"]["POST /consultas"]["rate"] == pytest.approx(0.8 * 5.0 / 60, abs=1e-4)
    assert r["cota_que_manda"] == "solicitudes_qpm"


def test_con_mas_tokens_manda_la_cota_de_tokens():
    m = L.Medicion(llamadas_mediana=1, llamadas_p95=1.0, llamadas_max=1, tokens_cuota_p95=2_000_000,
                   tokens_cuota_max=2_000_000, latencia_p95_s=60.0, paso_max_s=10.0)
    r = L.calcular(PARAMETROS, m, CUOTAS)
    assert r["cota_que_manda"] == "tokens_qpm"
    assert r["throttling"]["POST /consultas"]["rate"] == pytest.approx(0.8 * 2.5 / 60, abs=1e-4)


def test_la_concurrencia_del_agente_sostiene_la_tasa_sin_cola():
    m = L.Medicion(llamadas_mediana=5, llamadas_p95=10.0, llamadas_max=12, tokens_cuota_p95=40_000,
                   tokens_cuota_max=50_000, latencia_p95_s=60.0, paso_max_s=10.0)
    r = L.calcular(PARAMETROS, m, CUOTAS)
    # 4 queries per minute that each take 60 s at p95: 4 at once.
    assert r["concurrencia"]["agente"] == math.ceil(0.8 * 5.0 * 60.0 / 60)
    assert r["throttling"]["POST /consultas"]["burst"] == r["concurrencia"]["agente"]


def test_get_y_aprobaciones():
    m = L.Medicion(llamadas_mediana=5, llamadas_p95=10.0, llamadas_max=12, tokens_cuota_p95=40_000,
                   tokens_cuota_max=50_000, latencia_p95_s=60.0, paso_max_s=10.0)
    r = L.calcular(PARAMETROS, m, CUOTAS)
    agente = r["concurrencia"]["agente"]
    assert r["throttling"]["GET /consultas/{id}"] == {"rate": agente * 1.0 * 2.0, "burst": int(2 * agente * 2.0)}
    assert r["throttling"]["POST /aprobaciones/{id}"] == {"rate": 1.0, "burst": 2}
    assert r["throttling"]["$default"] == r["throttling"]["POST /aprobaciones/{id}"]
    assert r["throttling"]["GET /aprobaciones/{id}"] == r["throttling"]["POST /aprobaciones/{id}"]   # week 26


def test_los_plazos_del_agente():
    m = L.Medicion(llamadas_mediana=5, llamadas_p95=10.0, llamadas_max=12, tokens_cuota_p95=40_000,
                   tokens_cuota_max=50_000, latencia_p95_s=60.0, paso_max_s=10.4)
    r = L.calcular(PARAMETROS, m, CUOTAS)
    # A step that starts just before the deadline still ends, with its write, before the timeout.
    assert r["plazo_bucle_s"] == 120 - math.ceil(10.4 * 1.5) - 5
    assert r["plazo_bucle_s"] + math.ceil(10.4 * 1.5) + 5 <= 120
    assert r["edad_maxima_evento_s"] == 60
    assert r["vencimiento_en_curso_s"] == 60 + 120 + 30


@pytest.mark.parametrize("cambio", [{"edad_maxima_evento_s": 59}, {"edad_maxima_evento_s": 21601},
                                    {"margen_cuota": 0.0}, {"margen_cuota": 1.5}, {"timeout_agente_s": 10},
                                    {"timeout_agente_s": 901}, {"sondeo_s": 0}])
def test_parametros_fuera_de_rango_se_rechazan(cambio):
    m = L.Medicion(llamadas_mediana=5, llamadas_p95=10.0, llamadas_max=12, tokens_cuota_p95=40_000,
                   tokens_cuota_max=50_000, latencia_p95_s=60.0, paso_max_s=10.0)
    with pytest.raises(ValueError):
        L.calcular({**PARAMETROS, **cambio}, m, CUOTAS)


MEDICION = L.Medicion(llamadas_mediana=5, llamadas_p95=10.0, llamadas_max=12, tokens_cuota_p95=40_000,
                      tokens_cuota_max=50_000, latencia_p95_s=60.0, paso_max_s=10.0)
SIN_PASO = L.Medicion(llamadas_mediana=5, llamadas_p95=10.0, llamadas_max=12, tokens_cuota_p95=40_000,
                      tokens_cuota_max=50_000, latencia_p95_s=60.0, paso_max_s=0.0)


@pytest.mark.parametrize("cambio", [{"edad_maxima_evento_s": 60}, {"edad_maxima_evento_s": 21600},
                                    {"margen_cuota": 1.0}, {"timeout_agente_s": 900},
                                    {"holgura_sondeo": 1.0}])
def test_los_bordes_validos_se_aceptan(cambio):
    assert L.calcular({**PARAMETROS, **cambio}, MEDICION, CUOTAS)


@pytest.mark.parametrize("cambio", [{"holgura_sondeo": 0}, {"aprobaciones_rps": 0}, {"sondeo_s": -1}])
def test_un_sondeo_holgura_o_tasa_humana_no_positivos_se_rechazan(cambio):
    with pytest.raises(ValueError):
        L.calcular({**PARAMETROS, **cambio}, MEDICION, CUOTAS)


def test_el_timeout_minimo_es_un_segundo():
    sin_escritura = {**PARAMETROS, "escritura_s": 0}
    assert L.calcular({**sin_escritura, "timeout_agente_s": 1}, SIN_PASO, CUOTAS)["plazo_bucle_s"] == 1
    with pytest.raises(ValueError):
        L.calcular({**sin_escritura, "timeout_agente_s": 0}, SIN_PASO, CUOTAS)


def test_un_plazo_de_cero_segundos_se_rechaza():
    # 10 s of step x 1.5 = 15, plus 5 of writing: a 20 s timeout leaves 0 for the loop.
    with pytest.raises(ValueError):
        L.calcular({**PARAMETROS, "timeout_agente_s": 20}, MEDICION, CUOTAS)
    assert L.calcular({**PARAMETROS, "timeout_agente_s": 21}, MEDICION, CUOTAS)["plazo_bucle_s"] == 1


def test_get_sigue_al_intervalo_de_sondeo_y_las_aprobaciones_a_su_tasa():
    r = L.calcular({**PARAMETROS, "sondeo_s": 0.5, "aprobaciones_rps": 2.0}, MEDICION, CUOTAS)
    agente = r["concurrencia"]["agente"]
    assert r["throttling"]["GET /consultas/{id}"]["rate"] == agente * 2 * 2.0
    assert r["throttling"]["POST /aprobaciones/{id}"] == {"rate": 2.0, "burst": 4}
    r = L.calcular({**PARAMETROS, "aprobaciones_rps": 0.2}, MEDICION, CUOTAS)
    assert r["throttling"]["POST /aprobaciones/{id}"]["burst"] == 1


def test_sin_filas_principales_no_hay_medicion():
    with pytest.raises(ValueError):
        L.medir([fila(3, fase="calentamiento")], 0.95, burndown=5)


@pytest.mark.parametrize("perfil", ["lab", "prod"])
def test_perfiles_json_tiene_los_valores_que_da_la_matematica(perfil):
    cfg = json.loads(PERFILES.read_text(encoding="utf-8"))[perfil]["capacidad"]
    esperado = L.desde_archivos(perfil)
    assert {k: v for k, v in cfg.items() if k != "parametros"} == esperado


def test_con_la_medicion_versionada_manda_la_cuota_de_solicitudes():
    """With caching on and the router off (the current configuration), the requests quota binds, not the tokens."""
    r = L.desde_archivos("lab")
    assert r["cota_que_manda"] == "solicitudes_qpm"
    assert r["medicion"]["llamadas_p95"] == pytest.approx(10.1)
    assert r["throttling"]["POST /consultas"]["rate"] < 50 / 60


def test_la_concurrencia_reservada_deja_las_100_sin_reservar():
    cuotas = json.loads((S20 / "resultados" / "capacidad" / "cuotas.json").read_text(encoding="utf-8"))
    r = L.desde_archivos("lab")
    total = cuotas["lambda"]["L-B99A9384"]["valor"]
    assert r["concurrencia"]["agente"] + r["concurrencia"]["consultas"] + L.OTRAS_RESERVADAS <= (
        total - cuotas["lambda"]["sin_reservar_minimo"]["valor"])


def test_main_imprime_los_valores_del_perfil(capsys):
    assert L.main(["--profile", "prod"]) == 0
    assert json.loads(capsys.readouterr().out) == L.desde_archivos("prod")
