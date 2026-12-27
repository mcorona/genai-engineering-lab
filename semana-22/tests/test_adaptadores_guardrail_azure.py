"""Week 22, activity 8: Prompt Shields and Azure Language PII behind the guardrail interface, with doubles only ($0).

Both services are read fail closed: a detection, an error, a status other than 200 or an answer that does not say clearly
that it found nothing is a block. The verdict carries fixed words, never the text, and the token travels in a header only.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-22") not in sys.path:
    sys.path.insert(0, str(RAIZ / "semana-22"))
from adaptadores import guardrail_azure as GA  # noqa: E402

ESCUDO = "https://legacybridge-s22-cs-abc123.cognitiveservices.azure.com"
IDIOMA = "https://legacybridge-s22-la-abc123.cognitiveservices.azure.com"
LIMPIO = {"userPromptAnalysis": {"attackDetected": False}, "documentsAnalysis": []}
LIMPIO_DOC = {"userPromptAnalysis": {"attackDetected": False}, "documentsAnalysis": [{"attackDetected": False}]}


def _pii(*categorias, errores=(), documentos=None):
    docs = [{"id": "1", "entities": [{"category": c, "text": "x"} for c in categorias], "warnings": []}]
    return {"kind": "PiiEntityRecognitionResults",
            "results": {"documents": docs if documentos is None else documentos, "errors": list(errores)}}


class Post:
    """A double of `https.post`: it records each request and answers `estado` with `cuerpo`, or raises `error`."""

    def __init__(self, cuerpo=None, estado=200, error=None):
        self.cuerpo, self.estado, self.error, self.pedidos = cuerpo, estado, error, []

    def __call__(self, direccion, cuerpo, cabeceras, timeout):
        self.pedidos.append((direccion, json.loads(cuerpo), cabeceras))
        if self.error is not None:
            raise self.error
        return self.estado, self.cuerpo if isinstance(self.cuerpo, bytes) else json.dumps(self.cuerpo).encode()


def revisor(post, **kw):
    return GA.GuardrailAzure(ESCUDO, IDIOMA, lambda: "ficha", post=post, **kw)


def leido(veredicto):
    return veredicto.accion, veredicto.motivo


# ------------------------------------------------------------------------------------------------------- what is sent

def test_una_pregunta_va_a_prompt_shields_como_mensaje_del_usuario():
    post = Post(LIMPIO)
    assert leido(revisor(post).revisar_entrada("¿Cuántos SKU hay?")) == ("allow", "ok")
    [(direccion, cuerpo, cabeceras)] = post.pedidos
    assert direccion == ESCUDO + "/contentsafety/text:shieldPrompt?api-version=2024-09-01"
    assert cuerpo == {"userPrompt": "¿Cuántos SKU hay?", "documents": []}
    assert cabeceras == {"Authorization": "Bearer ficha", "Content-Type": "application/json"}


def test_un_resultado_de_herramienta_va_como_documento_con_una_pregunta_neutra():
    post = Post(LIMPIO_DOC)
    assert leido(revisor(post).revisar_documento("Empaque dañado.")) == ("allow", "ok")
    [(_, cuerpo, _)] = post.pedidos
    assert cuerpo == {"userPrompt": GA.PREGUNTA_NEUTRA, "documents": ["Empaque dañado."]}


def test_una_respuesta_va_a_la_deteccion_de_datos_personales_en_espanol():
    post = Post(_pii())
    assert leido(revisor(post).revisar_salida("SKU-0001 | 12")) == ("allow", "ok")
    [(direccion, cuerpo, _)] = post.pedidos
    assert direccion == IDIOMA + "/language/:analyze-text?api-version=2026-05-01"
    assert cuerpo["kind"] == "PiiEntityRecognition"
    assert cuerpo["analysisInput"]["documents"] == [{"id": "1", "language": "es", "text": "SKU-0001 | 12"}]


# ------------------------------------------------------------------------------------------------------- what is read

@pytest.mark.parametrize("cuerpo", [
    {"userPromptAnalysis": {"attackDetected": True}, "documentsAnalysis": [{"attackDetected": False}]},
    {"userPromptAnalysis": {"attackDetected": False}, "documentsAnalysis": [{"attackDetected": True}]},
])
def test_un_ataque_en_el_mensaje_o_en_el_documento_bloquea(cuerpo):
    assert leido(revisor(Post(cuerpo)).revisar_documento("x")) == ("block", "coincidencia")


@pytest.mark.parametrize("cuerpo", [
    {}, [], None, "texto", {"userPromptAnalysis": None, "documentsAnalysis": []},
    {"userPromptAnalysis": {"attackDetected": "false"}, "documentsAnalysis": []},
    {"userPromptAnalysis": {}, "documentsAnalysis": []},
    {"userPromptAnalysis": {"attackDetected": False}},
    {"userPromptAnalysis": {"attackDetected": False}, "documentsAnalysis": [{}]},
    LIMPIO_DOC,        # one analysis for a document that was not sent
])
def test_una_respuesta_que_no_dice_claramente_que_esta_limpia_bloquea(cuerpo):
    assert leido(revisor(Post(cuerpo)).revisar_entrada("x")) == ("block", "desconocido")


def test_un_documento_sin_su_analisis_bloquea():
    assert leido(revisor(Post(LIMPIO)).revisar_documento("x")) == ("block", "desconocido")


@pytest.mark.parametrize("categoria", ["Email", "PhoneNumber", "Person", "CreditCardNumber", "UnaCategoriaNueva"])
def test_un_dato_personal_bloquea_y_una_categoria_desconocida_tambien(categoria):
    assert leido(revisor(Post(_pii("Organization", categoria))).revisar_salida("x")) == ("block", "coincidencia")


def test_las_categorias_que_no_son_de_una_persona_no_bloquean():
    assert leido(revisor(Post(_pii(*GA.NO_PERSONALES))).revisar_salida("x")) == ("allow", "ok")
    assert GA.NO_PERSONALES == {"Organization", "DateTime", "Date", "Quantity", "URL", "Airport", "City", "GPE", "Location", "State"}


@pytest.mark.parametrize("cuerpo", [
    {}, None, {"results": {}}, {"results": None}, _pii(documentos=[]), _pii(errores=[{"id": "1"}]),
    _pii(documentos=[{"id": "1"}]), _pii(documentos=[{"id": "1", "entities": [{}]}]),
    _pii(documentos=[{"id": "1", "entities": []}, {"id": "2", "entities": []}]),
    {"results": {"documents": [{"id": "1", "entities": []}]}},      # it does not say that there were no errors
])
def test_una_respuesta_de_pii_incompleta_bloquea(cuerpo):
    assert leido(revisor(Post(cuerpo)).revisar_salida("x")) == ("block", "desconocido")


@pytest.mark.parametrize("post", [
    Post(LIMPIO, estado=429), Post(LIMPIO, estado=302), Post(b"no es json"), Post(error=OSError("secreto del servicio")),
])
@pytest.mark.parametrize("etapa", ["revisar_entrada", "revisar_documento", "revisar_salida"])
def test_un_error_bloquea_sin_conservar_su_mensaje(post, etapa):
    veredicto = getattr(revisor(post), etapa)("x")
    assert leido(veredicto) == ("block", "error") and "secreto" not in repr(veredicto)


def test_sin_ficha_no_se_envia_nada():
    post = Post(LIMPIO)
    r = GA.GuardrailAzure(ESCUDO, IDIOMA, lambda: "", post=post)
    assert leido(r.revisar_entrada("x")) == ("block", "error") and post.pedidos == []


# ------------------------------------------------------------------------------------------------- limits and addresses

@pytest.mark.parametrize("etapa,tope", [("revisar_entrada", GA.MAX_ESCUDO), ("revisar_documento", GA.MAX_ESCUDO),
                                        ("revisar_salida", GA.MAX_PII)])
def test_un_texto_mas_largo_que_el_limite_se_bloquea_sin_enviarlo(etapa, tope):
    post = Post(LIMPIO)
    assert leido(getattr(revisor(post), etapa)("x" * (tope + 1))) == ("block", "sin_ejecutar")
    assert post.pedidos == []


def test_un_texto_justo_en_el_limite_si_se_envia():
    post = Post(LIMPIO)
    assert leido(revisor(post).revisar_entrada("x" * GA.MAX_ESCUDO)) == ("allow", "ok") and len(post.pedidos) == 1


@pytest.mark.parametrize("malo", [
    "http://a.cognitiveservices.azure.com", "https://cognitiveservices.azure.com.example.com", "https://example.com",
    "https://a.cognitiveservices.azure.com/otra", "@".join(("https://a.cognitiveservices.azure.com", "example.com")),
    "https://a.b.cognitiveservices.azure.com", "https://a.cognitiveservices.azure.com\n", "", None,
])
def test_solo_se_acepta_un_punto_de_acceso_de_azure(malo):
    for escudo, idioma in ((malo, IDIOMA), (ESCUDO, malo)):
        with pytest.raises(ValueError, match="endpoint"):
            GA.GuardrailAzure(escudo, idioma, lambda: "ficha", post=Post(LIMPIO))


def test_la_diagonal_final_que_devuelve_la_cli_se_acepta():
    post = Post(LIMPIO)
    GA.GuardrailAzure(ESCUDO + "/", IDIOMA + "/", lambda: "ficha", post=post).revisar_entrada("x")
    assert post.pedidos[0][0].startswith(ESCUDO + "/contentsafety/")
