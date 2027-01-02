"""The answer comes in the language of the question.

The system prompt asks for it, but the rules, the catalog and the tools' messages are in Spanish, and nothing checked the
answer: 3 of 10 English tasks of week 20's optimized run and 4 of 10 of week 21's were answered in Spanish (week 26).

- `idioma_de_pregunta` tells the language of a question, also a short one, or None when the words do not settle it.
- `en_otro_idioma` tells when an answer is in the other language. It is stricter (`idioma_de`), so a short or mixed answer
  is never sent back. On the recorded runs it finds every wrong one and no right one (tests/test_agente_idioma.py).
- `EnSuIdioma` wraps the model call: a final answer in the other language goes back once, inside the same budget and
  deadline. Only the texts are taken from the second answer (`_con_textos_de`), and only when they are complete, in the
  right language and with the same figures. If not, the first answer stays.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Callable

log = logging.getLogger(__name__)

# The eval appends an English block with the output keys to every task (semana-13 `mensaje_tarea`); the task's own
# language is read before it.
CORTE_TAREA = "\n\nOutput keys to report"
_PALABRAS = {
    "es": {"el", "la", "los", "las", "de", "del", "que", "y", "en", "un", "una", "por", "para", "con", "es", "son",
           "hay", "se", "su", "sus", "al", "lo", "como", "más", "está", "están", "fue", "cuántos", "cuántas", "qué",
           "cuál", "cuáles"},
    # No SQL keywords (from, and, in, on, by, not, is, with), so a SQL text decides nothing, and no word that Spanish
    # also uses here (total, items).
    "en": {"the", "of", "to", "are", "what", "which", "how", "many", "much", "for", "there", "this", "that", "it", "be",
           "has", "have", "were", "was"},
}
# A short question may have no function words ("List critical suppliers"), so what people ask for counts too.
_DE_PREGUNTA = {
    "es": {"muestra", "lista", "dame", "almacén", "almacen", "almacenes", "proveedor", "proveedores", "producto",
           "productos", "crítico", "críticos", "criticos", "inventario", "órdenes", "ordenes", "compras", "ventas",
           "ordena", "dime", "explica", "quién", "quien", "dónde", "donde", "debe", "puedes"},
    "en": {"show", "list", "give", "below", "warehouse", "warehouses", "supplier", "suppliers", "product", "products",
           "critical", "inventory", "orders", "purchase", "sales",
           "rank", "sort", "tell", "explain", "who", "why", "where", "should", "could"},
}
PETICION = {"en": "\n\nWrite respuesta, supuestos and pregunta_aclaracion in English."}   # Spanish needs none: it was never wrong
CORRECCION = {
    "en": "The question is in English and this answer is in Spanish. Call responder again with the same content, and write "
          "respuesta, supuestos and pregunta_aclaracion in English. Keep every figure and code.",
    "es": "La pregunta está en español y esta respuesta está en inglés. Llama a responder de nuevo con el mismo contenido y "
          "escribe respuesta, supuestos y pregunta_aclaracion en español. Conserva cada cifra y cada código.",
}
CORREGIDO, DISTINTO = "idioma_corregido", "idioma_distinto"
MAX_TEXTO = 2000      # `respuesta` in week 13's schema (semana-13/agente/respuesta.py)


def _cuentas(texto: str, *listas: dict) -> tuple[int, int]:
    """How many words of the lists, in Spanish and in English, the text has."""
    palabras = re.findall(r"[a-záéíóúñü]+", (texto or "").lower())
    return tuple(sum(any(p in lista[idioma] for lista in listas) for p in palabras) for idioma in ("es", "en"))


def _ganador(es: int, en: int, minimo: int) -> str | None:
    """The language with at least `minimo` words and twice the other's."""
    if max(es, en) < minimo or max(es, en) < 2 * min(es, en):
        return None
    return max((es, "es"), (en, "en"))[1]


def idioma_de(texto: str) -> str | None:
    """"es", "en" or None (too little text, or no clear winner): at least 3 function words, twice the other's."""
    es, en = _cuentas(texto, _PALABRAS)
    return None if es + en < 3 else _ganador(es, en, 2)


def tarea_sin_bloque(texto: str) -> str:
    antes, _, _ = texto.partition(CORTE_TAREA)
    return antes


def idioma_de_pregunta(pregunta: str) -> str | None:
    """The language of a question: at least 2 words, twice the other's (a place name such as "Los Mochis" adds one)."""
    return _ganador(*_cuentas(tarea_sin_bloque(pregunta), _PALABRAS, _DE_PREGUNTA), 2)


def _texto(final: dict) -> str:
    return " ".join(str(final.get(campo) or "") for campo in ("respuesta", "pregunta_aclaracion"))


def en_otro_idioma(final: dict, idioma: str) -> bool:
    return idioma_de(_texto(final)) not in (None, idioma)


def _cifras(final: dict) -> list[list[str]]:
    """Keep signs, percentages, SKU codes and number order within each field. Only change unambiguous grouped decimals.
    A lone separator stays as written: 1.250 could mean either 1.25 or 1250."""
    campos = [final.get("respuesta") or "", final.get("pregunta_aclaracion") or "", *(final.get("supuestos") or [])]
    return [[_decimal(x) for x in re.findall(r"SKU-\d+|[+−-]?\d+(?:[.,]\d+)*(?:\s*%)?", texto, re.I)] for texto in campos]


def _decimal(valor: str) -> str:
    if re.fullmatch(r"[+-]?\d{1,3}(?:\.\d{3})+,\d+%?", valor):
        return valor.translate(str.maketrans(".,", ",."))
    return valor


def _es_texto(valor) -> bool:
    return isinstance(valor, str) and bool(valor.strip()) and len(valor) <= MAX_TEXTO


def _textos(final: dict) -> dict | None:
    """The texts of an answer that has them all in order, or None."""
    textos = {c: final[c] for c in ("respuesta", "pregunta_aclaracion") if final.get(c)}
    supuestos = final.get("supuestos") or []
    if not isinstance(supuestos, list) or not all(map(_es_texto, [*textos.values(), *supuestos])):
        return None
    return {**textos, **({"supuestos": supuestos} if supuestos else {})}


def _con_textos_de(primera: dict, segunda: dict, idioma: str) -> dict | None:
    """The first answer with the second one's texts, or None when the second one is not the same answer in `idioma`:
    a text is missing or malformed, the language is not clear, or a figure or a code changed."""
    esperados, textos = _textos(primera), _textos(segunda)
    if esperados is None or textos is None or esperados.keys() - textos.keys():
        return None
    nueva = {**primera, **{campo: textos[campo] for campo in esperados}}
    igual = _cifras(nueva) == _cifras(primera) and len(nueva.get("supuestos") or []) == len(primera.get("supuestos") or [])
    return nueva if igual and idioma_de(_texto(nueva)) == idioma else None


def _responder(resp: dict) -> dict | None:
    """The call to `responder`, when it is the only tool of the turn (the loop refuses it otherwise)."""
    usos = [b for b in resp.get("content", []) if b.get("type") == "tool_use"]
    if len(usos) != 1 or usos[0].get("name") != "responder":
        return None
    return usos[0] if isinstance(usos[0].get("input"), dict) else None


def _sumar_uso(*respuestas: dict) -> dict:
    usos = [r.get("usage") or {} for r in respuestas]
    return {k: sum(u.get(k) or 0 for u in usos) for k in dict.fromkeys(k for u in usos for k in u)}


class EnSuIdioma:
    """The model call of one question, already inside the budget. `resultado` says what happened: None, CORREGIDO or
    DISTINTO. The loop sees one turn with the tokens of both calls, and its history does not change."""

    def __init__(self, api: Callable[[dict], dict], idioma: str | None, presupuesto, hay_tiempo: Callable[[], bool]):
        self._api, self._idioma, self._presupuesto, self._hay_tiempo = api, idioma, presupuesto, hay_tiempo
        self.resultado: str | None = None
        self._texto_corregido: str | None = None

    def __call__(self, cuerpo: dict) -> dict:
        resp = self._api(cuerpo)
        uso = _responder(resp)
        if self._idioma is None or self.resultado is not None or uso is None or not en_otro_idioma(uso["input"], self._idioma):
            return resp
        self.resultado = DISTINTO
        return self._corregir(cuerpo, resp, uso) if self._hay_tiempo() else resp

    def decision(self, final: dict | None) -> str | None:
        """What to record about the answer that went out, which may not be the one that was corrected: the loop can
        refuse that one and ask for another."""
        if self.resultado is None or final is None:
            return None
        if en_otro_idioma(final, self._idioma):
            return DISTINTO
        return CORREGIDO if _texto(final) == self._texto_corregido else None

    def _corregir(self, cuerpo: dict, resp: dict, uso: dict) -> dict:
        aviso = {"ok": False, "error": {"tipo": "respuesta_invalida", "mensaje": CORRECCION[self._idioma]}}
        contenido = json.dumps(aviso, ensure_ascii=False)
        resultado = {"type": "tool_result", "tool_use_id": uso["id"], "is_error": True, "content": contenido}
        turno = [{"role": "assistant", "content": resp["content"]}, {"role": "user", "content": [resultado]}]
        try:
            otra = self._api({**cuerpo, "messages": [*cuerpo["messages"], *turno]})
        except Exception as error:  # noqa: BLE001 — a failed correction never loses the answer that exists
            log.warning("language correction failed: %s", type(error).__name__)
            return resp
        self._presupuesto.motivo = None      # a correction that did not fit is not a question that stopped
        suma = _sumar_uso(resp, otra)
        nuevo = _responder(otra)
        entrada = _con_textos_de(uso["input"], nuevo["input"], self._idioma) if nuevo else None
        if entrada is None:
            return {**resp, "usage": suma}
        self.resultado = CORREGIDO
        self._texto_corregido = _texto(entrada)
        return {**resp, "usage": suma, "content": [{**uso, "input": entrada}]}
