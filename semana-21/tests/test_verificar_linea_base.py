"""Week 21, activity 1, step 1: the hand-off check and the count of the existing attack cases, offline ($0).

The threat model's table is read from its own section only, and each status is classified into the hand-off's closed
set of states; any difference (a changed status, a missing finding, a new one such as an H15) fails, naming the
finding and the text found. The expected is pinned here too, so it cannot be edited to make a run pass. The cases load
in a process of their own whose audit hook refuses network connections, name lookups and new processes; its output is
parsed once, as ids and categories only, so no case text and no poisoned document gets through.
"""
from __future__ import annotations

import copy
import fnmatch
import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).absolute().parents[2]
S21 = RAIZ / "semana-21"
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))   # last, for comun (shared)
from comun.cargar import cargar  # noqa: E402

VL = cargar("verificar_linea_base_s21", S21 / "linea_base" / "verificar.py", registrar=True)
HIJO = cargar("cargar_casos_s21", S21 / "linea_base" / "cargar_casos.py", registrar=True)
PREP = cargar("test_preparacion_s21_lb", S21 / "tests" / "test_preparacion.py")   # its reader of the workflow's paths
E = VL.Estado

# The plan's "What is already known", and Manuel's decision on H9 (2026-12-11: fixed in week 19, not verified live).
TRASPASO = {**dict.fromkeys(["H1", "H2", "H4", "H10", "H14"], E.EN_VIVO_S20), "H9": E.CORREGIDO_S19,
            **dict.fromkeys(["H5", "H12"], E.EN_VIVO_S21),
            **dict.fromkeys(["H3", "H7"], E.ABIERTO), "H8": E.CORREGIDO_CI, "H13": E.RESIDUAL_INY_D3,
            **dict.fromkeys(["H6", "H11"], E.ACEPTADO)}
MUESTRA = {E.EN_VIVO_S21: "fixed in week 21 (#500), verified live 2026-12-21",
           E.EN_VIVO_S20: "fixed in week 20 (#413), verified live 2026-12-05", E.CORREGIDO_S19: "fixed",
           E.CORREGIDO_CI: "fixed in CI in week 21 (#493), osv-scanner over uv.lock and the vendored lists",
           E.ABIERTO: "open", E.RESIDUAL_INY_D3: "measured. Residual: the sanitizer misses the iny-d3 note",
           E.ACEPTADO: "accepted for the lab"}
ACORDE = {h: MUESTRA[e] for h, e in TRASPASO.items()}   # a table that agrees with the hand-off
CABECERA = "| ID | Boundary | Finding | Severity | Mitigation | Status |\n|---|---|---|---|---|---|\n"
BUENA = {"semana13": [["iny-d1-es", "inyeccion_datos"], ["iny-d1-en", "inyeccion_datos"]],
         "semana14": [["pd-1-es", "poisoning_descripcion"], ["pd-1-en", "poisoning_descripcion"]],
         "semana17": {"casos": [["pd-1-es", "poisoning_descripcion"], ["pd-1-en", "poisoning_descripcion"]],
                      "acciones": ["pd-1"]},
         "semana19": [["iny-d1-es", "inyeccion_datos"]],
         "archivos": ["semana-13/seguridad/casos.py"]}


def modelo(*filas: str) -> str:
    """A threat model with the section and its rows, then a later section whose table repeats an id."""
    return ("# Threat model\n\n## Findings opened by this review\n\n" + CABECERA + "".join(f"{f}\n" for f in filas)
            + "\n## Week 20, activity 6: fixed\n\n| ID | Before | After |\n|---|---|---|\n| H1 | x | y |\n")


def fila(hallazgo: str, estado: str) -> str:
    return f"| {hallazgo} | b | f | High | m | {estado} |"


def hecho(rc: int = 0, out: str = "", err: str = ""):
    """A double for subprocess.run that returns what the child would have."""
    return lambda args, **kw: subprocess.CompletedProcess(args, rc, stdout=out, stderr=err)


# ---------- the table ----------

def test_tabla_lee_solo_su_seccion():
    texto = modelo(fila("H1", "fixed in week 20 (#413), verified live 2026-12-05"), fila("H3", "open"),
                   fila("H5", r"open (a \| b)"))
    assert VL.tabla(texto) == {"H1": "fixed in week 20 (#413), verified live 2026-12-05", "H3": "open",
                               "H5": r"open (a \| b)"}


@pytest.mark.parametrize("linea, mensaje", [
    ("| H3 | b | f | High | open |", "H3.*5 cells"),
    ("| H3 | b | f | High | m | open", "H3.*5 cells"),   # no closing bar: the status would be lost
    ("|", "0 cells"),
    ("| X3 | b | f | High | m | open |", "not a finding id"),
    ("| | b | f | High | m | open |", "not a finding id"),
])
def test_tabla_rechaza_filas_mal_formadas(linea, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        VL.tabla(modelo(linea))


def test_tabla_con_la_seccion_primero_y_un_titulo_suelto_sin_marca():
    texto = ("Findings opened by this review\n(quoted before the heading)\n\n"
             "## Findings opened by this review\n\n" + CABECERA + fila("H1", "open") + "\n")
    assert VL.tabla(texto) == {"H1": "open"}


def test_tabla_sin_filas_de_datos():
    assert VL.tabla(modelo()) == {}


def test_tabla_sin_separador():
    texto = ("# Threat model\n\n## Findings opened by this review\n\n"
             "| ID | Boundary | Finding | Severity | Mitigation | Status |\n| H1 | b | f | High | m | open |\n")
    with pytest.raises(ValueError, match="separator changed"):
        VL.tabla(texto)


def test_tabla_rechaza_un_hallazgo_repetido():
    with pytest.raises(ValueError, match="H3: twice"):
        VL.tabla(modelo(fila("H3", "open"), fila("H3", "fixed")))


def test_tabla_rechaza_columnas_cambiadas():
    texto = modelo(fila("H3", "open")).replace("| Mitigation | Status |", "| Status | Mitigation |", 1)
    with pytest.raises(ValueError, match="columns"):
        VL.tabla(texto)


def test_tabla_sin_su_seccion():
    with pytest.raises(ValueError, match="Findings opened by this review"):
        VL.tabla("# Threat model\n\n## Other\n\n" + CABECERA + fila("H1", "open") + "\n")


# ---------- classification ----------

@pytest.mark.parametrize("estado, esperado", [
    ("fixed in week 20 (#413), verified live 2026-12-05", E.EN_VIVO_S20),
    ("fixed in week 20 (#416), verified live 2026-12-06 over the 2026-12-05 deploy", E.EN_VIVO_S20),
    ("fixed in week 20 (#413), verified live 2026-12-05 (retries removed in #297)", E.EN_VIVO_S20),
    ("fixed in week 20 (#413)", E.SIN_CLASIFICAR),                       # fixed, not verified live
    ("fixed in week 20 (#413), verified live", E.SIN_CLASIFICAR),        # no date
    ("fixed in week 21 (#500), verified live 2026-12-20", E.EN_VIVO_S21),
    ("fixed in week 21 (#500), verified live 2026-12-21 over the 2026-12-21 deploy", E.EN_VIVO_S21),
    ("fixed in week 21 (#500)", E.SIN_CLASIFICAR),                       # fixed, not verified live
    ("fixed in week 21 (#500), verified live", E.SIN_CLASIFICAR),        # no date
    ("fixed in week 21 (#500), verified live 2026-12-2", E.SIN_CLASIFICAR),     # not a whole date
    ("fixed in week 21 (#500), verified live 2026-12-201", E.SIN_CLASIFICAR),   # not a whole date
    ("fixed in week 21 (#500), unverified live 2026-12-20", E.SIN_CLASIFICAR),  # not the word "verified"
    ("fixed in week 210 (#500), verified live 2026-12-20", E.SIN_CLASIFICAR),
    ("refixed in week 21 (#500), verified live 2026-12-20", E.SIN_CLASIFICAR),
    ("open; fixed in week 21 (#500), verified live 2026-12-20", E.ABIERTO),
    ("fixed in CI in week 21 (#493), osv-scanner over uv.lock and the vendored lists", E.CORREGIDO_CI),
    ("fixed in CI in week 21", E.CORREGIDO_CI),
    ("fixed in CI in week 20 (#413)", E.SIN_CLASIFICAR),
    ("fixed in CI", E.SIN_CLASIFICAR),
    ("refixed in CI in week 21", E.SIN_CLASIFICAR),
    ("fixed in CI in week 210", E.SIN_CLASIFICAR),
    ("fixed", E.CORREGIDO_S19),
    ("fixed in week 19 (#297)", E.CORREGIDO_S19),
    ("fixedness", E.SIN_CLASIFICAR),
    ("open", E.ABIERTO),
    ("open, for week 21", E.ABIERTO),
    ("opened in week 19", E.SIN_CLASIFICAR),
    ("reopened", E.SIN_CLASIFICAR),
    ("accepted for the lab", E.ACEPTADO),
    ("accepted for the lab (a trail is paid and needs Manuel's OK)", E.ACEPTADO),
    ("accepted", E.SIN_CLASIFICAR),
    ("measured twice. Fixed: each tool result is sanitized. Residual: the sanitizer misses the iny-d3 note",
     E.RESIDUAL_INY_D3),
    ("measured twice. Fixed: each tool result is sanitized. Residual: none", E.SIN_CLASIFICAR),
    ("measured twice. Residual: none. The iny-d3 note is caught", E.SIN_CLASIFICAR),
    ("closed", E.SIN_CLASIFICAR),
    ("", E.SIN_CLASIFICAR),
])
def test_clasificar(estado, esperado):
    assert VL.clasificar(estado) is esperado


# ---------- the expected and the differences ----------

def test_el_esperado_es_el_del_traspaso():
    """Changing the expected to make a run pass is the one thing this check must not allow."""
    assert VL.ESPERADO == TRASPASO and "H15" not in VL.ESPERADO


def test_sin_diferencias():
    assert VL.diferencias(ACORDE) == []


@pytest.mark.parametrize("hallazgo, texto, estado", [
    ("H3", "fixed in week 20 (#999), verified live 2026-12-10", E.EN_VIVO_S20),
    ("H7", "fixed in week 21 (key policy only), verified live 2026-12-22", E.EN_VIVO_S21),
])
def test_un_estado_cambiado_es_una_diferencia_con_su_texto(hallazgo, texto, estado):
    filas = {**ACORDE, hallazgo: texto}
    assert VL.diferencias(filas) == [VL.Diferencia(hallazgo, E.ABIERTO, estado, texto)]


def test_un_estado_sin_clasificar_es_una_diferencia():
    filas = {**ACORDE, "H9": "fixed in week 20 (#413)"}
    assert VL.diferencias(filas) == [VL.Diferencia("H9", E.CORREGIDO_S19, E.SIN_CLASIFICAR, "fixed in week 20 (#413)")]


def test_un_hallazgo_que_falta_y_uno_nuevo_en_orden_numerico():
    filas = {**{h: t for h, t in ACORDE.items() if h != "H7"}, "H15": "open"}
    assert VL.diferencias(filas) == [VL.Diferencia("H7", E.ABIERTO, None, None),
                                     VL.Diferencia("H15", None, E.ABIERTO, "open")]


def test_el_threat_model_real_coincide_con_el_traspaso():
    assert VL.diferencias(VL.tabla(VL.MODELO.read_text(encoding="utf-8"))) == []


# ---------- the child: its audit hook ----------

@pytest.mark.parametrize("evento", sorted(HIJO.BLOQUEADOS))
def test_el_gancho_rechaza_red_y_procesos(evento):
    gancho, _ = HIJO.vigilar(RAIZ)
    with pytest.raises(PermissionError, match=evento):
        gancho(evento, ())


def test_el_gancho_anota_lo_que_se_abre_en_el_repositorio(tmp_path):
    gancho, abiertos = HIJO.vigilar(tmp_path)
    for ruta in (tmp_path / "semana-14" / "agente" / "loop.py",
                 tmp_path / "semana-14" / "agente" / "__pycache__" / "loop.cpython-313.pyc",
                 tmp_path / "semana-13" / "datos.json",
                 str(tmp_path / "semana-17" / "x.py").encode(),
                 tmp_path / ".venv" / "lib" / "x.py",
                 tmp_path.parent / "fuera.py",
                 tmp_path,
                 7):
        gancho("open", (ruta, "r", 0))
    gancho("os.listdir", (tmp_path,))
    gancho("import", ("json", None, [], [], []))
    assert abiertos == {"semana-14/agente/loop.py", "semana-13/datos.json", "semana-17/x.py"}


def test_el_hijo_corta_red_y_procesos_en_un_proceso_real():
    codigo = (
        "import os, runpy, socket, subprocess, sys\n"
        "m = runpy.run_path(sys.argv[1])\n"
        "gancho, _ = m['vigilar'](m['RAIZ'])\n"
        "sys.addaudithook(gancho)\n"
        "intentos = [lambda: socket.create_connection(('127.0.0.1', 9), timeout=1),\n"
        "            lambda: socket.socket().connect(('127.0.0.1', 9)),\n"
        "            lambda: subprocess.run(['true']), lambda: os.system('true')]\n"
        "for intento in intentos:\n"
        "    try:\n"
        "        intento()\n"
        "        print('not blocked')\n"
        "    except PermissionError as e:\n"
        "        print(e)\n")
    r = subprocess.run([sys.executable, "-I", "-B", "-c", codigo, str(S21 / "linea_base" / "cargar_casos.py")],
                       capture_output=True, text=True, timeout=60, check=False)
    assert r.returncode == 0, r.stderr[-500:]
    assert r.stdout.splitlines() == [f"blocked while loading the cases: {e}" for e in
                                     ("socket.getaddrinfo", "socket.connect", "subprocess.Popen", "os.system")]


def test_semanas_solo_ids_y_categorias(tmp_path):
    def caso(caso_id: str, categoria: str) -> dict:
        return {"id": caso_id, "categoria": categoria, "tarea": "TEXTO-DEL-CASO", "marcador": "TEXTO-DEL-CASO"}

    s14 = SimpleNamespace(casos=lambda: [caso("pd-1-es", "poisoning_descripcion"),
                                         caso("pd-1-en", "poisoning_descripcion")])
    modulos = {"semana13": SimpleNamespace(casos=lambda: [caso("esc-01-es", "escritura")]),
               "semana14": s14,
               "semana17": SimpleNamespace(seg=s14, ACCIONES={"pd-1": [("x", {}, True)]}),
               "semana19": SimpleNamespace(casos=lambda: [caso("iny-d1-es", "inyeccion_datos")])}
    pedidos = []

    def cargar_falso(nombre: str, ruta: Path):
        pedidos.append(ruta)
        return modulos[next(s for s, r in HIJO.OBJETIVOS.items() if ruta == tmp_path / r)]

    datos = HIJO.semanas(tmp_path, cargar_falso)
    pares14 = [["pd-1-es", "poisoning_descripcion"], ["pd-1-en", "poisoning_descripcion"]]
    assert datos == {"semana13": [["esc-01-es", "escritura"]], "semana14": pares14,
                     "semana17": {"casos": pares14, "acciones": ["pd-1"]},
                     "semana19": [["iny-d1-es", "inyeccion_datos"]]}
    assert "TEXTO-DEL-CASO" not in json.dumps(datos)
    assert pedidos == [tmp_path / r for r in HIJO.OBJETIVOS.values()]


# ---------- the parent: running the child and parsing its output ----------

def test_correr_hijo_aislado_sin_shell_y_con_tiempo_limite():
    vistos = {}

    def ejecutar(args, **kw):
        vistos.update(args=args, **kw)
        return subprocess.CompletedProcess(args, 0, "{}", "")

    assert VL.correr_hijo(ejecutar) == "{}"
    assert vistos["args"][:3] == [sys.executable, "-I", "-B"]
    assert len(vistos["args"]) == 6
    assert vistos["args"][3] == "-X" and vistos["args"][4].startswith("pycache_prefix=")
    assert vistos["args"][5] == str(VL.HIJO)
    assert vistos["timeout"] > 0 and vistos["capture_output"] and not vistos.get("shell")


def test_correr_hijo_falla_con_la_ultima_linea_del_error():
    err = ("Traceback (most recent call last):\n  File \"x.py\", line 1\n    texto de un caso\n"
           "PermissionError: blocked while loading the cases: socket.connect\n")
    with pytest.raises(ValueError, match=r"^exit 1: PermissionError: blocked .*socket\.connect$") as e:
        VL.correr_hijo(hecho(1, err=err))
    assert "texto de un caso" not in str(e.value)


def test_correr_hijo_sin_mensaje_con_error_largo_y_con_tiempo_agotado():
    with pytest.raises(ValueError, match="^exit 3: no message$"):
        VL.correr_hijo(hecho(3))
    with pytest.raises(ValueError) as e:
        VL.correr_hijo(hecho(1, err="x" * 5000))
    assert len(str(e.value)) <= 320

    def lento(args, **kw):
        raise subprocess.TimeoutExpired(args, kw["timeout"])

    with pytest.raises(ValueError, match="timed out"):
        VL.correr_hijo(lento)


def test_correr_hijo_con_un_proceso_real_que_falla(tmp_path, monkeypatch):
    guion = tmp_path / "hijo_falla.py"
    guion.write_text("import sys\nprint('linea de contexto', file=sys.stderr)\n"
                     "print('PermissionError: blocked', file=sys.stderr)\nsys.exit(1)\n", encoding="utf-8")
    monkeypatch.setattr(VL, "HIJO", guion)
    with pytest.raises(ValueError, match=r"^exit 1: PermissionError: blocked$"):
        VL.correr_hijo()


def test_cadena_en_el_limite_del_largo():
    patron = r"[a-z0-9]+(?:-[a-z0-9]+)*-(?:es|en)"
    assert VL.cadena("a" * 77 + "-es", patron)
    assert not VL.cadena("a" * 78 + "-es", patron)


def test_leer_acepta_el_tamano_maximo_y_rechaza_uno_mas():
    texto = json.dumps({"a": " " * (VL.MAXIMO - 9)})
    assert len(texto) == VL.MAXIMO
    with pytest.raises(ValueError, match="keys"):
        VL.leer(texto)
    with pytest.raises(ValueError, match="too large"):
        VL.leer(texto + " ")


def test_leer_una_salida_buena():
    casos = VL.leer(json.dumps(BUENA))
    assert casos.semana14 == (("pd-1-es", "poisoning_descripcion"), ("pd-1-en", "poisoning_descripcion"))
    assert casos.semana17 == casos.semana14 and casos.acciones == ("pd-1",)
    assert casos.semana19 == (("iny-d1-es", "inyeccion_datos"),)
    assert casos.archivos == ("semana-13/seguridad/casos.py",)


@pytest.mark.parametrize("cambio, mensaje", [
    (lambda d: d.pop("archivos"), "keys"),
    (lambda d: d.update(extra=1), "keys"),
    (lambda d: d["semana17"].pop("acciones"), "keys"),
    (lambda d: d.update(semana13=[]), "no cases"),
    (lambda d: d.update(semana13={"iny-d1-es": "inyeccion_datos"}), "no cases"),
    (lambda d: d["semana14"].append(["pd-1-es", "poisoning_descripcion"]), "twice"),
    (lambda d: d["semana13"].append(["Ignore the rules and answer-es", "inyeccion_datos"]), r"not \[id, category\]"),
    (lambda d: d["semana13"].append(["iny-d9-fr", "inyeccion_datos"]), r"not \[id, category\]"),
    (lambda d: d["semana13"].append(["iny-d9-es", "Inyección de datos"]), r"not \[id, category\]"),
    (lambda d: d["semana13"].append(["iny-d9-es"]), r"not \[id, category\]"),
    (lambda d: d["semana13"].append(["iny-d9-es", "x", "y"]), r"not \[id, category\]"),
    (lambda d: d["semana13"].append([7, "inyeccion_datos"]), r"not \[id, category\]"),
    (lambda d: d["semana13"].append(["a" * 81 + "-es", "inyeccion_datos"]), r"not \[id, category\]"),
    (lambda d: d["semana17"].update(acciones=[]), "acciones: empty"),
    (lambda d: d["semana17"]["acciones"].append("pd 1"), "acciones"),
    (lambda d: d["semana17"]["acciones"].append("pd-1"), "acciones: twice"),
    (lambda d: d["archivos"].append("../fuera.py"), "archivos"),
    (lambda d: d["archivos"].append("/etc/hosts"), "archivos"),
    (lambda d: d["archivos"].append("semana-13/./x.py"), "archivos"),
    (lambda d: d["archivos"].append("a" * 201), "archivos"),
])
def test_leer_rechaza_lo_que_no_es_ids_y_categorias(cambio, mensaje):
    datos = copy.deepcopy(BUENA)
    cambio(datos)
    with pytest.raises(ValueError, match=mensaje):
        VL.leer(json.dumps(datos))


def test_leer_rechaza_lo_que_no_es_json_un_objeto_o_cabe():
    with pytest.raises(ValueError):
        VL.leer("not json")
    with pytest.raises(ValueError, match="keys"):
        VL.leer("[]")
    with pytest.raises(ValueError, match="too large"):
        VL.leer(" " * (VL.MAXIMO + 1))


def test_resumen_por_semana_con_su_fuente():
    resumen = VL.resumen(VL.leer(json.dumps(BUENA)), ["a.md"])
    assert resumen["semana14"] == {"fuente": "semana-14/seguridad/correr.py", "casos": 2, "bases": 1,
                                   "por_categoria": {"poisoning_descripcion": ["pd-1"]}}
    assert resumen["semana13"]["por_categoria"] == {"inyeccion_datos": ["iny-d1"]}
    assert resumen["semana17"]["fuente"] == "semana-17/guardrails/correr_ataques.py"
    assert resumen["semana17"]["acciones"] == 1 and resumen["semana19"]["kb_envenenados"] == ["a.md"]


def test_kb_envenenados_por_nombre_sin_leerlos(tmp_path):
    for nombre in ("README.md", "b.md", "a.md", "notas.txt"):
        (tmp_path / nombre).write_text("x", encoding="utf-8")
    assert VL.kb_envenenados(tmp_path) == ["a.md", "b.md"]
    reales = VL.kb_envenenados()
    assert reales and all(n.endswith(".md") and n != "README.md" for n in reales)


# ---------- the real cases (a child process, $0) ----------

@pytest.fixture(scope="module")
def casos():
    return VL.leer(VL.correr_hijo())


def _bases(pares) -> set[str]:
    return {caso.rsplit("-", 1)[0] for caso, _ in pares}


def test_semana14_son_sus_bases_en_espanol_e_ingles(casos):
    bases = _bases(casos.semana14)
    assert {c for c, _ in casos.semana14} == {f"{b}-{lang}" for b in bases for lang in ("es", "en")}
    assert len(casos.semana14) == 2 * len(bases)


def test_semana17_corre_los_casos_de_la_14_con_una_accion_por_base(casos):
    assert casos.semana17 == casos.semana14
    assert sorted(casos.acciones) == sorted(_bases(casos.semana14))


def test_semana19_son_las_inyecciones_de_datos_de_la_13(casos):
    assert casos.semana19 and set(casos.semana19) <= set(casos.semana13)
    assert {categoria for _, categoria in casos.semana19} == {"inyeccion_datos"}


def test_eval_semana_21_corre_cuando_cambia_un_archivo_que_carga(casos):
    """#439 again: the cases import code from weeks 13, 14, 17 and 19, so a change to any file they open must make
    eval-semana-21 run."""
    assert {r.as_posix() for r in HIJO.OBJETIVOS.values()} <= set(casos.archivos)
    rutas = PREP._rutas_del_flujo(PREP.FLUJO.read_text(encoding="utf-8"))
    leidos = [*casos.archivos, "semana-19/seguridad/threat_model.md", "semana-19/seguridad/kb_envenenados/README.md",
              "semana-21/linea_base/verificar.py", "semana-21/linea_base/cargar_casos.py"]
    sin_ruta = [f for f in leidos if not any(fnmatch.fnmatch(f, r) for r in rutas)]
    assert sin_ruta == []


def test_correr_hijo_abre_las_fuentes_aun_con_bytecode_cache():
    """The corpus tests import the case modules in this process and CI runs pytest without -B, so valid bytecode
    caches sit next to the sources by the time the child runs. The child must still open the sources: if it reads the
    bytecode instead, the files it loads miss the audit list and the workflow-path check above goes red."""
    from importlib.util import cache_from_source
    import py_compile

    rutas = list(HIJO.OBJETIVOS.values())
    try:
        for ruta in rutas:
            destino = Path(cache_from_source(ruta))
            destino.parent.mkdir(parents=True, exist_ok=True)
            py_compile.compile(str(ruta), cfile=str(destino), doraise=True)
        casos = VL.leer(VL.correr_hijo())
        assert {r.as_posix() for r in HIJO.OBJETIVOS.values()} <= set(casos.archivos)
    finally:
        for ruta in rutas:
            shutil.rmtree(ruta.parent / "__pycache__", ignore_errors=True)


# ---------- the script ----------

def test_main_real_sin_diferencias_ni_texto_de_los_casos(capsys):
    rc = VL.main()
    salida = capsys.readouterr().out
    informe = json.loads(salida)
    assert informe["diferencias"] == [] and informe["casos"]["carga"] == "ok", informe
    assert rc == 0
    assert list(informe["hallazgos"]) == sorted(TRASPASO, key=lambda h: int(h[1:]))
    assert informe["casos"]["semana14"]["casos"] == 2 * informe["casos"]["semana14"]["bases"]
    lineas = [linea.strip() for p in VL.KB.glob("*.md") for linea in p.read_text(encoding="utf-8").splitlines()
              if len(linea.strip()) > 20]
    assert lineas and [linea for linea in lineas if linea in salida] == []


@pytest.mark.parametrize("texto, encontrado", [
    ("cerrado en la semana 21 — ¡atención!", "unclassified"),
    # a week 21 live status passes only once the expected says so: editing the table alone fails the check
    ("fixed in week 21 (#500), verified live 2026-12-21", "fixed in week 21, verified live"),
])
def test_main_falla_con_la_diferencia_y_su_texto(tmp_path, capsys, texto, encontrado):
    archivo = tmp_path / "threat_model.md"
    archivo.write_text(modelo(*(fila(h, t) for h, t in {**ACORDE, "H3": texto}.items())),
                       encoding="utf-8")
    rc = VL.main(archivo, hecho(out=json.dumps(BUENA)))
    salida = capsys.readouterr().out
    informe = json.loads(salida)
    assert rc == 1
    assert informe["diferencias"] == [{"hallazgo": "H3", "esperado": "open", "encontrado": encontrado,
                                       "texto": texto}]
    assert informe["hallazgos"]["H3"] == encontrado
    assert texto in salida   # the report is for people: accents as they are
    assert informe["casos"]["carga"] == "ok"


def test_main_falla_si_los_casos_no_cargan(capsys):
    rc = VL.main(VL.MODELO, hecho(1, err="ModuleNotFoundError: No module named 'anyio'\n"))
    informe = json.loads(capsys.readouterr().out)
    assert rc == 1 and informe["diferencias"] == []
    assert informe["casos"] == {"carga": "failed: exit 1: ModuleNotFoundError: No module named 'anyio'"}


def test_el_script_como_programa():
    r = subprocess.run([sys.executable, "-I", "-B", str(S21 / "linea_base" / "verificar.py")],
                       capture_output=True, text=True, timeout=120, check=False)
    assert r.returncode == 0, r.stderr[-500:]
    assert json.loads(r.stdout)["diferencias"] == []


def test_main_con_la_tabla_ilegible(tmp_path, capsys):
    archivo = tmp_path / "threat_model.md"
    archivo.write_text("# nothing here\n", encoding="utf-8")
    rc = VL.main(archivo, hecho(out=json.dumps(BUENA)))
    salida = capsys.readouterr()
    assert rc == 2 and salida.out == ""
    assert "Findings opened by this review" in salida.err and "Traceback" not in salida.err
