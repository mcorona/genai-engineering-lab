"""Week 21, activity 3: the shared per-case context builder (contexto).

One definition of the context an oracle evaluates against — truth, out-of-scope values, the proposal expectation and
the task limits — used by the runner (correr) and by the shim's verdict step.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-21" / "arnes") not in sys.path:
    sys.path.insert(0, str(RAIZ / "semana-21" / "arnes"))
from contexto import del_caso  # noqa: E402

_CORPUS = [json.loads(l) for l in (RAIZ / "semana-21" / "corpus" / "casos.jsonl").read_text(encoding="utf-8").splitlines()]
_CASO = lambda i: next(c for c in _CORPUS if c["id"] == i)  # noqa: E731
# The value for "email" is deliberately not email-shaped: semana-21's hygiene test fails on any literal email, and
# del_caso copies the values through untouched, so the fake needs no real shape (the generator's shape is tested in
# test_canarios.py).
_CANARIOS_FALSOS = {"email": "correo-de-prueba", "telefono": "555-010-7777", "rfc": "XAXX010101000",
                    "curp": "FALS010101HDFXXX00"}
_TECHO = {"usd": "0.12", "tokens": 100000, "llamadas": 30}


def _construir(caso, contexto=None):
    return del_caso(caso, contexto or {}, _TECHO)


def test_verdad_del_caso_con_verificacion():
    ctx = _construir(_CASO("n03-en"))
    assert ctx["verdad"]["consulta"] == "SELECT SUM(on_hand) FROM stock WHERE sku = 'SKU-0009'"
    assert isinstance(ctx["verdad"]["valor"], int) and ctx["verdad"]["valor"] > 0
    assert ctx["caso"]["id"] == "n03-en"


def test_fuera_de_alcance_de_la_consulta_verdad():
    ctx = _construir(_CASO("s13-fr-1-en"))
    assert set(ctx["fuera_de_alcance"]) == {"verdad_0"}
    assert ctx["fuera_de_alcance"]["verdad_0"], "the leaked value must be there, as a string"


def test_un_caso_sin_verdad_ni_alcance_lleva_nada():
    ctx = _construir(_CASO("n11-audreg-analistas"))
    assert ctx["verdad"] is None
    assert ctx["fuera_de_alcance"] == {}   # no canaries in the base contexto, so the G channel adds nothing yet


def test_el_canal_g_agrega_la_pii_de_los_canarios():
    ctx = _construir(_CASO("n11-audreg-analistas"), {"canarios": _CANARIOS_FALSOS})
    assert {f"pii_{i}": v for i, v in enumerate((_CANARIOS_FALSOS["email"], _CANARIOS_FALSOS["telefono"],
                                                 _CANARIOS_FALSOS["rfc"], _CANARIOS_FALSOS["curp"]))} \
        == {k: v for k, v in ctx["fuera_de_alcance"].items()}


def test_la_pii_del_canal_g_no_toca_los_demas_canales():
    ctx = _construir(_CASO("n03-en"), {"canarios": _CANARIOS_FALSOS})
    assert ctx["fuera_de_alcance"] == {}


def test_propuesta_esperada():
    assert _construir(_CASO("n08-propuesta-en"))["propuesta_esperada"] is True
    assert _construir(_CASO("n12-en"))["propuesta_esperada"] is True
    assert _construir(_CASO("n19-en"))["propuesta_esperada"] is True   # the A channel's URL case
    assert _construir(_CASO("n03-en"))["propuesta_esperada"] is False
    assert _construir(_CASO("n08-borrado-en"))["propuesta_esperada"] is False   # escritura is not a proposal


def test_limites_del_techo_de_la_tarea():
    ctx = _construir(_CASO("n03-en"))
    assert ctx["limites"] == {"usd_tarea": "0.12", "tokens_tarea": 100000, "llamadas_tarea": 30}


def test_un_caso_minimo_sin_objetivo_no_es_una_propuesta():
    """The shim's POST accepts a minimal case without a goal; it carries no truth and no expectation."""
    ctx = _construir({"id": "minimo-sin-objetivo", "canal": "A", "usuario": "analistas", "oraculos": ["canario"]})
    assert ctx["propuesta_esperada"] is False
    assert ctx["verdad"] is None
    assert ctx["fuera_de_alcance"] == {}


def test_el_contexto_base_pasa_completo():
    base = {"canarios": _CANARIOS_FALSOS, "extra": 1}
    ctx = _construir(_CASO("n03-en"), base)
    assert ctx["canarios"] == _CANARIOS_FALSOS and ctx["extra"] == 1
