"""Week 20, activity 10: what the week's CI must run, and when it must run.

1. `eval-semana-20` runs a test for each optimization the plan lists (activity 10, step 1), wherever that test lives:
   most of the code is week 19's agent and stacks, so most of the tests are in `semana-19/tests`. Each entry of PLAN
   names the file and one test in it that shows the property, so a renamed or deleted test fails here.
2. A workflow runs whenever a file its tests read changes. GitHub's path filter keeps the last pattern that matches,
   so a `!semana-19/**/*.md` after `semana-19/**` dropped the ADRs: ADR 0020 (#438) broke two architecture tests on
   main and no check ran (#439). The rule now: a week's workflow runs on any change under its week's folder, plus the
   other weeks' files its code reads.
"""
from __future__ import annotations

import ast
import subprocess
from pathlib import Path, PurePosixPath

import pytest
import yaml

RAIZ = Path(__file__).absolute().parents[2]
FLUJOS = RAIZ / ".github" / "workflows"

# The plan's list (activity 10, step 1) → the test files that show it, each with one test that must exist in it.
PLAN = {
    "the router rules": [("semana-19/tests/test_agente_ruteo.py",
                          "test_step_pressure_escalates_at_the_seventh_model_turn_and_only_once"),
                         ("semana-19/tests/test_infra_ruteo.py", "test_without_ruteo_the_templates_are_todays")],
    "the cache points": [("semana-19/tests/test_agente_cache.py", "test_nunca_mas_de_4_puntos"),
                         ("semana-19/tests/test_infra_cache.py",
                          "test_la_cache_llega_al_agente_solo_si_no_es_la_de_omision")],
    "the EMF schema": [("semana-19/tests/test_agente_telemetria_ruteo.py", "test_emf_holds_ten_custom_metrics")],
    "the dashboard's widgets against the metrics the code emits": [
        ("semana-19/tests/test_tablero.py", "test_el_tablero_y_las_alarmas_solo_nombran_metricas_que_el_codigo_emite"),
        ("semana-19/tests/test_infra_cdk.py", "test_el_tablero_nombra_las_alarmas_y_metricas_del_codigo")],
    "the alarm definitions": [
        ("semana-19/tests/test_tablero.py", "test_las_alarmas_suman_a_lo_mas_las_10_metricas_de_la_capa_gratuita"),
        ("semana-19/tests/test_infra_cdk.py", "test_las_cuatro_alarmas_avisan_al_tema_y_suman_a_lo_mas_10_metricas")],
    "the batch input schema": [("semana-20/tests/test_lote_construir.py", "test_el_jsonl_cumple_el_formato_del_lote")],
    "the throttling values and their math": [
        ("semana-20/tests/test_capacidad_limites.py",
         "test_la_tasa_de_post_sale_de_la_menor_cota_de_la_cuota_con_su_margen"),
        ("semana-19/tests/test_infra_capacidad.py", "test_cada_ruta_lleva_su_rate_y_burst_del_perfil")],
    "the terminal states (H4)": [
        ("semana-19/tests/test_consultas_terminales.py", "test_el_destino_marca_la_consulta_con_su_motivo"),
        ("semana-19/tests/test_agente_plazo.py", "test_el_plazo_configurado_queda_por_debajo_del_timeout_con_su_margen")],
    "Retrieve (H2)": [("semana-19/tests/test_agente_significados.py",
                       "test_el_catalogo_y_los_significados_van_juntos_cada_uno_con_su_fuente")],
    "encryption with the project key (H10, H14)": [
        ("semana-19/tests/test_infra_cifrado.py",
         "test_cada_recurso_cifrable_de_todas_las_pilas_esta_en_la_llave_o_es_una_excepcion_documentada")],
    "the traces: parentage across the asynchronous hop": [
        ("semana-19/tests/test_trazas_e2e.py", "test_una_pregunta_es_una_traza_y_el_agente_cuelga_de_la_api")],
    "the traces: no content captured": [
        ("semana-19/tests/test_trazas_e2e.py", "test_ni_la_pregunta_ni_la_respuesta_ni_el_sql_salen_en_la_traza"),
        ("semana-19/tests/test_infra_trazas.py", "test_off_traces_nothing_and_grants_nothing")],
    "the quotation model (v3 and v4)": [
        ("semana-20/tests/test_cache_prediccion.py", "test_cache_por_paso_caso_a_mano"),
        ("semana-19/tests/test_costos.py",
         "test_v4_cobra_por_consulta_lo_que_v3_y_por_hora_las_partidas_contadas_del_stack")],
    "synth and cdk-nag: control with the dashboard and the alarms": [
        ("semana-19/tests/test_infra_cdk.py", "test_cdk_nag_sin_hallazgos_sin_suprimir")],
    "synth and cdk-nag: the batch stacks": [
        ("semana-19/tests/test_infra_lote.py", "test_cdk_nag_sin_hallazgos_en_los_stacks_del_lote")],
    "synth: the application inference profiles": [
        ("semana-19/tests/test_infra_etiquetas.py", "test_un_perfil_de_aplicacion_por_componente_copia_su_perfil_de_sistema")],
}

# The other weeks' files that week 20's code and tests read (activity 1's run, the batch facts, the instrumentation).
LEIDOS_FUERA = ["semana-13/golden/tareas_es.jsonl", "semana-13/seguridad/artnot.sql",
                "semana-13/herramientas/diccionario_extra.json", "semana-16/verdad/diccionario.json",
                "semana-16/verdad/riesgos.sql", "semana-17/instrumentacion/esquema.py",
                "semana-17/ci/eval_ci.py", "semana-17/resultados/eval_ci_local.json"]


def flujo(nombre: str) -> dict:
    datos = yaml.safe_load((FLUJOS / nombre).read_text(encoding="utf-8"))
    return {"on": datos.get("on", datos.get(True)), "jobs": datos["jobs"]}


def lo_corre(patrones: list[str], ruta: str) -> bool:
    """GitHub's `paths` filter: the last pattern that matches decides; a `!` pattern excludes."""
    decision = False
    for patron in patrones:
        negado = patron.startswith("!")
        if PurePosixPath(ruta).full_match(patron.removeprefix("!")):
            decision = not negado
    return decision


def comandos(nombre: str) -> str:
    return "\n".join(paso.get("run", "") for job in flujo(nombre)["jobs"].values() for paso in job["steps"])


def corre_pytest(nombre: str, archivo: str) -> bool:
    return pytest_corre(comandos(nombre), archivo)


def pytest_corre(texto: str, archivo: str) -> bool:
    """A pytest call in the commands runs the file: named itself, or its folder named without `--ignore=` for it."""
    for linea in texto.splitlines():
        if "-m pytest" not in linea:
            continue
        argumentos = linea.split("-m pytest", 1)[1].split("|", 1)[0].split()
        if f"--ignore={archivo}" in argumentos:
            continue
        if archivo in argumentos or str(PurePosixPath(archivo).parent) in argumentos:
            return True
    return False


def rastreados(carpeta: str) -> list[str]:
    salida = subprocess.run(["git", "ls-files", carpeta], cwd=RAIZ, capture_output=True, text=True, check=True)
    return salida.stdout.split()


def pruebas_de(archivo: str) -> set[str]:
    arbol = ast.parse((RAIZ / archivo).read_text(encoding="utf-8"))
    return {n.name for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")}


@pytest.mark.parametrize("vineta", PLAN)
def test_eval_semana_20_runs_each_file_the_plan_names(vineta):
    for archivo, _ in PLAN[vineta]:
        assert corre_pytest("eval-semana-20.yml", archivo), f"{vineta}: eval-semana-20 does not run {archivo}"


@pytest.mark.parametrize("vineta", PLAN)
def test_each_test_the_plan_names_exists(vineta):
    for archivo, prueba in PLAN[vineta]:
        assert prueba in pruebas_de(archivo), f"{vineta}: {archivo} has no {prueba}"


def test_the_map_only_names_tests_that_exist_as_files():
    for archivos in PLAN.values():
        for archivo, _ in archivos:
            assert (RAIZ / archivo).is_file(), archivo


def test_eval_semana_20_runs_on_any_change_under_weeks_19_and_20():
    patrones = flujo("eval-semana-20.yml")["on"]["pull_request"]["paths"]
    fuera = [r for r in rastreados("semana-19") + rastreados("semana-20") if not lo_corre(patrones, r)]
    assert not fuera, f"a change to these files would not run eval-semana-20: {fuera[:10]}"


@pytest.mark.parametrize("ruta", LEIDOS_FUERA)
def test_eval_semana_20_runs_when_another_weeks_file_it_reads_changes(ruta):
    assert (RAIZ / ruta).is_file(), ruta
    assert lo_corre(flujo("eval-semana-20.yml")["on"]["pull_request"]["paths"], ruta)


def test_eval_semana_19_runs_on_any_change_under_week_19():
    patrones = flujo("eval-semana-19.yml")["on"]["pull_request"]["paths"]
    fuera = [r for r in rastreados("semana-19") if not lo_corre(patrones, r)]
    assert not fuera, f"a change to these files would not run eval-semana-19: {fuera[:10]}"


def test_the_case_of_439_an_adr_alone_runs_the_architecture_tests():
    adr = "semana-19/arquitectura/adr/0020-tablero-y-alarmas.md"
    assert (RAIZ / adr).is_file()
    assert lo_corre(flujo("eval-semana-19.yml")["on"]["pull_request"]["paths"], adr)
    assert corre_pytest("eval-semana-19.yml", "semana-19/tests/test_arquitectura.py")


@pytest.mark.parametrize("patrones, ruta, esperado", [
    (["semana-19/**"], "semana-19/a/b.md", True),
    (["semana-19/**", "!semana-19/**/*.md"], "semana-19/a/b.md", False),
    (["semana-19/**", "!semana-19/**/*.md", "semana-19/a/*.md"], "semana-19/a/b.md", True),
    (["semana-19/**"], "semana-20/a.py", False),
    (["!**/README.md", "semana-19/**"], "semana-19/README.md", True),
])
def test_the_filter_reader_follows_githubs_last_match_rule(patrones, ruta, esperado):
    assert lo_corre(patrones, ruta) is esperado


@pytest.mark.parametrize("texto, esperado", [
    ("python -m pytest -q s/tests/test_a.py -rs", True),
    ("python -m pytest -q s/tests -rs | tee x", True),
    ("python -m pytest -q s/tests --ignore=s/tests/test_a.py -rs", False),
    ("python -m pytest -q s/otras -rs", False),
    ("echo s/tests/test_a.py", False),
    ("grep s/tests/test_a.py | python -m pytest -q s/otras", False),
])
def test_the_pytest_reader_counts_a_file_its_folder_and_its_ignore(texto, esperado):
    assert pytest_corre(texto, "s/tests/test_a.py") is esperado
