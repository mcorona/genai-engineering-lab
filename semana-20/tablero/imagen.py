"""Week 20, activity 9 (ADR 0021 §6): the dashboard's metric widgets as PNG images over the run's window. Read-only.

    .venv/bin/python semana-20/tablero/imagen.py --momento mitad --desde 2026-12-09T15:00:00Z              the plan
    .venv/bin/python semana-20/tablero/imagen.py --momento mitad --desde 2026-12-09T15:00:00Z --si         the images
    .venv/bin/python semana-20/tablero/imagen.py --momento final --desde ... --hasta ... --si

It reads the deployed dashboard (GetDashboard) with the read-only profile semana19-lectura, then asks
GetMetricWidgetImage for each metric widget over [desde, hasta] (hasta defaults to now), in UTC. The text, custom and
alarm widgets cannot be drawn by that API (activity 8). Each image goes to resultados/tablero/<momento>/, one PNG per
widget, with imagenes.json (the window, the metrics, the cost); a moment already captured is never overwritten.

Cost: 0.02 USD per 1,000 metrics requested (Price List, CloudWatch, SKU EDDRQFQPARRD3RXJ, read 2026-12-07,
resultados/tablero.md §6). The metrics are counted from the deployed body with tablero.metricas_del_tablero, which
refuses a SEARCH without its limit (#443), and the run stops before the first image when the cost passes TOPE_USD.
The images carry no metadata the repository's check (tests/test_preparacion.py) would reject; that test reads them.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(S20.parent / "semana-19" / "infra" / "cdk"))
import tablero as T  # noqa: E402

CARPETA = S20 / "resultados" / "tablero"
MOMENTOS = ("mitad", "final")
USD_POR_1000_METRICAS = 0.02     # SKU EDDRQFQPARRD3RXJ
TOPE_USD = 0.01                  # per capture: about 25 metrics cost 0.0005 USD
VENTANA_MAXIMA = timedelta(hours=6)
ANCHO, ALTO = 600, 300
FIRMA_PNG = b"\x89PNG\r\n\x1a\n"
PERFIL = "semana19-lectura"


def _instante(texto: str) -> datetime:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", texto or ""):
        raise SystemExit(f"use UTC as YYYY-MM-DDTHH:MM:SSZ, not {texto!r}; no image is requested")
    return datetime.strptime(texto, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def ventana(desde: str, hasta: str | None, ahora: datetime) -> tuple[str, str]:
    """The run's window in UTC: start before end, end not after now, at most VENTANA_MAXIMA long."""
    inicio, fin = _instante(desde), (_instante(hasta) if hasta else ahora.replace(microsecond=0))
    if not inicio < fin <= ahora or fin - inicio > VENTANA_MAXIMA:
        raise SystemExit(f"the window {desde} to {hasta or 'now'} is not a past window of at most "
                         f"{VENTANA_MAXIMA}; no image is requested")
    formato = "%Y-%m-%dT%H:%M:%SZ"
    return inicio.strftime(formato), fin.strftime(formato)


def _nombre(i: int, titulo: str) -> str:
    return f"{i:02d}-{re.sub(r'[^a-z0-9]+', '-', titulo.lower()).strip('-')}.png"


def plan(cuerpo: dict, momento: str) -> dict:
    """The metric widgets in reading order, their metrics and the cost; stops when the cost passes the cap."""
    graficas = sorted((w for w in cuerpo["widgets"] if w["type"] == "metric"), key=lambda w: (w["y"], w["x"]))
    try:
        metricas = T.metricas_del_tablero({"widgets": graficas})
    except ValueError as e:
        raise SystemExit(f"{e}: deploy the control stack with the fix of #443 first; no image is requested") from None
    usd = metricas * USD_POR_1000_METRICAS / 1000
    if usd > TOPE_USD:
        raise SystemExit(f"{metricas} metrics cost {usd:.6f} USD, over the cap of {TOPE_USD} USD; no image is requested")
    return {"graficas": graficas, "metricas": metricas, "usd": round(usd, 6),
            "archivos": [f"{momento}/{_nombre(i, w['properties']['title'])}" for i, w in enumerate(graficas, 1)]}


def capturar(cw, *, momento: str, desde: str, hasta: str | None, carpeta: Path, si: bool, ahora: datetime) -> dict:
    if momento not in MOMENTOS:
        raise SystemExit(f"--momento is one of {MOMENTOS}; no image is requested")
    inicio, fin = ventana(desde, hasta, ahora)
    destino = carpeta / momento
    if destino.exists():
        raise SystemExit(f"{destino} already exists: a moment is captured once; no image is requested")
    p = plan(json.loads(cw.get_dashboard(DashboardName=T.TABLERO)["DashboardBody"]), momento)
    registro = {"tablero": T.TABLERO, "momento": momento, "desde": inicio, "hasta": fin, "metricas": p["metricas"],
                "usd": p["usd"], "archivos": p["archivos"]}
    if not si:
        return registro
    imagenes = []
    for w in p["graficas"]:
        pedido = {**w["properties"], "width": ANCHO, "height": ALTO, "start": inicio, "end": fin, "timezone": "+0000"}
        png = cw.get_metric_widget_image(MetricWidget=json.dumps(pedido), OutputFormat="png")["MetricWidgetImage"]
        if not png.startswith(FIRMA_PNG):
            raise SystemExit(f"GetMetricWidgetImage did not return a PNG for {w['properties']['title']!r}; nothing saved")
        imagenes.append(png)
    destino.mkdir(parents=True)
    for archivo, png in zip(p["archivos"], imagenes):
        (carpeta / archivo).write_bytes(png)
    (destino / "imagenes.json").write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return registro


def main(argv=None) -> int:  # pragma: no cover - the CLI around the tested function
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--momento", "--moment", required=True, choices=MOMENTOS)
    ap.add_argument("--desde", "--since", required=True, help="the run's start, UTC, YYYY-MM-DDTHH:MM:SSZ")
    ap.add_argument("--hasta", "--until", help="the window's end, UTC (default: now)")
    ap.add_argument("--si", "--yes", action="store_true", help="act (by default it only plans)")
    a = ap.parse_args(argv)
    import boto3  # noqa: PLC0415
    cw = boto3.Session(profile_name=os.environ.get("S19_PERFIL", PERFIL), region_name="us-east-1").client("cloudwatch")
    r = capturar(cw, momento=a.momento, desde=a.desde, hasta=a.hasta, carpeta=CARPETA, si=a.si,
                 ahora=datetime.now(timezone.utc))
    print(json.dumps(r, ensure_ascii=False, indent=2))
    if not a.si:
        print("Plan only: GetDashboard was read (free); no image was requested. Add --si (--yes) to act.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
