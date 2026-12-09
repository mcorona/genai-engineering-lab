"""Week 20, activity 9: the optimized run's script (ADR 0021 §1, §2, §4, §5), without AWS."""
from __future__ import annotations

import importlib.util
import io
import json
import sys
import zipfile
from pathlib import Path

import pytest

S20 = Path(__file__).absolute().parents[1]
S19 = S20.parent / "semana-19"
RES = S20 / "resultados"
sys.path.insert(0, str(S19))


def _cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


OPT = _cargar("optimizado_corrida", S20 / "optimizado" / "corrida.py")


def _jsonl(ruta: Path) -> list[dict]:
    return [json.loads(x) for x in ruta.read_text(encoding="utf-8").splitlines() if x.strip()]


@pytest.fixture(scope="module")
def LB():
    return OPT.linea_base()


# ---------------------------------------------------------------- §1, §2: what the run requires

def test_la_corrida_escribe_en_sus_archivos_con_sus_topes(LB):
    c = OPT.corrida(LB)
    assert (c.salida, c.detalle) == (RES / "optimizado", RES / "optimizado_detalle.jsonl")
    assert (c.tope_usd, c.tope_tokens) == (1.50, 2_200_000)


def test_el_costo_esperado_por_tarea_sale_de_la_prediccion_versionada(LB):
    pred = json.loads((RES / "optimizado_prediccion.json").read_text(encoding="utf-8"))
    central = pred["por_consulta"]["escenarios"][pred["por_consulta"]["central"]]["con_calentamiento_usd"]
    assert OPT.corrida(LB).costo_esperado_tarea == pytest.approx(central / 22)


@pytest.mark.parametrize("clave, valor", [
    ("PRESUPUESTO_TAREA", "semana17"), ("CACHE_PROMPT", None), ("CACHE_TTL", "1h"), ("RUTEO", "r1"),
    ("TRAZAS_OTLP", "on"), ("CAMINO_HERRAMIENTAS", "gateway")])
def test_un_ajuste_fuera_del_adr_detiene_la_corrida(LB, clave, valor):
    bueno = {"PRESUPUESTO_TAREA": "techo_semana20", "CACHE_PROMPT": "historial", "CAMINO_HERRAMIENTAS": "directo"}
    LB.exigir_entorno(bueno, OPT.corrida(LB))
    malo = {k: v for k, v in {**bueno, clave: valor}.items() if v is not None}
    with pytest.raises(SystemExit, match="no task is sent"):
        LB.exigir_entorno(malo, OPT.corrida(LB))


def test_compara_cada_archivo_del_agente_con_el_zip():
    esperados = sorted(p.relative_to(S19).as_posix() for p in (S19 / "agente").glob("*.py"))
    assert list(OPT.CODIGO_AGENTE) == esperados and len(esperados) > 6


def _paquete(archivos: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for nombre, contenido in archivos.items():
            z.writestr("app/" + nombre, contenido)
    return buf.getvalue()


def test_un_archivo_del_agente_distinto_detiene_la_corrida(LB):
    archivos = {a: (S19 / a).read_bytes() for a in OPT.CODIGO_AGENTE}
    LB.exigir_codigo(_paquete(archivos), OPT.corrida(LB))
    ultimo = OPT.CODIGO_AGENTE[-1]   # one outside activity 3's six files
    with pytest.raises(SystemExit, match=f"{ultimo}.*no task is sent"):
        LB.exigir_codigo(_paquete({**archivos, ultimo: b"# stale\n"}), OPT.corrida(LB))


# ---------------------------------------------------------------- the detail: activity 3's columns plus modelos

def _span(paso, modelo="claude-haiku-4-5-20251001"):
    return {"lab.step": paso, "gen_ai.request.model": modelo, "gen_ai.usage.input_tokens": 10,
            "gen_ai.usage.output_tokens": 2, "lab.cost.usd": 0.001}


def test_modelos_lista_el_modelo_de_cada_llamada_en_orden():
    datos = {"filas": [{"id_tarea": "t1", "pasos": 2, "spans_modelo": [_span(2, "otro"), _span(1)],
                        "duracion_pasos_ms": [5, 6]},
                       {"id_tarea": "t2", "pasos": 3, "spans_modelo": [_span(1)]}]}
    lineas = [{"id": "t1", "fase": "principal"}, {"id": "t2", "fase": "principal"}]
    t1, t2 = OPT.columnas(datos, lineas)
    assert t1["modelos"] == ["claude-haiku-4-5-20251001", "otro"] and t1["spans_modelo_validos"] is True
    assert t1["aciertos_cache"] is not None            # activity 3's columns are kept
    assert t2["modelos"] is None and t2["spans_modelo_validos"] is False


# ---------------------------------------------------------------- §4: the saving, split exactly

def _linea(i, usd, entrada, salida, lectura=0, escritura=0, modelos=None, **kw):
    return {"id": i, "fase": "principal", "costo_usd": usd, "tokens_entrada": entrada, "tokens_salida": salida,
            "tokens_cache_lectura": lectura, "tokens_cache_escritura": escritura,
            "modelos": modelos if modelos is not None else [OPT.HAIKU], **kw}


def test_sin_cache_cobra_los_tokens_de_cache_como_entrada():
    precios = OPT.M.cargar_precios()
    e, s = precios["haiku45_entrada_1m"]["valor"], precios["haiku45_salida_1m"]["valor"]
    l = _linea("t", 0.0, 1_000, 100, lectura=9_000, escritura=2_000)
    assert OPT.sin_cache_usd(l, precios) == pytest.approx((12_000 * e + 100 * s) / 1e6)


def test_las_tres_partes_suman_el_ahorro_exacto():
    precios = OPT.M.cargar_precios()
    opt = _linea("t", 0.004, 1_000, 100, lectura=9_000, escritura=0)
    a = OPT.atribuir(opt, {"costo_usd": 0.02}, precios)
    assert a["ruteo_usd"] == 0
    assert a["cache_usd"] == pytest.approx(OPT.sin_cache_usd(opt, precios) - 0.004)
    assert a["cache_usd"] + a["ruteo_usd"] + a["resto_usd"] == pytest.approx(a["ahorro_usd"]) == pytest.approx(0.016)


def test_una_llamada_de_otro_modelo_no_cuenta_como_ruteo_cero():
    opt = _linea("t", 0.004, 1_000, 100, modelos=[OPT.HAIKU, "us.amazon.nova-lite-v1:0"])
    a = OPT.atribuir(opt, {"costo_usd": 0.02}, OPT.M.cargar_precios())
    assert a["ruteo_usd"] is None and a["otros_modelos"] == ["us.amazon.nova-lite-v1:0"]
    sin = OPT.atribuir(_linea("t", 0.004, 1_000, 100, modelos=None) | {"modelos": None}, {"costo_usd": 0.02},
                       OPT.M.cargar_precios())
    assert sin["ruteo_usd"] is None                      # unknown models: no claim either way


# ---------------------------------------------------------------- §5 and the totals, on activity 3's real files

@pytest.fixture(scope="module")
def con_actividad_3(LB):
    """Activity 3's run stands in for the optimized one: its calls were all Haiku 4.5 (its raw chat spans)."""
    crudo = json.loads((RES / "cache" / "crudo_eval.json").read_text(encoding="utf-8"))
    assert {a["gen_ai.request.model"] for f in crudo["filas"] for a in f["spans_modelo"] or []} == {OPT.HAIKU}
    cache = [{**l, "modelos": [OPT.HAIKU] * (l.get("pasos") or 0)} for l in _jsonl(RES / "cache_detalle.jsonl")]
    corregida = _jsonl(RES / "corrida_corregida_detalle.jsonl")
    pred = json.loads((RES / "optimizado_prediccion.json").read_text(encoding="utf-8"))
    return OPT.comparar(cache, corregida, _jsonl(RES / "cache_detalle.jsonl"), pred,
                        LB._eval_aws().regla_semana10), cache, corregida


def test_el_ahorro_total_es_la_corregida_menos_la_optimizada(con_actividad_3):
    comp, cache, corregida = con_actividad_3
    c = comp["costo"]
    total_opt = sum(l["costo_usd"] for l in cache if l["fase"] == "principal")
    total_cor = sum(l["costo_usd"] for l in corregida if l["fase"] == "principal")
    assert c["optimizada_usd"] == pytest.approx(total_opt, abs=1e-6) == pytest.approx(0.505822, abs=1e-6)
    assert c["ahorro"]["total_usd"] == pytest.approx(total_cor - total_opt, abs=1e-6)
    partes = c["ahorro"]
    assert partes["cache_usd"] + partes["ruteo_usd"] + partes["resto_usd"] == pytest.approx(partes["total_usd"], abs=1e-6)
    assert partes["cache_usd"] > 0 and partes["ruteo_usd"] == 0
    assert c["error_total_pct"] == pytest.approx(round(100 * (total_opt - 0.510544) / 0.510544, 1))


def test_la_calidad_usa_la_regla_y_la_definicion_de_silenciosas_existentes(con_actividad_3):
    comp, cache, corregida = con_actividad_3
    q = comp["calidad"]
    principales = [l for l in cache if l["fase"] == "principal"]
    assert q["exito"] == {"optimizada": sum(bool(l["exito"]) for l in principales), "corregida": 16, "actividad_3": 17,
                          "tareas": 20}
    assert q["silenciosamente_equivocadas"]["optimizada"] == sorted(
        l["id"] for l in principales if l["estado"] == "respondida" and not l["exito"])
    assert set(q["regla_semana10"]) == {"vs_corregida", "vs_actividad_3"}
    assert q["regla_semana10"]["vs_actividad_3"]["total"]["regresion"] is False   # the same run against itself
    assert set(q["regla_semana10"]["vs_corregida"]) == {"es", "en", "total"}
    total = q["regla_semana10"]["vs_corregida"]["total"]
    assert (total["valor"], total["base"], total["n"]) == (0.85, 0.8, 20)   # this run's rate against the baseline's


def test_la_latencia_separa_frio_y_caliente(con_actividad_3):
    comp, _, _ = con_actividad_3
    assert set(comp["latencia"]) == {"frio", "caliente"}
    assert comp["latencia"]["caliente"]["tareas"] > 0
