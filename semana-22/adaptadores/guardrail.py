"""Week 22, activity 4: guardrail adapter behind the agent's input and output checks (ADR 0024 §5).

`PROVEEDOR_GUARDARRAIL`: "aws" (default) keeps the Bedrock Guardrail where it is, inside the Converse request
(`ConfigModelo.guardrail`); "modelarmor" calls Model Armor explicitly on the question and on the final answer;
"ninguno" leaves the deterministic layer alone. The deterministic layer stays always on in every mode.

Model Armor is read fail closed: a filter match, a filter that did not run (FAILURE or EXECUTION_SKIPPED), an
unrecognized answer or an exception is a block. Only NO_MATCH_FOUND with every filter run is an allow. The verdict
carries fixed words, never the text.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .comun import campo, nombre_enum
from .opciones import opcion

PROVEEDOR_GUARDARRAIL = "PROVEEDOR_GUARDARRAIL"
PROVEEDORES = ("aws", "modelarmor", "ninguno")
POR_OMISION = "aws"
REGION = "us-central1"
PLANTILLA = "semana22"
_HIJOS = ("rai_filter_result", "sdp_filter_result", "pi_and_jailbreak_filter_result", "malicious_uri_filter_result",
          "csam_filter_filter_result", "virus_scan_filter_result", "inspect_result", "deidentify_result",
          "redact_result")


@dataclass(frozen=True)
class Veredicto:
    """One explicit guardrail reading: "allow" only when Model Armor found nothing and every filter ran."""
    accion: str       # "allow" | "block"
    motivo: str       # "ok" | "coincidencia" | "sin_ejecutar" | "error" | "desconocido"

    @property
    def permite(self) -> bool:
        return self.accion == "allow"


def proveedor(entorno: Mapping[str, str]) -> str:
    return opcion(entorno, PROVEEDOR_GUARDARRAIL, PROVEEDORES, POR_OMISION)


def nombre_plantilla(proyecto: str, plantilla: str = PLANTILLA, region: str = REGION) -> str:
    """The template's full resource name, the way Model Armor requests address it."""
    for valor, nombre in ((proyecto, "project"), (plantilla, "template"), (region, "region")):
        if not isinstance(valor, str) or not valor or any(c in valor for c in " /\t\r\n"):
            raise ValueError(f"invalid {nombre}")
    return f"projects/{proyecto}/locations/{region}/templates/{plantilla}"


def _hijos(resultado: Any) -> list:
    """The nested results that are set. The library answers an unset one with an empty message, not with None, so a
    message's own `in` (its field presence) decides."""
    puestos = []
    for nombre in _HIJOS:
        hijo = campo(resultado, nombre, None)
        if hijo is None or (hasattr(type(resultado), "__contains__") and nombre not in resultado):
            continue
        puestos.append(hijo)
    return puestos


def _corrieron_bien(resultado: Any) -> bool:
    """A filter result ran and found nothing. The innermost result has to say both things itself: one that does not
    state its execution or its match is not read as clean."""
    hijos = _hijos(resultado)
    if hijos:
        return all(_corrieron_bien(hijo) for hijo in hijos)
    return (nombre_enum(campo(resultado, "execution_state", None)) == "EXECUTION_SUCCESS"
            and nombre_enum(campo(resultado, "match_state", None)) == "NO_MATCH_FOUND")


def _sin_incidencias(sanitizacion: Any) -> bool:
    """Every filter reported in the result ran (SUCCESS) and returned NO_MATCH_FOUND."""
    if nombre_enum(campo(sanitizacion, "invocation_result", None)) != "SUCCESS":
        return False
    resultados = campo(sanitizacion, "filter_results", None) or {}
    valores = list(resultados.values()) if isinstance(resultados, Mapping) else []
    return bool(valores) and all(_corrieron_bien(v) for v in valores)


def leer_respuesta(respuesta: Any) -> Veredicto:
    """A Model Armor response in one fixed verdict; anything it does not say clearly is a block."""
    sanitizacion = campo(respuesta, "sanitization_result", None)
    if sanitizacion is None:
        return Veredicto("block", "desconocido")
    estado = nombre_enum(campo(sanitizacion, "filter_match_state", None))
    if estado == "MATCH_FOUND":
        return Veredicto("block", "coincidencia")
    if estado != "NO_MATCH_FOUND":
        return Veredicto("block", "desconocido")
    return Veredicto("allow", "ok") if _sin_incidencias(sanitizacion) else Veredicto("block", "sin_ejecutar")


class ModelArmor:
    """Explicit Model Armor calls: `sanitize_user_prompt` on the question, `sanitize_model_response` on the answer."""

    def __init__(self, cliente: Any, plantilla: str):
        self._cliente, self._plantilla = cliente, plantilla

    def revisar_entrada(self, texto: str) -> Veredicto:
        return self._revisar("user_prompt", texto)

    def revisar_salida(self, texto: str) -> Veredicto:
        return self._revisar("model_response", texto)

    def _revisar(self, etapa: str, texto: str) -> Veredicto:
        peticion = {"name": self._plantilla, f"{etapa}_data": {"text": texto},
                    "multi_language_detection_metadata": {"enable_multi_language_detection": True}}
        llamar = self._cliente.sanitize_user_prompt if etapa == "user_prompt" else self._cliente.sanitize_model_response
        try:
            respuesta = llamar(request=peticion)
        except Exception:  # noqa: BLE001 — fail closed; the exception's text is never kept or shown
            return Veredicto("block", "error")
        return leer_respuesta(respuesta)


class SinGuardrail:
    """The deterministic layer alone: no explicit guardrail call, and no explicit decision to record."""

    def revisar_entrada(self, texto: str) -> Veredicto:
        return Veredicto("allow", "ok")

    def revisar_salida(self, texto: str) -> Veredicto:
        return Veredicto("allow", "ok")


def crear(proveedor: str, *, cliente: Any = None, plantilla: str | None = None):
    """The explicit guardrail, or None for "aws" (its Guardrail travels inside the Converse request)."""
    if proveedor == "aws":
        return None
    if proveedor == "ninguno":
        return SinGuardrail()
    if proveedor == "modelarmor":
        if cliente is None or not plantilla:
            raise ValueError("modelarmor needs a client and the template's full name")
        return ModelArmor(cliente, plantilla)
    raise ValueError(f"unknown guardrail provider: {proveedor}")
