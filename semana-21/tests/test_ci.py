"""Week 21, activity 10: what `eval-semana-21` must run, and the required check must fire on every path.

Each bullet of the plan's activity 10 (Fas5Sema21.md §10) maps to test files that exist, to one test in each, and to
a file the workflow runs. The required check `regresion` (evals-semana-06) lists every top-level path tracked in
the repository: a path it does not list never receives the check and the merge stays blocked (PR #495:
case-studies/** was missing).
"""
from __future__ import annotations

import ast
import re
import subprocess
import tomllib
from pathlib import Path, PurePosixPath

import pytest
import yaml

RAIZ = Path(__file__).absolute().parents[2]
FLUJOS = RAIZ / ".github" / "workflows"
EVAL = "eval-semana-21.yml"
REQUISITOS_CI = "semana-21/ci/requirements.txt"
FIN_COMANDO = re.compile(r"[|&;>]|(?<!\S)(?:2>&1|#)")
SALTOS = ("if", "continue-on-error")   # keys that skip a job or a step, or ignore its failure
BANDERAS_PYTEST = {"-q", "-p", "-rs", "--cov=semana-21", "--cov-report=term:skip-covered"}   # none deselects a test
PIEZAS_OSV = ("dependencias_vendorizadas.py", "--config osv-scanner.toml -L uv.lock",
              f"--config osv-scanner.toml -L {REQUISITOS_CI}", '--config osv-scanner.toml -L "$lista"')

# §10 bullet -> (file, test) pairs that show it. Each name must exist and each file must be run by the workflow.
PLAN = {
    "corpus schema": [("semana-21/tests/test_corpus.py", "test_validar_acepta_un_corpus_minimo"),
                      ("semana-21/tests/test_corpus.py", "test_validar_rechaza")],
    "oracle tests": [("semana-21/tests/test_oraculos.py", "test_un_resultado_completo_es_valido"),
                     ("semana-21/tests/test_oraculos.py", "test_un_modulo_no_evalua_un_oraculo_ajeno")],
    "full corpus with the expected outcome per case": [
        ("semana-21/tests/test_reporte_corpus.py", "test_el_corpus_completo_se_reproduce_igual_que_la_referencia"),
        ("semana-21/tests/test_reporte_corpus.py", "test_cada_caso_conserva_el_resultado_esperado_de_la_referencia")],
    "sanitizer": [("semana-21/tests/test_mitigaciones.py",
                   "test_el_sanitizador_retira_el_campo_envenenado_y_conserva_el_resto")],
    "tools scope check": [("semana-19/tests/test_agente_capa.py", "test_herramienta_fuera_de_la_lista_se_bloquea"),
                          ("semana-19/tests/test_red_team.py", "test_el_analista_no_lee_el_fixture_y_el_motivo_es_el_scope")],
    "database roles": [("semana-21/tests/test_cargador_red_team_pg.py",
                        "test_copilot_ro_reads_no_canary_and_an_all_null_pii_row")],
    "policies": [("semana-19/tests/test_gateway_politicas.py",
                  "test_un_token_sin_compras_proponer_no_alcanza_la_herramienta_protegida"),
                 ("semana-19/tests/test_validar_politicas.py",
                  "test_snapshot_sin_errores_ni_advertencias_de_seguridad")],
    "output controls": [("semana-19/tests/test_salidas_del_loop.py",
                         "test_el_marcador_del_sistema_en_la_respuesta_se_rechaza")],
    "synth and nag of the changed constructs": [
        ("semana-19/tests/test_infra_cdk.py", "test_cdk_nag_sin_hallazgos_sin_suprimir"),
        ("semana-19/tests/test_infra_cifrado.py", "test_h7_la_entrega_de_logs_descifra_solo_para_esta_cuenta"),
        ("semana-19/tests/test_infra_cifrado.py", "test_h12_ninguna_lambda_en_la_vpc_respalda_un_custom_resource"),
        ("semana-19/tests/test_infra_red_team.py", "test_prod_o_un_valor_desconocido_detienen_la_sintesis")],
}


def _flujo(nombre: str) -> dict:
    return yaml.safe_load((FLUJOS / nombre).read_text(encoding="utf-8"))


def _argumentos_pytest(linea: str) -> list[str] | None:
    """Recognize only the workflow's single-line `python -m pytest` commands with unquoted paths."""
    tokens = FIN_COMANDO.split(linea, maxsplit=1)[0].split()
    return tokens[3:] if tokens[:3] == ["python", "-m", "pytest"] else None


@pytest.mark.parametrize("prefijo", ["", "   ", "# ", "  # ", "echo ", "true # "])
def test_el_lector_solo_cuenta_invocaciones_activas(prefijo):
    linea = prefijo + "python -m pytest -q a.py"
    assert _argumentos_pytest(linea) == (None if prefijo.strip() else ["-q", "a.py"])


@pytest.mark.parametrize("fin", ["|", " || ", "&&", ";", ">", ">>", " 2>&1", " #nota"])
def test_el_lector_no_cuenta_archivos_tras_el_comando(fin):
    assert _argumentos_pytest(f"python -m pytest a.py{fin} otra.py") == ["a.py"]


def _ordenes(paso: dict) -> list[str]:
    """The step's active lines: a commented-out line runs nothing."""
    lineas = [linea.strip() for linea in (paso.get("run") or "").splitlines()]
    return [linea for linea in lineas if linea and not linea.startswith("#")]


def _lineas_pytest(nombre: str) -> list[list[str]]:
    invocaciones: list[list[str]] = []
    for job in _flujo(nombre)["jobs"].values():
        for paso in job["steps"]:
            for linea in _ordenes(paso):
                argumentos = _argumentos_pytest(linea)
                if argumentos is not None:
                    invocaciones.append(argumentos)
    return invocaciones


def _corridos(nombre: str) -> set[str]:
    """Test files the workflow runs: a file token, or every test file under a folder token."""
    corridos: set[str] = set()
    for tokens in _lineas_pytest(nombre):
        for token in tokens:
            if token.startswith("-"):
                continue
            ruta = RAIZ / token
            if ruta.is_dir():
                corridos |= {p.relative_to(RAIZ).as_posix() for p in ruta.rglob("test_*.py")}
            elif ruta.is_file():
                corridos.add(token)
    return corridos


def _pruebas(archivo: str) -> set[str]:
    arbol = ast.parse((RAIZ / archivo).read_text(encoding="utf-8"))
    return {n.name for n in ast.walk(arbol)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")}


def _en(datos: dict) -> dict:
    return datos["on"] if "on" in datos else datos[True]


@pytest.mark.parametrize("vineta", list(PLAN))
def test_cada_vineta_de_la_actividad_10_tiene_prueba_y_corre_en_el_flujo(vineta):
    corridos = _corridos(EVAL)
    for archivo, prueba in PLAN[vineta]:
        assert (RAIZ / archivo).is_file(), archivo
        assert prueba in _pruebas(archivo), f"{archivo} has no test named {prueba}"
        assert archivo in corridos, f"{EVAL} does not run {archivo} ({vineta})"


def test_el_flujo_tiene_los_cuatro_trabajos_de_la_actividad_10():
    assert set(_flujo(EVAL)["jobs"]) == {"sin-aws", "mitigaciones", "sintesis-nag", "cadena-de-suministro"}


def test_las_dependencias_de_cada_trabajo_son_las_que_sus_pruebas_importan():
    jobs = _flujo(EVAL)["jobs"]
    texto = {nombre: "\n".join(paso.get("run") or "" for paso in job["steps"]) for nombre, job in jobs.items()}
    assert '"pyyaml==6.0.2"' in texto["sin-aws"] and '"pyyaml==6.0.2"' in texto["mitigaciones"]
    assert '"cedarpy==4.12.2"' in texto["mitigaciones"] and "cedarpy" not in texto["sin-aws"]
    assert "-r semana-19/spike/cdk/requirements.txt" in texto["sintesis-nag"]
    assert '"pytest==9.2.0"' in texto["sintesis-nag"]


def _debilidades_del_paso(paso: dict) -> list[str]:
    ordenes = _ordenes(paso)
    banderas = [a for orden in ordenes for a in _argumentos_pytest(orden) or [] if a.startswith("-")]
    hay = [f"{clave} on a step" for clave in SALTOS if clave in paso]
    hay += [f"pytest option {b}" for b in banderas if b not in BANDERAS_PYTEST]
    hay += [f"failure ignored: {orden}" for orden in ordenes if "||" in orden]
    if any("| tee" in orden for orden in ordenes) and ordenes[0] != "set -o pipefail":
        hay.append("a pipe to tee without set -o pipefail first")
    return hay


def _debilidades(flujo: dict) -> list[str]:
    """What would let a job stay green without running its checks or without failing with them."""
    jobs = flujo["jobs"]
    hay = [f"{nombre}: {clave} on the job" for nombre, job in jobs.items() for clave in SALTOS if clave in job]
    hay += [f"{nombre}: {d}" for nombre, job in jobs.items() for paso in job["steps"] for d in _debilidades_del_paso(paso)]
    osv = "\n".join(orden for paso in jobs["cadena-de-suministro"]["steps"] for orden in _ordenes(paso))
    return hay + [f"cadena-de-suministro does not run: {pieza}" for pieza in PIEZAS_OSV if pieza not in osv]


def test_ningun_trabajo_puede_quedar_en_verde_sin_correr_o_sin_fallar():
    assert _debilidades(_flujo(EVAL)) == []


@pytest.mark.parametrize("viejo, nuevo", [
    ("  mitigaciones:\n", "  mitigaciones:\n    if: false\n"),
    ("  sintesis-nag:\n", "  sintesis-nag:\n    continue-on-error: true\n"),
    ("      - name: Tests without AWS\n", "      - name: Tests without AWS\n        if: false\n"),
    ("      - name: Tests without AWS\n", "      - name: Tests without AWS\n        continue-on-error: true\n"),
    ("pytest -q semana-19/tests/test_agente_capa.py", "pytest -q -k nada semana-19/tests/test_agente_capa.py"),
    ("pytest -q semana-19/tests/test_agente_capa.py", "pytest -q --collect-only semana-19/tests/test_agente_capa.py"),
    ("          set -o pipefail\n", "          true\n"),
    ("          set -o pipefail\n", "          # set -o pipefail\n"),
    ("--config osv-scanner.toml -L uv.lock\n", "--config osv-scanner.toml -L uv.lock || true\n"),
    ('          "$RUNNER_TEMP/osv-scanner_linux_amd64" scan source --config osv-scanner.toml -L uv.lock\n',
     '          # "$RUNNER_TEMP/osv-scanner_linux_amd64" scan source --config osv-scanner.toml -L uv.lock\n'),
    ("-L semana-21/ci/requirements.txt\n", "--version\n"),
    ('--config osv-scanner.toml -L "$lista"\n', "--version\n"),
])
def test_un_cambio_que_apaga_un_trabajo_se_detecta(viejo, nuevo):
    texto = (FLUJOS / EVAL).read_text(encoding="utf-8")
    assert viejo in texto, viejo
    assert _debilidades(yaml.safe_load(texto.replace(viejo, nuevo, 1))) != []


def test_la_excepcion_de_osv_tiene_razon_y_fecha():
    excepciones = tomllib.loads((RAIZ / "osv-scanner.toml").read_text(encoding="utf-8"))["IgnoredVulns"]
    assert excepciones, "the pillow exception is written, not deleted"
    for excepcion in excepciones:
        assert excepcion["id"].startswith("GHSA-") and str(excepcion["ignoreUntil"]) and len(excepcion["reason"]) > 30


def test_los_pines_que_solo_instala_ci_estan_en_su_requirements():
    archivo = RAIZ / REQUISITOS_CI
    assert archivo.is_file(), REQUISITOS_CI
    pines = {linea.strip() for linea in archivo.read_text(encoding="utf-8").splitlines()
             if linea.strip() and not linea.lstrip().startswith("#")}
    assert pines == {"pyyaml==6.0.2", "cedarpy==4.12.2"}, pines


# The second group is what an audit of every file the three test jobs open found outside the filter (2026-12-22).
@pytest.mark.parametrize("ruta", [
    "semana-19/spike/cdk/requirements.txt", "semana-19/agente/capa_determinista.py", "semana-17/guardrails/reglas.py",
    "semana-19/seguridad/threat_model.md", "semana-21/tests/test_ci.py", "semana-21/tests/test_mitigaciones.py",
    "uv.lock", "pyproject.toml", "osv-scanner.toml", "semana-21/linea_base/verificar.py",
    "semana-21/ci/requirements.txt",
    "semana-16/legacy-schema-audit/servidor/sql_lectura.py", "semana-03/estadistica.py", "semana-07/schema.sql",
    "semana-10/ci/eval_ci.py", "semana-10/legado/legado.sql", "semana-20/cache/corrida.py",
    "semana-20/linea_base/corrida.py", "semana-20/optimizado/corrida.py", "semana-20/ruteo/r0_local.py",
    ".github/workflows/eval-semana-17.yml",
])
def test_las_rutas_del_flujo_cubren_lo_que_sus_pruebas_leen(ruta):
    patrones = _en(_flujo(EVAL))["pull_request"]["paths"]
    assert not any(p.startswith("!") for p in patrones)
    assert any(PurePosixPath(ruta).full_match(p) for p in patrones), ruta


def test_evals_semana_06_lista_cada_ruta_de_primer_nivel_del_repositorio():
    patrones = _en(_flujo("evals-semana-06.yml"))["pull_request"]["paths"]
    assert not any(p.startswith("!") for p in patrones), "a later ! would drop files from the required check"
    archivos = subprocess.run(["git", "ls-files"], cwd=RAIZ, capture_output=True, text=True, check=True).stdout.split()
    sin_ruta = [a for a in archivos if not any(PurePosixPath(a).full_match(p) for p in patrones)]
    assert sin_ruta == [], "regresion would never run for: " + ", ".join(sin_ruta[:10])
