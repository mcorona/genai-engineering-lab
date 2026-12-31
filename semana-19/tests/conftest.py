"""Shared pytest settings for week 19 tests."""
import pytest


def pytest_configure(config):
    # "vivo" marks tests that need a local throwaway database (never the lab). CI deselects them with -m "not vivo".
    config.addinivalue_line("markers", "vivo: live test that needs a local throwaway database (S19_DSN_LOCAL)")


def _preparar_paquete_agente() -> None:
    """Synthesis needs the agent asset folder. Tests use the layout without dependencies (never deployed)."""
    import os
    import sys
    from pathlib import Path

    S19 = Path(__file__).absolute().parents[1]   # absolute, not resolved: the mutator's worker is a symlink overlay
    os.environ.setdefault("S19_SIN_DEPENDENCIAS", "1")
    # The package layout puts the code under app/ (paquete_agente.CODIGO). Checking the old top-level folder made every
    # test run rebuild the layout without dependencies and wipe a deployable package.
    sys.path.insert(0, str(S19 / "infra"))
    import paquete_agente
    if not paquete_agente.disposicion_presente():
        paquete_agente.construir(sin_dependencias=True)


_preparar_paquete_agente()


@pytest.fixture(autouse=True)
def sin_perillas_del_stack(monkeypatch):
    """The stack sets the agent's behaviour through environment variables (agente/perillas.py). A shell
    that exported one, such as PRESUPUESTO_TAREA=techo_semana20 after week 20's activity 1, changed what the tests saw.
    Each test starts from the defaults; a test that needs a value passes `entorno` or sets it itself."""
    import sys
    from pathlib import Path
    S19 = str(Path(__file__).absolute().parents[1])
    if S19 not in sys.path:
        sys.path.insert(0, S19)
    from agente.perillas import PERILLAS_DEL_STACK   # no imports: the CDK-only CI job has none of the agent's dependencies
    for variable in PERILLAS_DEL_STACK:
        monkeypatch.delenv(variable, raising=False)
