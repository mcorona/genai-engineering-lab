"""Week 22, activities 5 and 6: the four container images, checked without building them ($0, no Docker).

Each `semana-22/<service>/Dockerfile` starts from a base pinned by digest, installs its packages by hash from uv.lock, does not
run as root and copies only the files its allow list names; and those files are enough: the entry point is imported from a
folder that holds them and nothing else, the way the image does.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
S22 = RAIZ / "semana-22"
SERVICIOS = ("api", "cargador", "herramientas", "worker")
GRUPOS = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))["dependency-groups"]
LOCK = {p["name"]: p for p in tomllib.loads((RAIZ / "uv.lock").read_text(encoding="utf-8"))["package"]}


def _docker(servicio: str) -> str:
    return (S22 / servicio / "Dockerfile").read_text(encoding="utf-8")


def _copiados(servicio: str) -> list[tuple[str, str]]:
    """(source, destination folder) of every file a COPY names, but the requirements, which go to the image's root."""
    ordenes = re.findall(r"^COPY (.+)$", _docker(servicio).replace("\\\n", " "), re.M)
    return [(pieza, orden.split()[-1]) for orden in ordenes for pieza in orden.split()[:-1]]


def test_hay_una_imagen_por_servicio_y_ninguna_mas():
    assert tuple(sorted(p.parent.name for p in S22.glob("*/Dockerfile"))) == SERVICIOS


@pytest.mark.parametrize("servicio", SERVICIOS)
def test_la_imagen_fija_su_base_y_sus_paquetes_por_hash_y_no_corre_como_root(servicio):
    docker = _docker(servicio)
    assert re.search(r"^FROM python:3\.13\.\d+-slim-\w+@sha256:[0-9a-f]{64}$", docker, re.M)
    assert docker.count("\nFROM ") == 1 and "ADD " not in docker
    assert "--require-hashes" in docker and "--only-binary=:all:" in docker
    assert re.search(r"^USER \d+$", docker, re.M) and not re.search(r"^USER 0$", docker, re.M)
    assert re.search(rf'^ENTRYPOINT \["python", "semana-22/{servicio}/principal.py"\]$', docker, re.M)


def test_todas_las_imagenes_salen_de_la_misma_base():
    assert len({re.search(r"^FROM (\S+)$", _docker(s), re.M)[1] for s in SERVICIOS}) == 1


@pytest.mark.parametrize("servicio", SERVICIOS)
def test_solo_entra_a_la_imagen_lo_que_su_lista_nombra(servicio):
    lineas = (S22 / servicio / "Dockerfile.dockerignore").read_text(encoding="utf-8").splitlines()
    reglas = [x for x in lineas if x and not x.startswith("#")]
    assert reglas[0] == "*" and all(x.startswith("!") and "*" not in x for x in reglas[1:])
    copiados = [origen for origen, _ in _copiados(servicio)]
    assert sorted(copiados) == sorted(x[1:] for x in reglas[1:]) and len(set(copiados)) == len(copiados)
    assert all((RAIZ / ruta).is_file() for ruta in copiados)
    for origen, destino in _copiados(servicio):
        if not origen.endswith("requirements.txt"):
            assert destino == origen.rsplit("/", 1)[0] + "/", origen          # every file keeps its repository path


def _en_la_imagen(servicio: str, carpeta: Path, codigo: str) -> subprocess.CompletedProcess:
    """`codigo` in a folder that holds only what the image copies; `modulo` is the entry point's namespace."""
    for origen, _ in _copiados(servicio):
        (carpeta / origen).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(RAIZ / origen, carpeta / origen)
    arranque = "import runpy, sys; modulo = runpy.run_path(sys.argv[1], run_name='importado'); "
    return subprocess.run([sys.executable, "-B", "-P", "-c", arranque + codigo, f"semana-22/{servicio}/principal.py"],
                          cwd=carpeta, env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True, timeout=60, check=False)


@pytest.mark.parametrize("servicio", SERVICIOS)
def test_lo_que_la_imagen_copia_basta_para_arrancar(servicio, tmp_path):
    r = _en_la_imagen(servicio, tmp_path, "")
    assert r.returncode == 0, r.stderr[-1500:]


def test_lo_que_la_imagen_del_cargador_copia_basta_para_sus_modos(tmp_path):
    """The two modes load their modules and data when they run, so starting the image does not show that they are there."""
    r = _en_la_imagen("cargador", tmp_path, "import json; print(len(modulo['_envenenamiento']().OBJETOS_CON_FIXTURE), "
                      "len(modulo['_loader']()._valida_filas(json.loads(modulo['FILAS_N12'].read_text('utf-8')))))")
    assert r.returncode == 0, r.stderr[-1500:]
    assert r.stdout.split() == ["9", "2"]


@pytest.mark.parametrize("servicio", SERVICIOS)
def test_los_paquetes_de_la_imagen_son_los_del_lock(servicio):
    """requirements.txt is `uv export` of the service's group: same versions and hashes as uv.lock."""
    grupo = GRUPOS[f"semana22-{servicio}"]
    assert set(grupo) <= set(GRUPOS["semana22"])
    texto = (S22 / servicio / "requirements.txt").read_text(encoding="utf-8")
    bloques = {b.split("==", 1)[0]: b for b in re.split(r"^(?=[a-z])", texto, flags=re.M) if not b.startswith("#")}
    pines = {nombre: re.match(r"[^=]+==([^\s;\\]+)", bloque)[1] for nombre, bloque in bloques.items()}
    assert {re.split(r"[\[=]", p)[0] for p in grupo} <= set(pines) and "boto3" not in pines
    for nombre, version in pines.items():
        assert LOCK[nombre]["version"] == version, nombre
        conocidos = {a["hash"] for a in [*LOCK[nombre].get("wheels", []), LOCK[nombre].get("sdist", {"hash": ""})]}
        usados = set(re.findall(r"--hash=(sha256:[0-9a-f]{64})", bloques[nombre]))
        assert usados and usados <= conocidos, nombre
