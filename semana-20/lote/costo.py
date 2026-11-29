"""Week 20, activity 5, step 2 (ADR 0016): the prices and the caps of the batch and on-demand runs, $0.

Prices come from the Price List rows committed in activity 1 (resultados/precios.json), by SKU: Claude Haiku 4.5,
us-east-1, regional (the us. cross-Region profile is priced as the calling Region). The token estimate for a cap is
the upper bound: the request's characters / CARACTERES_POR_TOKEN_COTA for the input, maxTokens for the output.

The bound's ratio is 2.0 characters per token, below the lowest ratio activity 3 fitted on this project's prompts
(2.70, resultados/cache_medicion.json; median 2.94). The first version used 4, which under-counts these prompts.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
PRECIOS = S20 / "resultados" / "precios.json"
CARACTERES_POR_TOKEN_COTA = 2.0
SKUS = {"lote": ("8GAKPXRDT9CSGWEC", "E56Y3URFEMX4ZGDC"), "on_demand": ("JQDUC8Q4K8C6GSGH", "X629GDA2GXAP6R54")}


def precios_por_millon(modo: str) -> tuple[float, float]:
    filas = {f["sku"]: f for f in json.loads(PRECIOS.read_text(encoding="utf-8"))["precios"]}
    entrada, salida = (filas[s]["precios"][0]["usd"] for s in SKUS[modo])
    return entrada, salida


def usd(modo: str, tokens_entrada: int, tokens_salida: int) -> float:
    pe, ps = precios_por_millon(modo)
    return tokens_entrada / 1e6 * pe + tokens_salida / 1e6 * ps


def tokens_maximos(registro: dict) -> tuple[int, int]:
    mi = registro["modelInput"]
    return math.ceil(len(json.dumps(mi, ensure_ascii=False)) / CARACTERES_POR_TOKEN_COTA), mi["inferenceConfig"]["maxTokens"]


def estimar(registros: list[dict], modo: str) -> dict:
    entrada = sum(tokens_maximos(r)[0] for r in registros)
    salida = sum(tokens_maximos(r)[1] for r in registros)
    return {"registros": len(registros), "tokens_entrada": entrada, "tokens_salida_max": salida,
            "usd_max": round(usd(modo, entrada, salida), 6)}


def dentro_del_tope(gastado: dict, estimado: dict, *, tope_usd: float, tope_tokens: int) -> list[str]:
    """What the run would pass, counting what its own files already spent; empty when it fits."""
    motivos = []
    if gastado["usd"] + estimado["usd_max"] > tope_usd:
        motivos.append(f"USD {gastado['usd'] + estimado['usd_max']:.6f} > cap {tope_usd}")
    tokens = gastado["tokens"] + estimado["tokens_entrada"] + estimado["tokens_salida_max"]
    if tokens > tope_tokens:
        motivos.append(f"tokens {tokens} > cap {tope_tokens}")
    return motivos
