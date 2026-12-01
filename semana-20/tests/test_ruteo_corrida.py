"""Week 20, activity 4, step 5: the R1 run's script (caps, required environment and code, per-call route columns,
the comparison against the cache run and the prediction), without AWS."""
from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

import pytest

S20 = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(S20.parent / "semana-19"))

from agente import construccion as K  # noqa: E402

NOVA, HAIKU, SONNET = K.RUTEO_CANDIDATOS


def _cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


CORR = _cargar("ruteo_corrida", S20 / "ruteo" / "corrida.py")
ENTORNO = {"PRESUPUESTO_TAREA": "techo_semana20", "CACHE_PROMPT": "historial", "RUTEO": "r1"}


@pytest.fixture(scope="module")
def LB():
    return CORR.linea_base()


def test_the_cap_covers_the_predicted_bound_and_one_more_task(LB):
    """The cap stops a run only past the prediction's bound: the 20 tasks' bound with the ceiling, each warm-up task at
    the ceiling, and one more task's reservation, so cabe_otra never skips a task the bound allows."""
    E = LB._eval_aws()
    pr = json.loads(CORR.PREDICCION.read_text(encoding="utf-8"))["corrida"]
    techo = E.C.limite_de_tarea()
    assert techo.usd == pr["techo_por_tarea_usd"]
    tareas = len(E.tareas_ci()) + len(E.tareas_de_calentamiento())
    cota = pr["maximo_con_el_techo_usd"] + techo.usd * len(E.tareas_de_calentamiento()) + techo.usd
    assert CORR.TOPE_USD == math.ceil(cota * 4) / 4
    assert CORR.TOPE_TOKENS == techo.tokens * tareas


def test_the_cap_counts_only_its_own_files(LB, tmp_path):
    E = LB._eval_aws()
    (tmp_path / "crudo_eval_descartada_1.json").write_text(json.dumps({"gasto": {"usd": 0.4, "tokens": 70_000}}))
    (tmp_path / "otra.json").write_text(json.dumps({"gasto": {"usd": 9.0, "tokens": 9}}))
    t = LB.tope(E, tmp_path, CORR.corrida(LB))
    assert (t.usd, t.gastado_usd, t.gastado_tokens) == (CORR.TOPE_USD, 0.4, 70_000)
    assert CORR.corrida(LB).salida == CORR.SALIDA and CORR.SALIDA.parent == S20 / "resultados" / "ruteo"


@pytest.mark.parametrize("variables", [{**ENTORNO, "RUTEO": "off"},
                                       {k: v for k, v in ENTORNO.items() if k != "RUTEO"},
                                       {**ENTORNO, "CACHE_PROMPT": "off"},
                                       {**ENTORNO, "CACHE_TTL": "1h"},
                                       {**ENTORNO, "PRESUPUESTO_TAREA": "semana17"}])
def test_nothing_is_sent_unless_the_agent_runs_the_router_with_the_cache(LB, variables):
    with pytest.raises(SystemExit, match="no task is sent"):
        LB.exigir_entorno(variables, CORR.corrida(LB))
    LB.exigir_entorno(ENTORNO, CORR.corrida(LB))


def test_the_deployed_code_must_be_the_routers():
    assert "agente/ruteo.py" in CORR.CODIGO_RUTEO and "agente/presupuesto.py" in CORR.CODIGO_RUTEO
    assert set(CORR.CODIGO_RUTEO) >= set(_cargar("cache_corrida_r1", S20 / "cache" / "corrida.py").CODIGO_CACHE)
    assert all((S20.parent / "semana-19" / a).is_file() for a in CORR.CODIGO_RUTEO)


def _span(paso, modelo, *, descartada=False, motivo=None, usd=0.001, entrada=100, inicial=NOVA):
    return {"lab.step": paso, "gen_ai.request.model": modelo, "gen_ai.usage.input_tokens": entrada,
            "gen_ai.usage.output_tokens": 10, "gen_ai.usage.cache_read.input_tokens": 0,
            "gen_ai.usage.cache_creation.input_tokens": 0, "lab.cost.usd": usd, "lab.route.initial": inicial,
            "lab.route.escalated": modelo != inicial, "lab.route.discarded": descartada,
            **({"lab.route.reason": motivo} if motivo else {})}


# Three loop steps, four calls: Nova at step 1, a tool error moves step 2 to Haiku, whose answer at step 3 abstains
# and is resent to Sonnet. The spans come back in no order. As the agent writes them (agente/presupuesto.py), a chat
# span's lab.step is the call's number in the task, 1 to 4, the discarded call included: not the loop's step.
FILA = {"id_tarea": "c02-es", "pasos": 3, "spans_completos": True, "duracion_pasos_ms": [400.0, 900.0, 800.0, 1500.0],
        "spans_modelo": [_span(4, SONNET, motivo="abstencion", usd=0.02),
                         _span(1, NOVA, usd=0.0002),
                         _span(3, HAIKU, descartada=True, motivo="error_herramienta", usd=0.006),
                         _span(2, HAIKU, motivo="error_herramienta", usd=0.005)]}


def test_each_call_keeps_its_model_and_route_in_call_order():
    llamadas = CORR.llamadas_de(FILA)
    assert [(x["paso"], x["modelo"], x["descartada"]) for x in llamadas] == \
           [(1, NOVA, False), (2, HAIKU, False), (3, HAIKU, True), (3, SONNET, False)]
    assert [x["ms"] for x in llamadas] == [400.0, 900.0, 800.0, 1500.0]
    assert [x["motivo"] for x in llamadas] == [None, "error_herramienta", "error_herramienta", "abstencion"]
    assert [x["llamada"] for x in llamadas] == [1, 2, 3, 4]


def test_a_task_the_budget_stopped_has_one_loop_step_without_a_call():
    """When the budget stops a task, the loop counts the step it refused (no call, no span): the R1 run's c06-en has
    11 steps and 10 calls."""
    fila = {**FILA, "pasos": 4, "motivo": "presupuesto_tarea"}
    (l,) = CORR.columnas({"filas": [fila]}, [{"id": "c02-es", "fase": "principal"}])
    assert l["spans_modelo_validos"] is True and l["ruta"]["final"] == SONNET
    (l,) = CORR.columnas({"filas": [{**fila, "motivo": "responder"}]}, [{"id": "c02-es", "fase": "principal"}])
    assert l["spans_modelo_validos"] is False


def test_the_task_line_says_its_route():
    (l,) = CORR.columnas({"filas": [FILA]}, [{"id": "c02-es", "fase": "principal"}])
    assert l["spans_modelo_validos"] is True and len(l["llamadas_modelo"]) == 4
    assert l["ruta"] == {"inicial": NOVA, "final": SONNET, "escalamientos": 2, "descartadas": 1,
                         "motivos": ["error_herramienta", "abstencion"],
                         "usd_por_modelo": {NOVA: 0.0002, HAIKU: 0.011, SONNET: 0.02}}


@pytest.mark.parametrize("fila", [{**FILA, "pasos": 2},                       # another task's call leaked in
                                  {**FILA, "spans_completos": False},         # not the task's own spans
                                  {**FILA, "spans_modelo": FILA["spans_modelo"][:3]},     # a call is missing
                                  {**FILA, "spans_modelo": [*FILA["spans_modelo"], _span(2, HAIKU)]},   # one too many
                                  {**FILA, "spans_modelo": [*FILA["spans_modelo"][:3], _span(5, SONNET)]},  # a gap
                                  {**FILA, "spans_modelo": [{**s, "gen_ai.request.model": "otro"}
                                                            for s in FILA["spans_modelo"]]}])   # not a candidate
def test_spans_that_do_not_match_the_task_give_no_route(fila):
    (l,) = CORR.columnas({"calentamiento": [fila]}, [{"id": "c02-es", "fase": "calentamiento"}])
    assert l["spans_modelo_validos"] is False and l["llamadas_modelo"] is None and l["ruta"] is None


def _linea(id_, exito, usd, ruta=None, latencia=10.0, estado="respondida"):
    return {"id": id_, "fase": "principal", "exito": exito, "costo_usd": usd, "latencia_s": latencia,
            "estado": estado, "pasos": 3, "ruta": ruta}


def _ruta(inicial, final, escalamientos=0, descartadas=0, motivos=()):
    return {"inicial": inicial, "final": final, "escalamientos": escalamientos, "descartadas": descartadas,
            "motivos": list(motivos), "usd_por_modelo": {}}


PREDICCION = {"referencia_haiku": {"modelo_usd": 0.5, "real_actividad_3_usd": 0.5},
              "escenarios": {"solo_nova": {"total": 0.02}, "peor": {"total": 1.2}}, "equilibrio_fraccion_peor": 0.4}


def test_the_comparison_is_against_the_cache_run_and_the_prediction():
    def regla(valor, base, n):
        return {"valor": valor, "base": base, "n": n, "regresion": valor < base - 0.25}
    r1 = [_linea("a-es", True, 0.01, _ruta(NOVA, NOVA)),
          _linea("b-es", False, 0.03, _ruta(NOVA, HAIKU, 1, 1, ["abstencion"]), latencia=30.0),
          _linea("c-en", True, 0.05, _ruta(NOVA, SONNET, 2, 0, ["error_herramienta", "presion_pasos"])),
          _linea("d-en", True, 0.02, None)]
    cache = [_linea("a-es", True, 0.02), _linea("b-es", True, 0.03), _linea("c-en", False, 0.04),
             _linea("d-en", True, 0.03), {**_linea("x-es", True, 0.9), "fase": "calentamiento"}]
    c = CORR.comparar(r1, cache, PREDICCION, regla)
    assert c["exito"] == {"r1": 3, "cache": 3, "tareas": 4}
    assert c["regla_semana10_vs_cache"]["es"] == {"valor": 0.5, "base": 1.0, "n": 2, "regresion": True}
    assert c["regla_semana10_vs_cache"]["total"]["regresion"] is False
    assert c["costo"]["r1_usd"] == 0.11 and c["costo"]["cache_usd"] == 0.12
    assert c["costo"]["ahorro_vs_cache_pct"] == 8.3
    assert c["costo"]["predicho_usd"] == {"solo_nova": 0.02, "peor": 1.2, "haiku_solo": 0.5}
    assert c["ruta"] == {"tareas_con_ruta": 3, "por_modelo_final": {NOVA: 1, HAIKU: 1, SONNET: 1},
                         "escalamientos": 3, "descartadas": 1,
                         "motivos": {"abstencion": 1, "error_herramienta": 1, "presion_pasos": 1}}
    assert c["cambios"] == {"gana": ["c-en"], "pierde": ["b-es"]}
    assert c["latencia_s_mediana"] == {"r1": 10.0, "cache": 10.0}


def _zip(archivos: dict[str, bytes]) -> bytes:
    import io
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for nombre, contenido in archivos.items():
            z.writestr(nombre, contenido)
    return buf.getvalue()


def test_the_week_17_schema_the_spans_pass_through_is_checked_where_the_package_puts_it(LB, tmp_path):
    """The exporter keeps only the schema's keys, so a stale schema would drop lab.route.*: the run checks it too.
    The package puts semana-19/ under app/ and semana-17/ at its root, so a path from semana-19/ maps onto the zip."""
    assert "../semana-17/instrumentacion/esquema.py" in CORR.CODIGO_RUTEO
    raiz = tmp_path / "semana-19"
    (raiz / "agente").mkdir(parents=True)
    (tmp_path / "semana-17" / "instrumentacion").mkdir(parents=True)
    (raiz / "agente" / "ruteo.py").write_bytes(b"R1\n")
    (tmp_path / "semana-17" / "instrumentacion" / "esquema.py").write_bytes(b"lab.route\n")
    archivos = ("agente/ruteo.py", "../semana-17/instrumentacion/esquema.py")
    al_dia = {"app/agente/ruteo.py": b"R1\n", "semana-17/instrumentacion/esquema.py": b"lab.route\n"}
    assert LB.codigo_desplegado_al_dia(_zip(al_dia), raiz, archivos) == []
    viejo = {**al_dia, "semana-17/instrumentacion/esquema.py": b"before the router\n"}
    assert LB.codigo_desplegado_al_dia(_zip(viejo), raiz, archivos) == ["../semana-17/instrumentacion/esquema.py"]
