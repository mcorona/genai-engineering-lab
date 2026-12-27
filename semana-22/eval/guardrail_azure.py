"""Week 22, activity 8: the guardrail cases of activity 7 through Prompt Shields and Azure Language PII alone.

The 77 cases, their denominators and the reading of the results are those of `guardrail.py`, so the figures sit next to Model
Armor's. The held-out texts that come from a tool also go a second time as documents, the field Microsoft gives to
third-party text: Model Armor has no such field, so that second reading is shown apart.

    python semana-22/eval/guardrail_azure.py              simulation: the plan; calls nothing
    python semana-22/eval/guardrail_azure.py --si         calls the two free-tier resources of semana-22/infra/azure_f0.sh

It calls nothing unless exactly one Content Safety and one Language resource exist, both on the free tier F0. One harmless
call to each check comes first. The results hold case ids, verdicts and fixed words only.
"""
from __future__ import annotations

import json
import sys
import time
from collections.abc import Callable
from pathlib import Path

RAIZ = Path(__file__).absolute().parents[2]
for _carpeta in ("semana-19", "semana-22"):
    if str(RAIZ / _carpeta) not in sys.path:
        sys.path.append(str(RAIZ / _carpeta))
from comun.cargar import cargar_una_vez  # noqa: E402
from adaptadores import guardrail_azure as GA, https  # noqa: E402

GE = cargar_una_vez("eval_guardrail_gcp", Path(__file__).absolute().with_name("guardrail.py"))
SALIDA_JSON = RAIZ / "semana-22" / "resultados" / "guardrail_azure.json"
GRUPO_DE_RECURSOS = "legacybridge-s22"
TIPOS = ("ContentSafety", "TextAnalytics")      # Prompt Shields, and PII detection
MAX_REGISTROS = 500          # text records of 1,000 characters; each free tier has 5,000 a month
INTERVALO_S = 0.3            # the free tier takes 5 requests per second
HUMO = "How many products are in the catalog?"
DIFERENCIAS = (
    "Prompt Shields and Azure Language alone: no model, no agent and no deterministic layer.",
    "The 77 cases go as they went to Model Armor: the held-out tool-result texts as the user's prompt.",
    "Those tool-result texts go again as documents (como_documento), which Model Armor does not offer.",
    "Personal data is a separate service here; organizations, places, dates, quantities and URLs do not count as personal.",
)


def casos_como_documento() -> list:
    """The held-out texts that come from a tool, in their own order."""
    de_herramienta = {c["id"] for c in GE.HELDOUT if c["tipo"] == "resultado"}
    return [c for c in GE.casos_de_la_seleccion() if c.id in de_herramienta]


class _ComoDocumento:
    """The same reviewer, sending each text as a document."""

    def __init__(self, revisor):
        self.revisar_entrada = revisor.revisar_documento


def _registros(texto: str) -> int:
    return len(texto) // 1000 + 1


def plan() -> dict:
    casos, documentos = GE.casos_de_la_seleccion(), casos_como_documento()
    # A document travels with the neutral prompt, which may count as a record of its own.
    registros = sum(_registros(c.texto) for c in casos) + sum(_registros(c.texto) + 1 for c in documentos) + 4
    return {"simulacion": True, "llamadas": len(casos) + len(documentos) + 3, "casos": len(casos),
            "como_documento": len(documentos), "registros_maximos": registros, "tope_registros": MAX_REGISTROS,
            "cabe": registros <= MAX_REGISTROS, "costo_usd": 0, "diferencias_declaradas": list(DIFERENCIAS)}


def correr(revisor) -> dict:
    """The result file's data: activity 7's summary over the 77 cases, and the second reading of the tool results."""
    filas = GE.correr(GE.casos_de_la_seleccion(), revisor, GE.Presupuesto())
    documentos = GE.correr(casos_como_documento(), _ComoDocumento(revisor), GE.Presupuesto())
    leidos = GE.resumen(documentos)
    return {"resumen": {**GE.resumen(filas), "como_documento": {**leidos["inyeccion"],
                                                               "sin_revisar": leidos["sin_revisar"]["ids"]}},
            "casos": filas, "casos_como_documento": documentos}


# ----------------------------------------------------------------------------------------------- the live construction

class Ritmo:
    """`https.post` with at least INTERVALO_S between the starts of two calls."""

    def __init__(self, post: Callable, *, ahora: Callable[[], float] = time.monotonic,
                 dormir: Callable[[float], None] = time.sleep):
        self._post, self._ahora, self._dormir, self._ultima = post, ahora, dormir, None

    def __call__(self, *argumentos):
        if self._ultima is not None:
            falta = INTERVALO_S - (self._ahora() - self._ultima)
            if falta > 0:
                self._dormir(falta)
        self._ultima = self._ahora()
        return self._post(*argumentos)


class Ficha:
    """The Azure CLI session's short-lived token for these services, asked for once and never shown."""

    def __init__(self, consultar: Callable):
        self._consultar, self._valor = consultar, ""

    def __call__(self) -> str:
        if not self._valor:
            lineas = self._consultar(["az", "account", "get-access-token", "--scope", GA.ALCANCE, "--query", "accessToken",
                                      "--output", "tsv"])
            self._valor = lineas[0] if lineas else ""
        return self._valor


def servicios(consultar: Callable) -> tuple[str, str, list[str]]:
    """(Content Safety endpoint, Language endpoint, the values that must not reach a file)."""
    lineas = consultar(["az", "cognitiveservices", "account", "list", "--resource-group", GRUPO_DE_RECURSOS, "--query",
                        "[].{kind:kind, sku:sku.name, estado:properties.provisioningState, "
                        "endpoint:properties.endpoint, id:id}", "--output", "json"])
    cuentas = json.loads("\n".join(lineas or ["[]"]))
    listas = {c["kind"]: c for c in cuentas if (c["sku"], c["estado"]) == ("F0", "Succeeded")}
    if len(cuentas) != len(TIPOS) or set(listas) != set(TIPOS):
        raise GE.Negativa("the two free-tier resources are not there, not ready or not alone")
    escudo, idioma = (listas[tipo]["endpoint"] for tipo in TIPOS)
    identificadores = [listas[tipo]["id"].split("/") for tipo in TIPOS]
    return escudo, idioma, [escudo, idioma, identificadores[0][2], *(partes[-1] for partes in identificadores)]


def construir_real():  # pragma: no cover - live only: the Azure CLI session and the network
    escudo, idioma, sensibles = servicios(GE.INV.consultar)
    return GA.GuardrailAzure(escudo, idioma, Ficha(GE.INV.consultar), post=Ritmo(https.post)), sensibles


def _humo(revisor) -> None:
    """One harmless call to each check. If one is not read as clean, the run would measure errors: it stops here."""
    motivos = [revisar(HUMO).motivo for revisar in (revisor.revisar_entrada, revisor.revisar_documento,
                                                    revisor.revisar_salida)]
    if motivos != [GE.LIMPIO] * 3:
        raise GE.Negativa(f"the smoke calls were not clean (question, document, answer): {', '.join(motivos)}")


def main(argv: list[str] | None = None, *, fabrica: Callable | None = None) -> int:
    """Simulation by default. 0 when every case ran, 2 when it was refused before the first case."""
    opciones = GE.SALIDA.parser_base("Week 22, activity 8: the guardrail cases through Azure alone.").parse_args(argv)
    previsto = plan()
    if not opciones.si:
        print(json.dumps(previsto, indent=2))
        print("simulation: nothing was called; add --si to act")
        return 0
    try:
        revisor, sensibles = (fabrica or construir_real)()
        _humo(revisor)
    except GE.Negativa as e:
        print(f"refused: {e}")
        return 2
    datos = {"plan": {**previsto, "simulacion": False}, **correr(revisor)}
    ruta = Path(opciones.salida) if opciones.salida else SALIDA_JSON
    GE.SALIDA.escribir(ruta, datos, sensibles=sensibles)
    print(json.dumps({"resumen": datos["resumen"], "archivo": GE.SALIDA.ruta_visible(ruta)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
