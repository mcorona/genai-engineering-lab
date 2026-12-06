"""Week 20, activity 7 (ADR 0019): the question's trace context, offline ($0, no AWS)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

S19 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S19))

from agente import traza as T  # noqa: E402

ROOT = "5759e988bd862e3fe1be46a994272793"
CABECERA = "Root=1-5759e988-bd862e3fe1be46a994272793;Parent=53995c3f42cd8ad8;Sampled=1"


def test_la_cabecera_de_x_ray_da_el_contexto_de_la_pregunta():
    ctx = T.desde_cabecera_xray(CABECERA)
    assert ctx == T.ContextoTraza(root=ROOT, padre="53995c3f42cd8ad8", muestreada=True)


def test_el_orden_de_los_campos_y_el_linaje_no_importan():
    ctx = T.desde_cabecera_xray("Sampled=0;Lineage=25:a87bd80c:1;Parent=53995c3f42cd8ad8;Root=1-5759e988-bd862e3fe1be46a994272793")
    assert ctx == T.ContextoTraza(root=ROOT, padre="53995c3f42cd8ad8", muestreada=False)


def test_sin_padre_o_con_muestreo_diferido_sigue_siendo_valida():
    ctx = T.desde_cabecera_xray("Root=1-5759e988-bd862e3fe1be46a994272793;Sampled=?")
    assert ctx == T.ContextoTraza(root=ROOT, padre=None, muestreada=False)


@pytest.mark.parametrize("valor", [
    None, "", "Root=", "Root=1-5759e988-bd862e3fe1be46a99427279",                     # one digit short
    "Root=1-5759E988-BD862E3FE1BE46A994272793",                                         # upper case
    "Root=1-00000000-000000000000000000000000",                                         # all zeros
    "Root=1-5759e988-bd862e3fe1be46a994272793;Parent=0000000000000000",                  # zero parent
    "Root=1-5759e988-bd862e3fe1be46a994272793;Parent=53995c3f42cd8ad8\r\nX-Evil: 1",     # header injection
    "Root=1-5759e988-bd862e3fe1be46a994272793;Root=1-5759e988-bd862e3fe1be46a994272794",  # repeated key
    "Root=2-5759e988-bd862e3fe1be46a994272793",                                         # unknown version
    "x" * 300,
    12345,
])
def test_una_cabecera_mal_formada_no_da_contexto(valor):
    assert T.desde_cabecera_xray(valor) is None


def test_el_evento_lleva_el_contexto_y_vuelve_igual():
    ctx = T.ContextoTraza(root=ROOT, padre="53995c3f42cd8ad8", muestreada=True)
    assert T.a_evento(ctx) == {"root": ROOT, "padre": "53995c3f42cd8ad8", "muestreada": True}
    assert T.desde_evento(T.a_evento(ctx)) == ctx


@pytest.mark.parametrize("evento", [
    None, "texto", [], {}, {"root": ROOT},                                      # missing keys
    {"root": ROOT, "padre": "53995c3f42cd8ad8", "muestreada": "1"},             # not a boolean
    {"root": ROOT.upper(), "padre": "53995c3f42cd8ad8", "muestreada": True},
    {"root": ROOT, "padre": "53995c3f42cd8ad8\n", "muestreada": True},
    {"root": "0" * 32, "padre": None, "muestreada": True},
    {"root": ROOT, "padre": None, "muestreada": True, "otro": 1},               # unknown key
])
def test_un_evento_mal_formado_no_da_contexto(evento):
    assert T.desde_evento(evento) is None


def test_una_traza_nueva_tiene_ids_aleatorios_validos_y_sin_padre():
    a, b = T.nueva(), T.nueva()
    assert a.root != b.root and a.padre is None and b.padre is None
    assert T.desde_evento(T.a_evento(a)) == a


def test_una_traza_nueva_empieza_con_la_hora_epoch_como_pide_x_ray():
    ctx = T.nueva(ahora_s=1765000000.7)
    assert ctx.root[:8] == f"{1765000000:08x}"
    assert T.desde_cabecera_xray(T.cabecera_xray(ctx, T.id_span())).root == ctx.root


def test_los_ids_de_span_son_16_hex_distintos_y_nunca_cero():
    ids = {T.id_span() for _ in range(200)}
    assert len(ids) == 200 and all(T.desde_evento({"root": ROOT, "padre": i, "muestreada": True}) for i in ids)


def test_la_cabecera_hacia_abajo_lleva_la_raiz_el_span_actual_y_el_muestreo():
    ctx = T.ContextoTraza(root=ROOT, padre="53995c3f42cd8ad8", muestreada=True)
    assert T.cabecera_xray(ctx, "00f067aa0ba902b7") == "Root=1-5759e988-bd862e3fe1be46a994272793;Parent=00f067aa0ba902b7;Sampled=1"
    assert T.desde_cabecera_xray(T.cabecera_xray(ctx, "00f067aa0ba902b7")).root == ROOT
    assert T.traceparent(ctx, "00f067aa0ba902b7") == f"00-{ROOT}-00f067aa0ba902b7-01"


def test_la_cabecera_hacia_abajo_rechaza_un_span_mal_formado():
    ctx = T.ContextoTraza(root=ROOT, padre=None, muestreada=False)
    with pytest.raises(ValueError):
        T.cabecera_xray(ctx, "53995c3f42cd8ad8\r\n")
    with pytest.raises(ValueError):
        T.traceparent(ctx, "zz")


def test_el_contexto_no_se_puede_construir_invalido():
    with pytest.raises(ValueError):
        T.ContextoTraza(root="abc", padre=None, muestreada=True)
    with pytest.raises(ValueError):
        T.ContextoTraza(root=ROOT, padre="1", muestreada=True)
    with pytest.raises(ValueError):
        T.ContextoTraza(root=ROOT, padre=None, muestreada=1)


def test_para_step_functions_la_cabecera_lleva_solo_raiz_y_muestreo():
    ctx = T.ContextoTraza(root=ROOT, padre="53995c3f42cd8ad8", muestreada=False)
    assert T.cabecera_step_functions(ctx) == "Root=1-5759e988-bd862e3fe1be46a994272793;Sampled=0"


def test_el_tope_de_la_cabecera_es_256_caracteres():
    base = "Root=1-5759e988-bd862e3fe1be46a994272793;Lineage="
    assert T.desde_cabecera_xray(base + "x" * (256 - len(base))) is not None
    assert T.desde_cabecera_xray(base + "x" * (257 - len(base))) is None


def test_una_traza_nueva_va_muestreada_para_que_x_ray_registre_lo_de_abajo():
    assert T.nueva().muestreada is True
