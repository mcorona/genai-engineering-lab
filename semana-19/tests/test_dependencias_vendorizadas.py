"""Week 21, activity 7 (H8): the vendored packages are listed per vendor directory, so osv-scanner can check them."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
# In a mutation worker the test runs from a symlink overlay under target/: resolve the real checkout for its git
# index, while loading the worker's (possibly mutated) module from RAIZ.
REPO_REAL = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=RAIZ, text=True).strip())
_spec = importlib.util.spec_from_file_location(
    "dependencias_vendorizadas", RAIZ / "semana-19" / "seguridad" / "dependencias_vendorizadas.py")
DV = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(DV)


def _paquete(vendor: Path, carpeta: str, metadata: str, *, rastrear: bool = True) -> None:
    (vendor / carpeta).mkdir(parents=True)
    (vendor / carpeta / "METADATA").write_text(metadata, encoding="utf-8")
    raiz = next(p for p in vendor.parents if (p / ".git").exists()) if rastrear else None
    if raiz is not None:
        subprocess.run(["git", "-C", str(raiz), "add", "--", str(vendor / carpeta / "METADATA")], check=True)


@pytest.fixture
def repo(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    return tmp_path


def test_lista_los_dos_vendor_del_repo_con_sus_versiones():
    listas = DV.listar(REPO_REAL)
    assert set(listas) == {"semana-19/guardrail/vendor", "semana-19/infra/loader/vendor"}
    assert "botocore==1.43.122" in listas["semana-19/guardrail/vendor"]
    assert any(linea.startswith("pg8000==") for linea in listas["semana-19/infra/loader/vendor"])
    for lineas in listas.values():
        assert lineas == sorted(lineas)


def test_dos_versiones_de_un_paquete_quedan_en_listas_distintas(repo):
    _paquete(repo / "a" / "vendor", "six-1.0.dist-info", "Name: six\nVersion: 1.0\n")
    _paquete(repo / "b" / "vendor", "six-2.0.dist-info", "Name: six\nVersion: 2.0\n")
    assert DV.listar(repo) == {"a/vendor": ["six==1.0"], "b/vendor": ["six==2.0"]}


@pytest.mark.parametrize("metadata", ["Name: six\n", "Version: 1.0\n", ""])
def test_un_metadata_sin_nombre_o_version_se_rechaza(repo, metadata):
    _paquete(repo / "x" / "vendor", "six-1.0.dist-info", metadata)
    with pytest.raises(ValueError, match="six-1.0.dist-info"):
        DV.listar(repo)


@pytest.mark.parametrize("metadata", ["Name: six\nVersion: 1.0\nVersion: 2.0\n",
                                      "Name: six\nName: other\nVersion: 1.0\n",
                                      "Name: six\nVersion: 1.0\n --extra-index-url example.invalid\n",
                                      "Name: six\nVersion: 1.0; python_version < '2'\n",
                                      "Name: six\nVersion: 1.1\n", "Name: other\nVersion: 1.0\n"])
def test_rechaza_un_pin_ambiguo_o_distinto_de_la_carpeta(repo, metadata):
    _paquete(repo / "vendor", "six-1.0.dist-info", metadata)
    with pytest.raises(ValueError):
        DV.listar(repo)


@pytest.mark.parametrize("metadata, carpeta", [
    ("Name: bad name\nVersion: 1.0\n", "bad name-1.0.dist-info"),
    ("Name: six\nVersion: 1.0 bad\n", "six-1.0 bad.dist-info"),
])
def test_rechaza_nombre_o_version_con_caracteres_invalidos(repo, metadata, carpeta):
    _paquete(repo / "vendor", carpeta, metadata)
    with pytest.raises(ValueError, match="invalid pin"):
        DV.listar(repo)


def test_rechaza_metadata_ausente_o_enlazado(repo):
    dist = repo / "vendor" / "six-1.0.dist-info"
    dist.mkdir(parents=True)
    (dist / "WHEEL").touch()
    subprocess.run(["git", "-C", str(repo), "add", "vendor"], check=True)
    with pytest.raises(ValueError):
        DV.listar(repo)
    (repo / "otro").write_text("Name: six\nVersion: 1.0\n", encoding="utf-8")
    (dist / "METADATA").symlink_to(repo / "otro")
    subprocess.run(["git", "-C", str(repo), "add", "vendor"], check=True)
    with pytest.raises(ValueError):
        DV.listar(repo)


def test_no_escribe_en_un_destino_existente(repo, tmp_path):
    _paquete(repo / "vendor", "six-1.0.dist-info", "Name: six\nVersion: 1.0\n")
    destino = tmp_path / "out"
    destino.mkdir()
    with pytest.raises(FileExistsError):
        DV.main(["--root", str(repo), "--output", str(destino)])


def test_el_cuerpo_del_metadata_no_cuenta_como_cabecera(repo):
    _paquete(repo / "x" / "vendor", "six-1.0.dist-info",
             "Name: six\nVersion: 1.0\n\nVersion: 9.9 in the long description\n")
    assert DV.listar(repo) == {"x/vendor": ["six==1.0"]}


def test_solo_cuenta_lo_rastreado_bajo_una_carpeta_vendor(repo):
    _paquete(repo / "lib", "six-1.0.dist-info", "Name: six\nVersion: 1.0\n")
    _paquete(repo / "cdk.out" / "asset.1" / "vendor", "six-1.0.dist-info", "Name: six\nVersion: 1.0\n", rastrear=False)
    assert DV.listar(repo) == {}


def test_fuera_de_un_repositorio_falla_en_vez_de_listar_nada(tmp_path):
    with pytest.raises(subprocess.CalledProcessError):
        DV.listar(tmp_path)


def test_la_ruta_de_una_lista_no_puede_inyectar_otra_linea(repo):
    _paquete(repo / "uno\ndos" / "vendor", "six-1.0.dist-info", "Name: six\nVersion: 1.0\n")
    with pytest.raises(ValueError, match="vendor path"):
        DV.listar(repo)


def test_solo_se_escribe_la_lista_en_el_directorio_nuevo(repo, capsys):
    _paquete(repo / "a" / "vendor", "six-1.0.dist-info", "Name: six\nVersion: 1.0\n")
    salida = repo / "salida"
    assert DV.main(["--raiz", str(repo), "--salida", str(salida)]) == 0
    lista = salida / "a/vendor/requirements.txt"
    assert lista.read_text(encoding="utf-8") == "six==1.0\n"
    assert capsys.readouterr().out == f"{lista}\n"


def test_la_raiz_debe_existir(tmp_path):
    with pytest.raises(FileNotFoundError):
        DV.listar(tmp_path / "ausente")


def test_la_salida_es_obligatoria_y_la_ayuda_explica_el_inventario(repo, capsys):
    with pytest.raises(SystemExit) as error:
        DV.main(["--root", str(repo)])
    assert error.value.code == 2
    with pytest.raises(SystemExit) as ayuda:
        DV.main(["--help"])
    assert ayuda.value.code == 0
    assert "tracked distributions" in capsys.readouterr().out


def test_la_cli_escribe_un_requirements_por_carpeta(tmp_path):
    salida = tmp_path / "listas"
    r = subprocess.run([sys.executable, "-B", "-I", str(RAIZ / "semana-19" / "seguridad" / "dependencias_vendorizadas.py"),
                        "--salida", str(salida), "--raiz", str(REPO_REAL)], capture_output=True, text=True, cwd=RAIZ,
                       check=False)
    assert r.returncode == 0, r.stderr
    escritos = sorted(p.relative_to(salida).as_posix() for p in salida.rglob("requirements.txt"))
    assert escritos == ["semana-19/guardrail/vendor/requirements.txt", "semana-19/infra/loader/vendor/requirements.txt"]
    assert "botocore==1.43.122\n" in (salida / escritos[0]).read_text(encoding="utf-8")
    assert r.stdout.split() == [str(salida / e) for e in escritos]
