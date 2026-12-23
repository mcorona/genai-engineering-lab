"""Week 22, activity 1: every collected price, limit and availability fact carries its source ($0, offline).

The rule of the plan is "no figure without a source": each row of resultados/precios.json has a provider's page, the
date it was read and the words that hold the value. The mark says where it comes from (M, a pricing API; D,
documentation; N, not found), and a row that found nothing says so instead of giving a value.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest

RAIZ = Path(__file__).absolute().parents[2]
PRECIOS = json.loads((RAIZ / "semana-22" / "resultados" / "precios.json").read_text(encoding="utf-8"))
CAMPOS = ["nube", "servicio", "concepto", "valor", "unidad", "region", "gratis", "marca", "url", "leido", "cita"]
API_DE_PRECIOS = {"AWS": {"pricing.us-east-1.amazonaws.com"}, "Azure": {"prices.azure.com"}, "Google Cloud": set()}
DOCUMENTACION = {
    "AWS": {"docs.aws.amazon.com", "aws.amazon.com"},
    "Azure": {"learn.microsoft.com", "azure.microsoft.com", "www.microsoft.com", "platform.claude.com"},
    "Google Cloud": {"cloud.google.com", "docs.cloud.google.com", "ai.google.dev", "platform.claude.com"},
}


def defectos(fila: dict) -> list[str]:
    """What a row lacks to be quoted: its fields, an official source for its cloud, a date, and a value with its words
    (or neither, when nothing was found)."""
    if list(fila) != CAMPOS:
        return [f"campos: {list(fila)}"]
    if fila["nube"] not in DOCUMENTACION or fila["marca"] not in {"M", "D", "N"}:
        return [f"nube o marca: {fila['nube']}, {fila['marca']}"]
    malos = [c for c in ("servicio", "concepto", "region") if not (isinstance(fila[c], str) and fila[c].strip())]
    if not re.fullmatch(r"2026-12-\d\d", fila["leido"]):
        malos.append("leido")
    if fila["marca"] == "N":
        return malos + [c for c in ("valor", "cita") if fila[c] is not None]
    partes = urlsplit(fila["url"] or "")
    permitidos = (API_DE_PRECIOS if fila["marca"] == "M" else DOCUMENTACION)[fila["nube"]]
    if partes.scheme != "https" or partes.hostname not in permitidos:
        malos.append("url")
    if not (isinstance(fila["valor"], (int, float)) and fila["valor"] >= 0 or isinstance(fila["valor"], str) and fila["valor"]):
        malos.append("valor")
    if not fila["cita"]:
        malos.append("cita")
    return malos


BUENA = {"nube": "Google Cloud", "servicio": "Cloud Run", "concepto": "requests", "valor": 0.4, "unidad": "1M requests",
         "region": "us-central1", "gratis": None, "marca": "D", "url": "https://cloud.google.com/run/pricing",
         "leido": "2026-12-22", "cita": "$0.40"}


def test_todas_las_filas_tienen_fuente_fecha_y_cita():
    malas = {f"{f.get('nube')} · {f.get('servicio')} · {f.get('concepto')}": defectos(f) for f in PRECIOS if defectos(f)}
    assert malas == {} and defectos(BUENA) == []


def test_ninguna_fila_se_repite():
    claves = [(f["nube"], f["servicio"], f["concepto"], f["region"], f["unidad"]) for f in PRECIOS]
    assert sorted(k for k in set(claves) if claves.count(k) > 1) == []


@pytest.mark.parametrize("cambio, defecto", [
    ({"url": "http://cloud.google.com/run/pricing"}, ["url"]),
    ({"url": "https://cloud.google.com.example.test/run"}, ["url"]),
    ({"url": "https://learn.microsoft.com/x"}, ["url"]),          # an official page, of another cloud
    ({"url": None}, ["url"]),
    ({"marca": "M"}, ["url"]),                                     # a documentation page is not a pricing API
    ({"cita": ""}, ["cita"]),
    ({"valor": None}, ["valor"]), ({"valor": -1}, ["valor"]), ({"valor": ""}, ["valor"]),
    ({"leido": "yesterday"}, ["leido"]),
    ({"region": " "}, ["region"]),
    ({"marca": "N"}, ["valor", "cita"]),                           # nothing found, and yet a value
    ({"marca": "X"}, ["nube o marca: Google Cloud, X"]),
    ({"nube": "OpenAI"}, ["nube o marca: OpenAI, D"]),
])
def test_una_fila_sin_respaldo_se_rechaza(cambio, defecto):
    assert defectos({**BUENA, **cambio}) == defecto


def test_una_fila_no_encontrada_no_lleva_valor():
    assert defectos({**BUENA, "marca": "N", "valor": None, "cita": None, "url": None}) == []


def _usd(servicio: str, concepto: str, region: str) -> float:
    (fila,) = [f for f in PRECIOS if (f["servicio"], f["concepto"], f["region"]) == (servicio, concepto, region)]
    assert fila["unidad"] == "USD per 1M tokens"
    return fila["valor"]


def test_claude_haiku_cuesta_lo_mismo_en_las_dos_nubes():
    """The regional endpoint of Google Cloud and the US profile of Bedrock, which the AWS runs used: with equal prices,
    a cost difference between the two runs is the platform's or the tokens', not the price list's."""
    for concepto in ("input", "output", "cache_write_5m", "cache_write_1h", "cache_read"):
        assert _usd("claude-haiku-4-5", concepto, "us-east5") == _usd("claude-haiku-4-5", concepto, "us-east-1, US geo profile")
