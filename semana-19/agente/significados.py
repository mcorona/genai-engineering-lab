"""Week 20, activity 6 (H2, ADR 0008): the meanings of the legacy columns, from the Knowledge Base, next to the catalog.

describir_esquema returns the database catalog (the tools Lambda, information_schema). The agent then asks its
Knowledge Base for the passages that match the user's question and adds them under `significados`, each with its
source. The catalog keeps `fuente: catalogo`, so the model can tell a column that exists from what a document says
it means.

The retrieved text is untrusted input (it is data the loader wrote, but the agent must not depend on that):
- only passages of the documents the loader writes (`docs/legado_<view>.md`) are kept, and the source the model sees is
  the file name, never the bucket;
- each passage is cut to MAX_CARACTERES;
- each passage goes through the agent's guardrail with ApplyGuardrail (source INPUT). Converse's guardrail does not
  evaluate toolResult content (bedrock/latest/userguide/guardrails-use-converse-api.html, read 2026-12-02); a passage
  the guardrail intervenes on is dropped;
- the merged result then goes through week 17's sanitizer like any tool result (agente/handler.py).
If the retrieval or the guardrail fails, describir_esquema answers with the catalog alone and `estado: no_disponible`.
The log gets the exception type only, never the question.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Callable

log = logging.getLogger(__name__)

MAX_CARACTERES = 1200          # per passage
MAX_CONSULTA = 1000            # the question sent to Retrieve (POST /consultas accepts up to 1000 characters)
MAX_RESULTADOS = 10
FUENTE = re.compile(r"\As3://[a-z0-9.\-]+/docs/(legado_[a-z0-9_]+\.md)\Z")   # infra/loader/handler.py
ID_KB = re.compile(r"\A[0-9A-Za-z]{10}\Z")


def _dict(valor: Any) -> dict:
    return valor if isinstance(valor, dict) else {}


def _fragmento(resultado: Any) -> dict | None:
    resultado = _dict(resultado)
    texto = _dict(resultado.get("content")).get("text")
    uri = _dict(_dict(resultado.get("location")).get("s3Location")).get("uri")
    fuente = FUENTE.match(uri) if isinstance(uri, str) else None
    if not isinstance(texto, str) or not texto.strip() or fuente is None:
        return None
    return {"texto": texto.strip()[:MAX_CARACTERES], "fuente": f"kb:{fuente.group(1)}"}


def fragmentos(respuesta: Any) -> list[dict]:
    """The usable passages of a Retrieve response, in its order (best match first)."""
    resultados = _dict(respuesta).get("retrievalResults")
    candidatos = [_fragmento(r) for r in resultados] if isinstance(resultados, list) else []
    return [f for f in candidatos if f is not None]


def con_significados(res: dict, pregunta: str, *, buscar: Callable[[str], list[dict]]) -> dict:
    """describir_esquema's result with the meanings added. A failed catalog is returned as it came."""
    if not res.get("ok"):
        return res
    try:
        significados = {"estado": "ok", "fragmentos": buscar(pregunta)}
    except Exception as error:  # noqa: BLE001 — any failure of the Knowledge Base leaves the catalog alone
        log.warning("knowledge base not available: %s", type(error).__name__)
        significados = {"estado": "no_disponible", "fragmentos": []}
    return {**res, "fuente": "catalogo", "significados": significados}


def buscador(cliente_kb, cliente_guardrail, *, kb_id: str, resultados: int, guardrail: dict) -> Callable[[str], list[dict]]:
    """buscar(question) -> passages the guardrail let through. Configuration is checked here, once."""
    if not isinstance(kb_id, str) or not ID_KB.match(kb_id):
        raise ValueError("KB_ID is not a knowledge base id")
    if type(resultados) is not int or not 1 <= resultados <= MAX_RESULTADOS:
        raise ValueError(f"KB_RESULTADOS must be an integer from 1 to {MAX_RESULTADOS}")

    def permitido(texto: str) -> bool:
        r = cliente_guardrail.apply_guardrail(source="INPUT", content=[{"text": {"text": texto}}], **guardrail)
        return r.get("action") == "NONE"

    def buscar(pregunta: str) -> list[dict]:
        respuesta = cliente_kb.retrieve(
            knowledgeBaseId=kb_id, retrievalQuery={"text": pregunta[:MAX_CONSULTA]},
            retrievalConfiguration={"vectorSearchConfiguration": {"numberOfResults": resultados}})
        return [f for f in fragmentos(respuesta) if permitido(f["texto"])]

    return buscar
