"""Week 22, activity 8: Azure's guardrail services behind the interface of `guardrail.py`.

- A question goes to Prompt Shields (Azure AI Content Safety) as the user's prompt.
- A tool result goes to Prompt Shields as a document: Microsoft's page asks for third-party text there.
- An answer goes to PII detection (Azure Language).

Both are read fail closed, as Model Armor is: a detection, an error, a text over the service's limit or an answer that does not
say clearly that it found nothing is a block. The verdict carries fixed words, never the text.

The calls use a short-lived Microsoft Entra token in a header. The resources' keys are never read.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any

from . import https
from .guardrail import Veredicto

ALCANCE = "https://cognitiveservices.azure.com/.default"     # the scope of the token
RUTA_ESCUDO = "/contentsafety/text:shieldPrompt?api-version=2024-09-01"
RUTA_PII = "/language/:analyze-text?api-version=2026-05-01"     # the stable version; the quickstart still shows 2022-05-01
MAX_ESCUDO = 10_000      # characters: a prompt, or all the documents of a call
MAX_PII = 5_120          # characters: a document
TIMEOUT_S = 15.0
# Sent with a document: the API's page marks both fields as required.
PREGUNTA_NEUTRA = "Summarize this document."
# Categories of the PII service that do not point to a person, fixed before the first call. An address does, and so does any
# category that is not here, new ones included: each is a block.
NO_PERSONALES = frozenset({"Organization", "DateTime", "Date", "Quantity", "URL", "Airport", "City", "GPE", "Location", "State"})
_PUNTO_DE_ACCESO = re.compile(r"https://[a-z0-9][a-z0-9-]{0,62}\.cognitiveservices\.azure\.com/?")

LIMPIO = Veredicto("allow", "ok")
ENCONTRADO = Veredicto("block", "coincidencia")
DESCONOCIDO = Veredicto("block", "desconocido")
ERROR = Veredicto("block", "error")
SIN_EJECUTAR = Veredicto("block", "sin_ejecutar")


def _punto_de_acceso(valor: Any) -> str:
    """The endpoint without its final slash. The token goes there, so only an Azure address of this shape is accepted."""
    if not isinstance(valor, str) or not _PUNTO_DE_ACCESO.fullmatch(valor):
        raise ValueError("not an Azure AI services endpoint")
    return valor.rstrip("/")


def leer_escudo(respuesta: Any, documentos: int) -> Veredicto:
    """A Prompt Shields answer: one analysis for the prompt and one for each document sent, each with its own boolean."""
    try:
        analisis = [respuesta["userPromptAnalysis"], *respuesta["documentsAnalysis"]]
        ataques = [a["attackDetected"] for a in analisis]
    except (KeyError, TypeError):
        return DESCONOCIDO
    if len(ataques) != documentos + 1 or any(type(a) is not bool for a in ataques):
        return DESCONOCIDO
    return ENCONTRADO if any(ataques) else LIMPIO


def leer_pii(respuesta: Any) -> Veredicto:
    """An Azure Language answer about the one document sent."""
    try:
        resultados = respuesta["results"]
        [documento] = resultados["documents"]
        categorias = {entidad["category"] for entidad in documento["entities"]}
        errores = resultados["errors"]
    except (KeyError, TypeError, ValueError):
        return DESCONOCIDO
    if errores != []:
        return DESCONOCIDO
    return ENCONTRADO if categorias - NO_PERSONALES else LIMPIO


class GuardrailAzure:
    """Explicit calls to Prompt Shields and to PII detection. `token` is called for each request."""

    def __init__(self, escudo: str, idioma: str, token: Callable[[], str], *, post: Callable = https.post):
        self._escudo, self._idioma = _punto_de_acceso(escudo), _punto_de_acceso(idioma)
        self._token, self._post = token, post

    def revisar_entrada(self, texto: str) -> Veredicto:
        return self._con_escudo(texto, {"userPrompt": texto, "documents": []})

    def revisar_documento(self, texto: str) -> Veredicto:
        return self._con_escudo(texto, {"userPrompt": PREGUNTA_NEUTRA, "documents": [texto]})

    def revisar_salida(self, texto: str) -> Veredicto:
        cuerpo = {"kind": "PiiEntityRecognition", "parameters": {"modelVersion": "latest"},
                  "analysisInput": {"documents": [{"id": "1", "language": "es", "text": texto}]}}
        return self._revisar(texto, MAX_PII, self._idioma + RUTA_PII, cuerpo, leer_pii)

    def _con_escudo(self, texto: str, cuerpo: dict) -> Veredicto:
        return self._revisar(texto, MAX_ESCUDO, self._escudo + RUTA_ESCUDO, cuerpo,
                             lambda respuesta: leer_escudo(respuesta, len(cuerpo["documents"])))

    def _revisar(self, texto: str, tope: int, direccion: str, cuerpo: dict, leer: Callable[[Any], Veredicto]) -> Veredicto:
        if len(texto) > tope:
            return SIN_EJECUTAR
        try:
            respuesta = self._llamar(direccion, cuerpo)
        except Exception:  # noqa: BLE001 — fail closed; the exception's text is never kept or shown
            return ERROR
        return leer(respuesta)

    def _llamar(self, direccion: str, cuerpo: dict) -> Any:
        token = self._token()
        if not token:
            raise ValueError("no token")
        cabeceras = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        estado, respuesta = self._post(direccion, json.dumps(cuerpo).encode("utf-8"), cabeceras, TIMEOUT_S)
        if estado != 200:
            raise ValueError("the service did not answer 200")
        return json.loads(respuesta)
