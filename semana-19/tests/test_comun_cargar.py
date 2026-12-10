"""comun/cargar.py: the one loader (cargar: load) that week 19 and 20 scripts use to reuse another file of the
repository by its path. No AWS."""
from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

S19 = Path(__file__).resolve().parents[1]
RAIZ = S19.parent
sys.path.insert(0, str(S19))

from comun.cargar import cargar, cargar_una_vez  # noqa: E402

ESTADISTICA = RAIZ / "semana-03" / "estadistica.py"
MARCA = S19 / "tests" / "marca_sys_modules.py"   # records, as it runs, whether its name is already in sys.modules
REFUSED = "not a Python file of this repository"


@pytest.fixture
def nombre(monkeypatch):
    """A module name no other test uses; whatever a test leaves under it in sys.modules is removed afterwards."""
    n = "comun_cargar_prueba"
    monkeypatch.delitem(sys.modules, n, raising=False)
    yield n
    sys.modules.pop(n, None)


def test_cargar_runs_a_file_of_the_repository_under_the_name_given(nombre):
    m = cargar(nombre, ESTADISTICA)
    assert m.__name__ == nombre
    assert m.__file__ == str(ESTADISTICA)
    assert m.wilson(8, 10) == pytest.approx((0.490157, 0.943319), abs=1e-6)   # week 3's Wilson interval


def test_cargar_leaves_sys_modules_alone_and_runs_the_file_again_on_each_call(nombre):
    a = cargar(nombre, MARCA)
    b = cargar(nombre, MARCA)
    assert a is not b
    assert a.EN_SYS_MODULES is False
    assert nombre not in sys.modules


def test_registrar_puts_a_new_module_in_sys_modules_before_its_code_runs(nombre):
    a = cargar(nombre, MARCA, registrar=True)
    assert a.EN_SYS_MODULES is True
    assert sys.modules[nombre] is a
    b = cargar(nombre, MARCA, registrar=True)
    assert b is not a
    assert sys.modules[nombre] is b


def test_cargar_una_vez_loads_and_registers_the_first_time_and_reuses_it_after(nombre):
    a = cargar_una_vez(nombre, MARCA)
    assert a.EN_SYS_MODULES is True
    assert sys.modules[nombre] is a
    assert cargar_una_vez(nombre, MARCA) is a


def test_cargar_una_vez_returns_what_sys_modules_holds_without_running_the_file(nombre, monkeypatch):
    ya = types.ModuleType(nombre)
    monkeypatch.setitem(sys.modules, nombre, ya)
    assert cargar_una_vez(nombre, MARCA) is ya
    assert not hasattr(ya, "EN_SYS_MODULES")


# ---------------------------------------------------------------- negative security tests: loading runs code

def _cargas():
    return [lambda n, r: cargar(n, r), lambda n, r: cargar(n, r, registrar=True), cargar_una_vez]


def _fuera_del_repositorio(tmp_path: Path) -> tuple[Path, Path]:
    """A Python file outside the repository that leaves a mark if it ever runs."""
    huella = tmp_path / "ran"
    fuera = tmp_path / "fuera.py"
    fuera.write_text(f"open({str(huella)!r}, 'w').close()\n", encoding="utf-8")
    return fuera, huella


@pytest.mark.parametrize("carga", _cargas(), ids=["cargar", "registrar", "cargar_una_vez"])
def test_a_file_outside_the_repository_is_refused_and_never_runs(carga, nombre, tmp_path):
    fuera, huella = _fuera_del_repositorio(tmp_path)
    por_arriba = RAIZ.joinpath(*[".."] * (len(RAIZ.parts) - 1), *fuera.parts[1:])   # through the repository, with ".."
    for ruta in (fuera, por_arriba, S19 / ".." / ".." / "fuera.py", RAIZ.parent / f"{RAIZ.name}-otro" / "fuera.py"):
        with pytest.raises(ValueError, match=REFUSED):
            carga(nombre, ruta)
    assert not huella.exists()
    assert nombre not in sys.modules


@pytest.mark.parametrize("carga", _cargas(), ids=["cargar", "registrar", "cargar_una_vez"])
def test_a_relative_path_is_read_from_the_working_directory_and_refused_outside_the_repository(carga, nombre, tmp_path,
                                                                                            monkeypatch):
    fuera, huella = _fuera_del_repositorio(tmp_path)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError, match=REFUSED):
        carga(nombre, Path(fuera.name))
    assert not huella.exists()
    assert nombre not in sys.modules


@pytest.mark.parametrize("carga", _cargas(), ids=["cargar", "registrar", "cargar_una_vez"])
def test_a_file_of_the_repository_that_is_not_python_is_refused(carga, nombre):
    with pytest.raises(ValueError, match=REFUSED):
        carga(nombre, RAIZ / "README.md")
    assert nombre not in sys.modules


def test_cargar_una_vez_refuses_a_path_outside_even_when_the_name_is_already_loaded(nombre, monkeypatch, tmp_path):
    fuera, _ = _fuera_del_repositorio(tmp_path)
    monkeypatch.setitem(sys.modules, nombre, types.ModuleType(nombre))
    with pytest.raises(ValueError, match=REFUSED):
        cargar_una_vez(nombre, fuera)
