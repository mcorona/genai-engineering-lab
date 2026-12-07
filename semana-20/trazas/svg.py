"""Week 20, activity 7: the example trace as an SVG waterfall, drawn from the redacted JSON. Offline, no AWS.

    python semana-20/trazas/svg.py semana-20/resultados/trazas/ejemplo_traza.json semana-20/resultados/trazas/ejemplo_traza.svg

One row per span, in tree order (children under their parent, by start time), indented by depth. A span whose
parent is not in the trace is drawn as a root, marked [orphan]. Transaction Search can list a span twice, once
without its end: the copy with both times is kept, and a span with no copy that has both is left out. Span names
come from AWS, so every text is escaped.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

IZQUIERDA = 420          # where the bars start: the names column is to its left
ANCHO_BARRAS = 600
ALTO_FILA = 22
MAX_NOMBRE = 56          # characters of 12 px monospace that fit left of the bars
COLORES = {"SERVER": "#3b6ea8", "CLIENT": "#c07a2c", "INTERNAL": "#5c8a5c"}
GRIS = "#888888"


def _con_tiempos(spans: list[dict]) -> dict[str, dict]:
    """One span per ID, the copy that has both times; spans with no such copy are dropped."""
    unicos: dict[str, dict] = {}
    for s in spans:
        if s.get("startTimeUnixNano") is not None and s.get("endTimeUnixNano") is not None:
            unicos.setdefault(s["spanId"], s)
    return unicos


def _orden(unicos: dict[str, dict]) -> list[tuple[int, dict, bool]]:
    """(depth, span, orphan) in tree order."""
    hijos: dict[str | None, list[dict]] = {}
    for s in unicos.values():
        padre = s.get("parentSpanId") or None
        hijos.setdefault(padre if padre in unicos else None, []).append(s)
    filas: list[tuple[int, dict, bool]] = []

    def bajar(padre, nivel):
        for s in sorted(hijos.get(padre, []), key=lambda x: int(x["startTimeUnixNano"])):
            filas.append((nivel, s, nivel == 0 and bool(s.get("parentSpanId"))))
            bajar(s["spanId"], nivel + 1)
    bajar(None, 0)
    return filas


def _cortar(texto: str) -> str:
    """At most MAX_NOMBRE characters, cut in the middle: a Lambda's name differs at both ends."""
    if len(texto) <= MAX_NOMBRE:
        return texto
    cabeza = (MAX_NOMBRE - 1) // 2
    return texto[:cabeza] + "…" + texto[len(texto) - (MAX_NOMBRE - 1 - cabeza):]


def _fila(i: int, nivel: int, s: dict, huerfano: bool, t0: int, total: int) -> str:
    ini, fin = int(s["startTimeUnixNano"]), int(s["endTimeUnixNano"])
    y = 30 + i * ALTO_FILA
    x = round(IZQUIERDA + ANCHO_BARRAS * (ini - t0) / total, 2)
    ancho = max(round(ANCHO_BARRAS * (fin - ini) / total, 2), 1.0)
    completo = str(s.get("name", ""))
    nombre = _cortar(("[orphan] " if huerfano else "  " * nivel) + completo)
    color = COLORES.get(str(s.get("kind", "")), GRIS)
    return (f'<text class="nombre" x="8" y="{y + 15}" xml:space="preserve">{escape(nombre)}'
            f'<title>{escape(completo)}</title></text>'
            f'<rect data-span={quoteattr(str(s["spanId"]))} x="{x}" y="{y + 4}" width="{ancho}" height="14" '
            f'fill="{color}"/>'
            f'<text x="{IZQUIERDA + ANCHO_BARRAS + 8}" y="{y + 15}">{(fin - ini) / 1e6:.1f} ms</text>')


def dibujar(spans: list[dict]) -> str:
    unicos = _con_tiempos(spans)
    if not unicos:
        raise ValueError("no span has both times: nothing to draw")
    t0 = min(int(s["startTimeUnixNano"]) for s in unicos.values())
    total = max(int(s["endTimeUnixNano"]) for s in unicos.values()) - t0 or 1
    filas = _orden(unicos)
    alto = 40 + len(filas) * ALTO_FILA
    cuerpo = "".join(_fila(i, n, s, h, t0, total) for i, (n, s, h) in enumerate(filas))
    leyenda = " · ".join(f'<tspan fill="{c}">■</tspan> {k}' for k, c in COLORES.items())
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{IZQUIERDA + ANCHO_BARRAS + 90}" height="{alto}" '
            f'font-family="monospace" font-size="12">'
            f'<rect width="100%" height="100%" fill="white"/>'
            f'<text x="8" y="18">{total / 1e6:.1f} ms in all · {leyenda}</text>{cuerpo}</svg>\n')


def main(argv: list[str]) -> int:  # pragma: no cover
    entrada, salida = Path(argv[0]), Path(argv[1])
    salida.write_text(dibujar(json.loads(entrada.read_text())), encoding="utf-8")
    print(salida)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main(sys.argv[1:]))
