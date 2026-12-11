"""comun/constante.py: one module-level constant of another repository file, read without running it. No AWS."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

S19 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S19))
from comun.constante import constante  # noqa: E402

DATOS = S19 / "tests" / "constantes_prueba.py"
REFUSED = "not a Python file of this repository"


def test_reads_the_literal_of_each_kind_without_running_the_file():
    assert constante(DATOS, "ENTERO") == 42
    assert constante(DATOS, "TEXTO") == "hola"
    assert constante(DATOS, "LISTA") == [1, 2, 3]
    assert constante(DATOS, "TUPLA") == (1, "dos")


def test_the_first_module_level_assignment_wins():
    assert constante(DATOS, "PRIMERA") == 1


def test_a_name_the_file_never_assigns_raises_lookup_error():
    with pytest.raises(LookupError, match="AUSENTE"):
        constante(DATOS, "AUSENTE")


def test_a_value_that_is_not_a_literal_is_refused():
    with pytest.raises(ValueError, match="malformed node"):
        constante(DATOS, "LLAMADA")


def test_a_path_outside_the_repository_is_refused(tmp_path, monkeypatch):
    (tmp_path / "fuera.py").write_text("VALOR = 1\n", encoding="utf-8")
    with pytest.raises(ValueError, match=REFUSED):
        constante(tmp_path / "fuera.py", "VALOR")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError, match=REFUSED):
        constante(Path("fuera.py"), "VALOR")


def test_a_file_of_the_repository_that_is_not_python_is_refused():
    with pytest.raises(ValueError, match=REFUSED):
        constante(S19 / "README.md", "cualquiera")
