"""Week 22, activity 4: the model adapter behind `modelo.invocar`, selected by one config value (ADR 0024 §5).

`PROVEEDOR_MODELO`: "aws" (default) keeps week 19's path exactly (`agente.modelo.api` over Bedrock Converse);
"vertex" is Claude on Vertex AI (`modelo_vertex`); "gemini" is Gemini 3.5 Flash on the `us` multi-region endpoint
(`modelo_gemini`). Each returns a callable that takes the loop's Anthropic-shaped body and answers the
Anthropic-shaped dict the loop reads: content blocks, stop_reason and the four usage fields.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Callable

from . import modelo_gemini, modelo_vertex
from .opciones import opcion

PROVEEDOR_MODELO = "PROVEEDOR_MODELO"
PROVEEDORES = ("aws", "vertex", "gemini")
POR_OMISION = "aws"


def proveedor(entorno: Mapping[str, str]) -> str:
    """The configured model provider; "aws" when the variable is unset or empty."""
    return opcion(entorno, PROVEEDOR_MODELO, PROVEEDORES, POR_OMISION)


def crear(proveedor: str, *, cliente: Any = None, config_aws: Any = None,
          modelo_id: str | None = None) -> Callable[[dict], dict]:
    """The loop's `api=`. "aws" needs `cliente` (a bedrock-runtime client) and `config_aws`
    (agente.modelo.ConfigModelo, with the guardrail and cache mode); the cloud adapters take their client (SDK or
    double) and an optional model id."""
    if proveedor == "aws":
        from agente import modelo as modelo_aws
        return modelo_aws.api(cliente, config=config_aws)
    if proveedor == "vertex":
        return modelo_vertex.api(cliente, modelo_id=modelo_id or modelo_vertex.MODELO)
    if proveedor == "gemini":
        return modelo_gemini.api(cliente, modelo_id=modelo_id or modelo_gemini.MODELO)
    raise ValueError(f"unknown model provider: {proveedor}")
