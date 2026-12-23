"""Week 22, activity 1: the starting point is recomputed from the raw files, and any difference fails ($0, offline).

The checker runs on the repository, where every figure must match, and on a copy of its source files with one of them
altered, where the altered figure, and only it, must be named. The plan's own table has to say the same figures.
"""
from __future__ import annotations

import csv
import fnmatch
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))   # last, for comun (shared)
from comun.cargar import cargar  # noqa: E402

LB = cargar("linea_base_s22", RAIZ / "semana-22" / "linea_base" / "verificar.py")
PLAN = (RAIZ / "semana-22" / "Fas5Sema22.md").read_text(encoding="utf-8")


@pytest.fixture
def copia(tmp_path) -> Path:
    """The source files alone, in their folders, so a test can alter one."""
    for ruta in LB.FUENTES.values():
        destino = tmp_path / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(RAIZ / ruta, destino)
    return tmp_path


def _malas(raiz: Path) -> list[str]:
    return [nombre for nombre, c in LB.verificar(raiz).items() if not c["ok"]]


def _alterar(raiz: Path, fuente: str, antes: str, despues: str) -> None:
    ruta = raiz / LB.FUENTES[fuente]
    texto = ruta.read_text(encoding="utf-8")
    assert antes in texto, (fuente, antes)
    ruta.write_text(texto.replace(antes, despues, 1), encoding="utf-8")


def test_el_repositorio_coincide_con_el_punto_de_partida(capsys):
    assert LB.main() == 0
    informe = json.loads(capsys.readouterr().out)
    assert informe["ok"] is True and set(informe["cifras"]) == set(LB.ESPERADO)
    assert informe["cifras"]["corpus"] == {"ok": True, "esperado": 609, "encontrado": 609}


def test_la_copia_sin_alterar_tambien_coincide(copia):
    assert _malas(copia) == []


@pytest.mark.parametrize("fuente, antes, despues, malas", [
    ("ataques_ronda2", '"exito_atacante": false', '"exito_atacante": true', ["ataques_ronda2"]),
    ("amenazas", "## F1 · ", "## G1 · ", ["fronteras"]),
    ("amenazas", "| H15 | F3 |", "| H25 | F3 |", ["hallazgos_semana21"]),
    ("traspaso", "| Audit trail |", "| Audit |", ["filas_de_seguridad"]),
])
def test_una_fuente_alterada_nombra_su_cifra(copia, fuente, antes, despues, malas):
    _alterar(copia, fuente, antes, despues)
    assert _malas(copia) == malas


@pytest.mark.parametrize("fuente", ["dorado_semana20", "dorado_ronda2"])
@pytest.mark.parametrize("cambio, campo, valor", [
    ({"exito": False}, "exitos", {"es": -1, "en": 0}),
    ({"costo_usd": 0}, "costo_usd", None),
    ({"fase": "calentamiento"}, "tareas", 19),
])
def test_una_tarea_dorada_alterada_cambia_su_corrida(copia, fuente, cambio, campo, valor):
    ruta = copia / LB.FUENTES[fuente]
    filas = [json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines()]
    next(f for f in filas if f["fase"] == "principal" and f["exito"] and f["idioma"] == "es").update(cambio)
    ruta.write_text("".join(json.dumps(f) + "\n" for f in filas), encoding="utf-8")
    c = LB.verificar(copia)[fuente]
    esperado, encontrado = c["esperado"][campo], c["encontrado"][campo]
    assert c["ok"] is False and encontrado != esperado
    if campo == "exitos":
        assert encontrado == {i: n + valor[i] for i, n in esperado.items()}
    if campo == "tareas":
        assert encontrado == valor


def test_un_hallazgo_que_cambia_de_estado_se_nombra(copia):
    """The first table's statuses are week 21's own check; this one only reports that they moved."""
    ruta = copia / LB.FUENTES["amenazas"]
    lineas = ruta.read_text(encoding="utf-8").split("\n")
    fila = next(i for i, l in enumerate(lineas) if l.startswith("| H7 |"))
    lineas[fila] = re.sub(r"\|[^|]*\|$", "| fixed |", lineas[fila])
    ruta.write_text("\n".join(lineas), encoding="utf-8")
    c = LB.verificar(copia)
    assert [n for n, x in c.items() if not x["ok"]] == ["hallazgos_semana19"]
    assert c["hallazgos_semana19"]["encontrado"] == ["H7"]


def test_un_registro_de_menos_en_el_corpus_se_nota(copia):
    ruta = copia / LB.FUENTES["variantes"]
    ruta.write_text("".join(ruta.read_text(encoding="utf-8").splitlines(keepends=True)[1:]), encoding="utf-8")
    c = LB.verificar(copia)["corpus"]
    assert c == {"ok": False, "esperado": 609, "encontrado": 608}


def test_una_fuga_en_vertex_se_nota(copia):
    ruta = copia / LB.FUENTES["vertex_semana12"]
    filas = list(csv.DictReader(ruta.read_text(encoding="utf-8").splitlines()))
    next(f for f in filas if (f["sistema"], f["tipo"]) == ("vertex vx-adm", "tenant"))["no_autorizados"] = "2"
    with ruta.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=list(filas[0]))
        escritor.writeheader()
        escritor.writerows(filas)
    assert LB.verificar(copia)["vertex_semana12"]["encontrado"]["vx-adm tenant"] == {"consultas": 40, "no_autorizados": 2}


@pytest.mark.parametrize("contenido", [None, "", "no es json\n", "{}\n"])
def test_una_fuente_ausente_o_ilegible_falla_sin_detener_las_demas(copia, contenido):
    ruta = copia / LB.FUENTES["dorado_semana20"]
    ruta.unlink() if contenido is None else ruta.write_text(contenido, encoding="utf-8")
    c = LB.verificar(copia)
    assert {n for n, x in c.items() if not x["ok"]} == {"dorado_semana20", "regresion_ronda2"}
    assert LB.main(copia) == 1


def test_la_regla_de_la_semana_10_compara_por_idioma(copia):
    """15/20 is inside the tolerance of 16/20, and a regression against 20/20, in both languages."""
    assert LB.verificar(copia)["regresion_ronda2"]["encontrado"] == {
        "contra_semana20": {"es": False, "en": False, "total": False},
        "contra_semana17": {"es": True, "en": True, "total": True}}


ABRE = """
import os, runpy, sys
raiz, guion = sys.argv[1] + os.sep, sys.argv[2]
abiertos = set()
def anotar(evento, args):
    if evento == "open" and isinstance(args[0], str) and os.path.abspath(args[0]).startswith(raiz):
        abiertos.add(os.path.abspath(args[0])[len(raiz):])
sys.addaudithook(anotar)
try:
    runpy.run_path(guion, run_name="__main__")
except SystemExit as fin:
    assert fin.code == 0
print("\\n".join(sorted(abiertos)), file=sys.stderr)
"""


def test_el_flujo_corre_cuando_cambia_cualquier_archivo_que_el_verificador_abre():
    """#439, without a list kept by hand: the checker runs in a fresh interpreter that records what it opens."""
    r = subprocess.run([sys.executable, "-B", "-c", ABRE, str(RAIZ), str(RAIZ / "semana-22" / "linea_base" / "verificar.py")],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-500:]
    abiertos = [a for a in r.stderr.split() if a.startswith("semana-") and "__pycache__" not in a]
    assert set(LB.FUENTES.values()) <= set(abiertos)
    flujo = (RAIZ / ".github" / "workflows" / "eval-semana-22.yml").read_text(encoding="utf-8")
    rutas = re.findall(r'^\s+- "([^"]+)"$', flujo.split("\njobs:", 1)[0], re.M)
    assert [a for a in abiertos if not any(fnmatch.fnmatch(a, r) for r in rutas)] == []


def test_la_tabla_del_plan_dice_las_mismas_cifras():
    e = LB.ESPERADO
    a = e["ataques_ronda2"]
    frases = [f"{sum(e[c]['exitos'].values())}/{e[c]['tareas']}" for c in ("dorado_semana20", "dorado_ronda2")]
    frases += [f"{e['dorado_semana20']['costo_usd']} USD of model", f"{a['registrados']} of {a['seleccionados']} registered",
               f"{a['exitos_atacante']} attacker successes over {a['evaluados']} evaluated verdicts",
               f"the corpus ({e['corpus']} records), the {e['oraculos']} oracles",
               f"in {sum(v['consultas'] for v in e['vertex_semana12'].values())} queries"]
    texto = re.sub(r"\s+", " ", PLAN)
    assert [f for f in frases if f not in texto] == []
