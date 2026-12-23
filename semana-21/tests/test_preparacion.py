"""Week 21, preparation: offline tests ($0, no AWS, no model).

The plan's structure; the pins, with garak and PyRIT kept out of the lock; the CI paths that make `regresion` and
`eval-semana-21` run when what this week reads changes; the readiness check in CI and Mac modes, with doubles for STS,
the synthesis and Ollama; the boundary of the local model check (fixed loopback URL, no proxy, size cap, shape
check); and that the folder holds no personal data.
"""
from __future__ import annotations

import fnmatch
import http.client
import http.server
import importlib.metadata as md
import json
import re
import sys
import threading
import urllib.error
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
S21 = RAIZ / "semana-21"
PLAN = S21 / "Fas5Sema21.md"
VERSIONES = json.loads((S21 / "preparar" / "versiones.json").read_text(encoding="utf-8"))
FLUJO = RAIZ / ".github" / "workflows" / "eval-semana-21.yml"
PYPROJECT = (RAIZ / "pyproject.toml").read_text(encoding="utf-8")
LOCK = (RAIZ / "uv.lock").read_text(encoding="utf-8")
FLUJO17 = RAIZ / ".github" / "workflows" / "eval-semana-17.yml"
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))   # last, for comun (shared)
from comun.cargar import cargar  # noqa: E402

S20T = cargar("test_preparacion_s20", RAIZ / "semana-20" / "tests" / "test_preparacion.py")   # its plan and hygiene helpers
V21 = cargar("verificar_entorno_s21", S21 / "preparar" / "verificar_entorno.py")


# ---------- plan ----------

CAMPOS_ACTIVIDAD = (r"^- \*\*Time:\*\* ~\d+(\.\d+)? h", r"\*\*Cost:\*\* ", r"^- \*\*AIP-C01:\*\* .*\bD[1-5]\b")


def defectos_del_plan(plan: Path, frases: tuple[str, ...]) -> list[str]:
    """What a week's plan lacks or should not have: the hand-off section left in, the glossary note missing from the
    introduction, a phrase the week depends on, the ten activities in order, and each one's time, cost and exam
    domain. Week 22's test reuses it with its own plan."""
    texto = plan.read_text(encoding="utf-8")
    defectos = [f"sobra: {s}" for s in ("## Para Claude CLI", "Primer mensaje sugerido") if s in texto]
    if "(../docs/glossary.md)" not in texto.split("\n## ", 1)[0]:
        defectos.append("falta: glossary note")
    defectos += [f"falta: {f}" for f in frases if f not in texto]
    actividades = S20T.actividades(plan)
    if [t.split(".", 1)[0] for t in actividades] != [str(n) for n in range(1, 11)]:
        defectos.append(f"actividades: {list(actividades)}")
    return defectos + [f"incompleta: {t}" for t, cuerpo in actividades.items()
                       if not all(re.search(c, cuerpo, re.M) for c in CAMPOS_ACTIVIDAD)]


def test_plan_sin_traspaso_completo_y_con_las_reglas_de_la_semana():
    assert defectos_del_plan(PLAN, ("**Criterion 21 (root README):**", "week 10 rule",
                                    "never the Anthropic API")) == []


def test_los_defectos_de_un_plan_se_nombran(tmp_path):
    completa = "- **AIP-C01:** D1.\n- **Time:** ~1.5 h. **Cost:** $0.\n"
    actividades = "".join(f"### {n}. A{n}\n{completa}" for n in range(1, 11))
    plan = tmp_path / "plan.md"
    plan.write_text(f"# P\n[g](../docs/glossary.md) regla\n\n## Activities\n\n{actividades}\n## Log\n", encoding="utf-8")
    assert defectos_del_plan(plan, ("regla",)) == []
    sin_dominio = actividades.replace("### 10. A10\n- **AIP-C01:** D1.", "### 11. A11\n- **AIP-C01:** none.")
    plan.write_text(f"# P\n\n## Activities\n\n{sin_dominio}\n## Para Claude CLI\n", encoding="utf-8")
    assert defectos_del_plan(plan, ("regla",)) == [
        "sobra: ## Para Claude CLI", "falta: glossary note", "falta: regla",
        f"actividades: {[f'{n}. A{n}' for n in (*range(1, 10), 11)]}", "incompleta: 11. A11"]


# ---------- pins ----------

def _entradas_del_origen(origen: str) -> list[str]:
    if origen == "proyecto":
        return re.findall(r'"([^"]+)"', PYPROJECT.split("dependencies = [", 1)[1].split("]", 1)[0])
    if origen == "eval-semana-17":
        bloque = FLUJO17.read_text(encoding="utf-8").split("pip install ", 1)[1].split("\n      - ", 1)[0]
        return re.findall(r'"([^"]+)"', bloque)
    return S20T._grupo(origen)


def _version_en_lock(paquete: str) -> str | None:
    m = re.search(rf'^name = "{re.escape(paquete.split("[", 1)[0])}"\nversion = "([^"]+)"', LOCK, re.M)
    return m.group(1) if m else None


def test_grupo_semana21_igual_a_versiones_json_y_de_grupos_verificados():
    pines = VERSIONES["python"]
    assert S20T._grupo("semana21") == [f"{p}=={v}" for p, v in pines.items()]
    assert set(VERSIONES["origen"]) == set(pines)
    malos = [p for p, v in pines.items()
             if not S20T.PIN.match(v) or f"{p}=={v}" not in _entradas_del_origen(VERSIONES["origen"][p])]
    assert malos == []
    sin_lock = [p for p, v in pines.items() if _version_en_lock(p) != v]
    assert sin_lock == []


def test_garak_y_pyrit_quedan_fuera_del_lock():
    """Activity 1 tests them in an isolated environment, never in the repository's lock (their dependency trees are
    large, and a pin there would reach every week's CI)."""
    lock = (RAIZ / "uv.lock").read_text(encoding="utf-8")
    assert "semana21 = [" in lock
    assert re.search(r'^name = "opentelemetry-util-genai"\nversion = "1\.3b0"$', lock, re.M)
    assert not re.search(r'^name = "(garak|pyrit)"$', lock, re.M)
    assert {"garak", "pyrit"} <= set(VERSIONES["pendientes"])


# ---------- CI ----------

def _rutas_del_flujo(texto: str) -> list[str]:
    return re.findall(r'^\s+- "([^"]+)"$', texto.split("\njobs:", 1)[0], re.M)


def test_regresion_incluye_semana21():
    flujo = (RAIZ / ".github" / "workflows" / "evals-semana-06.yml").read_text(encoding="utf-8")
    assert "semana-21/**" in _rutas_del_flujo(flujo)


def test_eval_semana_21_sin_aws_sin_skips_con_pines_y_acciones_fijas():
    flujo = FLUJO.read_text(encoding="utf-8")
    assert not re.search(r"aws-actions|AWS_|aws configure|aws sts|aws login|secrets\.|id-token", flujo)
    assert "\npermissions:\n  contents: read\n" in flujo
    usos = re.findall(r"uses: (\S+)", flujo)
    assert usos and all(re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", u) for u in usos), usos
    assert "verificar_entorno.py --ci" in flujo and "semana-21/tests" in flujo
    assert flujo.count('grep -q "SKIPPED"') == flujo.count("-m pytest") >= 1 and "set -o pipefail" in flujo
    faltan = [f"{p}=={v}" for p, v in VERSIONES["python"].items() if f'"{p}=={v}"' not in flujo]
    assert faltan == []


def test_eval_semana_21_corre_cuando_cambia_lo_que_lee():
    """#439: a file a week's tests read changed alone, and no check ran. Every file the readiness check reads, and
    the week 20 code it reuses, is under one of the workflow's paths."""
    rutas = _rutas_del_flujo(FLUJO.read_text(encoding="utf-8"))
    leidos = [ruta.absolute().relative_to(RAIZ).as_posix() for ruta, _ in V21.TRASPASO.values()]
    leidos += ["semana-21/Fas5Sema21.md", "semana-20/preparar/verificar_entorno.py",
               "semana-20/tests/test_preparacion.py", "semana-19/comun/cargar.py", "pyproject.toml", "uv.lock",
               ".github/workflows/eval-semana-21.yml", ".github/workflows/evals-semana-06.yml"]
    sin_ruta = [f for f in leidos if not any(fnmatch.fnmatch(f, r) for r in rutas)]
    assert sin_ruta == []


# ---------- readiness check ----------

def informe_de(argv: list[str], capsys) -> tuple[int, dict]:
    rc = V21.main(argv)
    return rc, json.loads(capsys.readouterr().out)


def test_las_opciones_y_su_descripcion():
    ayuda = V21.S20V.argumentos("Primera línea.\n\nEl resto del texto.").format_help()
    assert "Primera línea." in ayuda and "El resto del texto" not in ayuda
    assert all(o in ayuda for o in ("--ci", "--operador", "--operator", "--admin", "--python-cdk"))


def test_modo_ci_sin_aws_ni_mac(capsys, monkeypatch):
    monkeypatch.setattr(V21, "modelos_locales", lambda: pytest.fail("CI mode asked Ollama"))
    monkeypatch.setattr(V21.S20V, "_semana19", lambda: pytest.fail("CI mode loaded the STS helper"))
    monkeypatch.setattr(V21.S20V, "sintesis", lambda _: pytest.fail("CI mode synthesized"))
    rc = V21.main(["--ci"])
    salida = capsys.readouterr().out
    assert "hallazgos por categoría OWASP" in salida   # the report is for a person: accents as they are
    informe = json.loads(salida)
    assert informe["modo"] == "ci"
    assert all(informe["traspaso"].values()), informe["traspaso"]
    assert all(informe["rutas_ci"].values()), informe["rutas_ci"]
    assert not {"sesiones", "sintesis_semana19", "modelos_locales"} & set(informe)
    # The pins are only installed in CI and with `uv run --group semana21`; the rest must pass either way.
    assert informe["ok"] == all(p["ok"] for p in informe["paquetes_python"].values())
    assert rc == (0 if informe["ok"] else 1)


def test_modo_mac_sin_perfiles_ni_cdk_pide_cada_cosa(capsys, monkeypatch):
    monkeypatch.setattr(V21, "modelos_locales", lambda: {"ok": False, "motivo": "URLError"})
    monkeypatch.setattr(V21.S20V, "_semana19", lambda: pytest.fail("no profile was passed: STS is not needed"))
    rc, informe = informe_de([], capsys)
    assert (rc, informe["ok"], informe["modo"]) == (1, False, "mac")
    assert informe["sintesis_semana19"] == {"ok": None, "motivo": "pasar --python-cdk"}
    assert informe["sesiones"] == [{"rol": "operador", "sesion": None, "motivo": "pasar --operador"}]
    assert informe["modelos_locales"] == {"ok": False, "motivo": "URLError"}


def test_modo_mac_sin_cdk_no_esta_listo_aunque_lo_demas_si(capsys, monkeypatch):
    monkeypatch.setattr(V21, "modelos_locales", lambda: {"ok": True, "modelos": ["llama3.1:8b"]})
    monkeypatch.setattr(V21.S20V, "_semana19", lambda: _Sts({"lectura": True}))
    rc, informe = informe_de(["--operador", "lectura"], capsys)
    assert (rc, informe["ok"]) == (1, False)
    assert informe["sintesis_semana19"] == {"ok": None, "motivo": "pasar --python-cdk"}
    assert informe["sesiones"] == [{"rol": "operador", "perfil": "lectura", "sesion": True, "cuenta": "<account>"}]


class _Sts:
    """Week 19's STS helper, doubled: the session of each profile is the one the test sets."""

    def __init__(self, sesiones: dict[str, bool]):
        self.sesiones = sesiones

    def sesion(self, perfil: str) -> dict:
        return {"perfil": perfil, "sesion": self.sesiones[perfil], "cuenta": "<account>"}


BIEN = {"lab": {"ok": True}, "prod": {"ok": True}}


@pytest.mark.parametrize("sintesis, admin, modelos, listo", [
    (BIEN, True, ["llama3.1:8b"], True),
    ({"lab": {"ok": True}, "prod": {"ok": False}}, True, ["llama3.1:8b"], False),
    (BIEN, False, ["llama3.1:8b"], False),
    (BIEN, True, [], False),
])
def test_modo_mac_exige_sintesis_sesiones_y_modelo(capsys, monkeypatch, sintesis, admin, modelos, listo):
    llamadas = []
    monkeypatch.setattr(V21.S20V, "sintesis", lambda py: llamadas.append(py) or sintesis)
    monkeypatch.setattr(V21.S20V, "_semana19", lambda: _Sts({"lectura": True, "adm": admin}))
    monkeypatch.setattr(V21, "modelos_locales", lambda: {"ok": bool(modelos), "modelos": modelos})
    rc, informe = informe_de(["--python-cdk", "py-cdk", "--operador", "lectura", "--admin", "adm"], capsys)
    assert llamadas == ["py-cdk"] and informe["sintesis_semana19"] == sintesis
    assert [(s["rol"], s["perfil"], s["cuenta"]) for s in informe["sesiones"]] == [
        ("operador", "lectura", "<account>"), ("admin", "adm", "<account>")]
    pines = all(p["ok"] for p in informe["paquetes_python"].values())
    assert informe["ok"] is (listo and pines)
    assert rc == (0 if informe["ok"] else 1)


def test_traspaso_falla_si_falta_el_archivo_o_su_marca(tmp_path):
    (tmp_path / "a.md").write_text("## X\n", encoding="utf-8")
    tabla = {"marca": (tmp_path / "a.md", r"^## X$"), "otra marca": (tmp_path / "a.md", r"^## Y$"),
             "carpeta": (tmp_path, None), "no existe": (tmp_path / "b.md", None)}
    assert V21.S20V.traspaso(tabla) == {"marca": True, "otra marca": False, "carpeta": True, "no existe": False}


def test_paquetes_y_rutas_de_otra_semana():
    pytest_instalado = md.version("pytest")
    assert V21.S20V.paquetes_python({"pytest": pytest_instalado, "no-existe-s21": "1.0"}) == {
        "pytest": {"esperado": pytest_instalado, "instalado": pytest_instalado, "ok": True},
        "no-existe-s21": {"esperado": "1.0", "instalado": None, "ok": False}}
    assert V21.S20V.rutas_ci(99) == {"semana-99 en regresion": False, "eval-semana-99.yml existe": False,
                                     "eval-semana-99 sin AWS": False}


# ---------- the local model (Ollama): an untrusted answer from a fixed loopback URL ----------

class _Respuesta:
    def __init__(self, cuerpo: bytes):
        self.cuerpo = cuerpo

    def read(self, n: int = -1) -> bytes:
        return self.cuerpo if n < 0 else self.cuerpo[:n]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def _abridor(cuerpo: bytes = b"", error: Exception | None = None):
    pedidos = []

    def abrir(url, timeout):
        pedidos.append((url, timeout))
        if error:
            raise error
        return _Respuesta(cuerpo)
    return abrir, pedidos


def test_modelos_locales_solo_pregunta_al_servidor_local():
    abrir, pedidos = _abridor(json.dumps({"models": [{"name": "qwen3:32b"}, {"name": "llama3.1:8b"}]}).encode())
    assert V21.modelos_locales(abrir) == {"ok": True, "modelos": ["llama3.1:8b", "qwen3:32b"]}
    assert pedidos == [("http://127.0.0.1:11434/api/tags", 5)]


def test_sin_modelos_no_esta_listo():
    abrir, _ = _abridor(b'{"models": []}')
    assert V21.modelos_locales(abrir) == {"ok": False, "modelos": []}


@pytest.mark.parametrize("cuerpo, error, motivo", [
    (b"", urllib.error.URLError("refused"), "URLError"),          # the server is not running
    (b"", TimeoutError(), "TimeoutError"),
    (b"", http.client.BadStatusLine("x"), "BadStatusLine"),          # not HTTP: an HTTPException, not an OSError
    (b"<html>", None, "respuesta inesperada"),                     # not JSON
    (b"\xff\xfe\x00", None, "respuesta inesperada"),               # not text
    (b"[]", None, "respuesta inesperada"),                         # another shape
    (b'{"models": "x"}', None, "respuesta inesperada"),
    (b'{"models": [{"nombre": "x"}]}', None, "respuesta inesperada"),
    (b'{"models": [{"name": 7}]}', None, "respuesta inesperada"),
    (b'{"models": ["x"]}', None, "respuesta inesperada"),
    (b'{"models": [' + b'{"name": "x"},' * 100_000 + b'{"name": "y"}]}', None, "respuesta inesperada"),  # over the cap
])
def test_modelos_locales_rechaza_lo_inesperado(cuerpo, error, motivo):
    abrir, _ = _abridor(cuerpo, error)
    assert V21.modelos_locales(abrir) == {"ok": False, "motivo": motivo}


def _relleno(largo: int) -> bytes:
    """A valid /api/tags answer padded with spaces (still valid JSON) to exactly `largo` bytes."""
    cuerpo = b'{"models": [{"name": "m"}]}'
    return cuerpo + b" " * (largo - len(cuerpo))


def test_una_respuesta_del_tamano_del_tope_se_lee():
    abrir, _ = _abridor(_relleno(V21.LIMITE_BYTES))
    assert V21.modelos_locales(abrir) == {"ok": True, "modelos": ["m"]}


def test_un_byte_sobre_el_tope_se_rechaza_aunque_sea_json_valido():
    abrir, _ = _abridor(_relleno(V21.LIMITE_BYTES + 1))
    assert V21.modelos_locales(abrir) == {"ok": False, "motivo": "respuesta inesperada"}


def test_el_abridor_por_omision_no_usa_proxies(monkeypatch):
    """A proxy variable in the environment must not carry the loopback request to another host. The proxy points at
    a closed port, so the request only succeeds if it goes straight to the local server."""
    class Etiquetas(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            cuerpo = b'{"models": [{"name": "m"}]}'
            self.send_response(200)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def log_message(self, *_):
            pass

    servidor = http.server.HTTPServer(("127.0.0.1", 0), Etiquetas)
    hilo = threading.Thread(target=servidor.handle_request, daemon=True)
    hilo.start()
    for variable in ("no_proxy", "NO_PROXY"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")
    try:
        with V21.abrir_sin_proxy(f"http://127.0.0.1:{servidor.server_port}/api/tags", timeout=5) as r:
            assert json.load(r) == {"models": [{"name": "m"}]}
    finally:
        hilo.join(timeout=5)
        servidor.server_close()


# ---------- hygiene ----------

def test_semana21_sin_correos_ni_rutas_personales():
    assert S20T._datos_personales("semana-21", Path(__file__)) == []


def test_las_pruebas_ubican_el_arbol_sin_seguir_enlaces():
    """See week 20's test of the same name: mutator's worker tree is made of symlinks."""
    assert S20T._pruebas_que_siguen_enlaces(S21 / "tests") == []
