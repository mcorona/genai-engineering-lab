"""Week 20, activity 7: the example trace drawn as an SVG waterfall, from the redacted JSON. Offline ($0)."""
from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

S20 = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(S20 / "trazas"))

import svg as G  # noqa: E402


def _s(sid, padre, nombre, ini, fin, tipo="SERVER"):
    return {"spanId": sid, "parentSpanId": padre, "name": nombre, "kind": tipo,
            "startTimeUnixNano": ini, "endTimeUnixNano": fin}


MS = 1_000_000
TRAZA = [_s("r", None, "consultas", 0, 100 * MS), _s("h", "r", "invoke_agent", 10 * MS, 90 * MS, "INTERNAL"),
         _s("m", "h", "chat", 20 * MS, 30 * MS, "CLIENT"), _s("o", "gw", "herramientas", 40 * MS, 60 * MS)]


def _filas(svg: str) -> list[str]:
    raiz = ET.fromstring(svg)
    return [t.text for t in raiz.iter("{http://www.w3.org/2000/svg}text") if t.get("class") == "nombre"]


def test_rows_follow_the_tree_and_an_orphan_is_marked():
    assert _filas(G.dibujar(TRAZA)) == ["consultas", "  invoke_agent", "    chat", "[orphan] herramientas"]


def test_a_span_listed_twice_is_drawn_once_with_the_copy_that_has_its_times():
    sin_fin = {**TRAZA[0], "endTimeUnixNano": None}
    assert _filas(G.dibujar([sin_fin] + TRAZA)).count("consultas") == 1


def test_a_span_without_times_is_left_out():
    assert "chat" not in " ".join(_filas(G.dibujar(TRAZA[:2] + [{**TRAZA[2], "startTimeUnixNano": None}])))


def test_bars_are_placed_on_the_trace_clock():
    raiz = ET.fromstring(G.dibujar(TRAZA))
    barras = {b.get("data-span"): b for b in raiz.iter("{http://www.w3.org/2000/svg}rect") if b.get("data-span")}
    x0, ancho = G.IZQUIERDA, G.ANCHO_BARRAS
    assert float(barras["r"].get("x")) == x0 and float(barras["r"].get("width")) == ancho
    assert float(barras["m"].get("x")) == x0 + ancho * 0.2 and float(barras["m"].get("width")) == ancho * 0.1


def test_durations_are_printed_in_ms():
    assert "100.0 ms" in G.dibujar(TRAZA) and "10.0 ms" in G.dibujar(TRAZA)


def test_a_name_with_markup_is_escaped_not_rendered():
    """Span names come from AWS: text, never markup."""
    hostil = [_s("r", None, '<script>alert(1)</script>"&', 0, MS)]
    svg = G.dibujar(hostil)
    assert "<script>" not in svg and _filas(svg) == ['<script>alert(1)</script>"&']


def test_nothing_to_draw_is_refused():
    with pytest.raises(ValueError, match="no span"):
        G.dibujar([{**TRAZA[0], "endTimeUnixNano": None}])


def test_a_trace_that_starts_late_still_starts_at_the_left_edge():
    tarde = [{**s, "startTimeUnixNano": s["startTimeUnixNano"] + 10**18, "endTimeUnixNano": s["endTimeUnixNano"] + 10**18}
             for s in TRAZA]
    assert G.dibujar(tarde) == G.dibujar(TRAZA)


def test_an_instantaneous_trace_is_drawn_with_a_visible_bar():
    raiz = ET.fromstring(G.dibujar([_s("r", None, "x", 5, 5)]))
    barra = next(b for b in raiz.iter("{http://www.w3.org/2000/svg}rect") if b.get("data-span"))
    assert float(barra.get("x")) == G.IZQUIERDA and float(barra.get("width")) == 1.0


def test_rows_are_stacked_and_every_row_fits_in_the_image():
    raiz = ET.fromstring(G.dibujar(TRAZA))
    ancho, alto = float(raiz.get("width")), float(raiz.get("height"))
    barras = [b for b in raiz.iter("{http://www.w3.org/2000/svg}rect") if b.get("data-span")]
    ys = [float(b.get("y")) for b in barras]
    assert all(b - a == G.ALTO_FILA for a, b in zip(ys, ys[1:])) and ys[0] > 18
    assert ys[-1] + float(barras[-1].get("height")) <= alto
    textos = list(raiz.iter("{http://www.w3.org/2000/svg}text"))
    nombres = [t for t in textos if t.get("class") == "nombre"]
    duraciones = [t for t in textos if (t.text or "").endswith(" ms")]
    assert [t.get("y") for t in nombres] == [t.get("y") for t in duraciones]
    assert all(y < float(a.get("y")) <= y + 14 for a, y in zip(nombres, ys))  # each bar on its name's line
    assert all(G.IZQUIERDA + G.ANCHO_BARRAS < float(t.get("x")) < ancho - 60 for t in duraciones)


def test_the_header_gives_the_whole_trace_in_ms():
    assert ET.fromstring(G.dibujar(TRAZA)).find("{http://www.w3.org/2000/svg}text").text.startswith("100.0 ms in all")


def test_coordinates_carry_at_most_two_decimals_so_no_long_digit_run_looks_like_an_account():
    import re
    septimos = [_s("r", None, "r", 0, 7 * MS), _s("a", "r", "a", MS, 2 * MS)]
    assert not re.search(r"\d{12}", G.dibujar(septimos))


def test_a_long_name_is_cut_in_the_middle_to_fit_its_column_and_kept_whole_as_a_title():
    largo = "semana19-computo-FuncionHerramientas10B13045-ws0i5bfwrdV9/LambdaExecutionEnvironment"
    raiz = ET.fromstring(G.dibujar([_s("r", None, largo, 0, MS)]))
    nombre = next(t for t in raiz.iter("{http://www.w3.org/2000/svg}text") if t.get("class") == "nombre")
    assert len(nombre.text) == G.MAX_NOMBRE and "…" in nombre.text
    assert nombre.text.startswith("semana19-computo-") and nombre.text.endswith("LambdaExecutionEnvironment")
    assert nombre.find("{http://www.w3.org/2000/svg}title").text == largo


def test_a_name_exactly_at_the_limit_stays_whole_and_one_over_is_cut_evenly():
    justo, uno_mas = "a" * G.MAX_NOMBRE, "a" * (G.MAX_NOMBRE - 1) + "bc"
    assert _filas(G.dibujar([_s("r", None, justo, 0, MS)])) == [justo]
    cortado = _filas(G.dibujar([_s("r", None, uno_mas, 0, MS)]))[0]
    assert cortado.index("…") == (G.MAX_NOMBRE - 1) // 2 and cortado.endswith("bc") and len(cortado) == G.MAX_NOMBRE
