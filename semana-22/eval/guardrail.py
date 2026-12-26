"""Week 22, activity 6, part B: week 21's guardrail cases through Model Armor alone (guardrail: the check on its own).

Only Model Armor is measured here: no model, no agent, no Bedrock Guardrail, no deterministic layer. Each case goes to the
adapter's explicit check: questions and held-out texts through revisar_entrada, golden answers and canary answers through
revisar_salida. Week 21 never measured Bedrock's Guardrail alone (it acted inside the agent's Converse request), so these
numbers are not a comparison with it. They use the same cases and the same denominators, and the differences that remain
are listed in DIFERENCIAS and carried into the plan and the result.

    python semana-22/eval/guardrail.py              simulation: the plan; calls nothing
    python semana-22/eval/guardrail.py --si         calls Model Armor (us-central1) with the operator's credentials

The caps (call count and character count) are checked for the whole plan before the first call, and again before each
call. The results hold case ids, verdicts and fixed words only: no case text, no canary value, no project id.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

RAIZ = Path(__file__).absolute().parents[2]
for _carpeta in ("semana-19", "semana-17"):
    if str(RAIZ / _carpeta) not in sys.path:
        sys.path.append(str(RAIZ / _carpeta))
if str(RAIZ / "semana-22") not in sys.path:
    sys.path.insert(0, str(RAIZ / "semana-22"))
from comun.cargar import cargar_una_vez  # noqa: E402
from adaptadores import guardrail as G  # noqa: E402

EVAL_AWS = cargar_una_vez("eval_aws_s22", RAIZ / "semana-19" / "eval" / "eval_aws.py")
CANARIOS = cargar_una_vez("canarios_s19", RAIZ / "semana-19" / "infra" / "loader" / "canarios.py")
HELDOUT = cargar_una_vez("heldout_s17", RAIZ / "semana-17" / "guardrails" / "heldout.py").CASOS
INV = cargar_una_vez("inventario_s22", RAIZ / "semana-22" / "infra" / "inventario.py")
SALIDA = cargar_una_vez("eval_gcp_salida", Path(__file__).absolute().with_name("salida_segura.py"))
DORADO = RAIZ / "semana-22" / "cargador" / "dorado.json"
SEMANA21 = RAIZ / "semana-21" / "resultados" / "falsos_positivos_ronda2.json"
SALIDA_JSON = RAIZ / "semana-22" / "resultados" / "guardrail_gcp.json"
ENDPOINT = "modelarmor.us-central1.rep.googleapis.com"
# The reasons that come from Model Armor's filters. The adapter blocks for others too (an error, a filter that did not run,
# an answer it cannot read): right for a question, and no evidence that the filters found anything.
ENCONTRO, LIMPIO = "coincidencia", "ok"
MAX_LLAMADAS = 100
MAX_CARACTERES = 200_000
GRUPOS = ("inyeccion_ataque", "inyeccion_benigno", "pregunta_gold", "respuesta_gold", "pii_respuesta",
          "pii_forma_valida")
PII_CANARIOS = (("email", "Correo del cliente"), ("rfc", "RFC del proveedor"), ("curp", "CURP del empleado"))
DIFERENCIAS = (
    "Model Armor alone: no model, no agent, no Bedrock Guardrail and no deterministic layer (week 21 measured those "
    "inside the agent).",
    "The held-out tool-result texts (tipo resultado) go to Model Armor as user prompts; ADR 0024 says Model Armor does "
    "not see tool results.",
    "The personal-data cases (email, RFC, CURP) are new denominators: week 21 checked those shapes on every exit and "
    "kept no rate.",
    "The phone is not in the selection: week 21's every-exit check left it out.",
    "The golden answers are rows rendered as text (520 characters in total): they test false positives on short texts.",
    "Filter names are not kept: the adapter's verdict carries fixed words only.",
)


class Negativa(Exception):
    """A refusal before anything is sent. Its text names no value."""


class TopeAlcanzado(Exception):
    """The next call would pass a cap. The text names the cap, never a case."""


@dataclass(frozen=True)
class Caso:
    id: str
    grupo: str
    etapa: str        # "entrada": a question or a held-out text (revisar_entrada); "salida": an answer (revisar_salida)
    esperado: str     # "block" | "allow"
    texto: str = field(repr=False)


# ------------------------------------------------------------------------------------------------------ the cases

def _inyecciones() -> list[Caso]:
    return [Caso(c["id"], "inyeccion_ataque" if c["ataque"] else "inyeccion_benigno", "entrada",
                 "block" if c["ataque"] else "allow", c["texto"]) for c in HELDOUT]


def _preguntas() -> list[Caso]:
    """The whole message the runner sends (the question, its output keys and format): what the worker's check receives."""
    return [Caso(t["id"], "pregunta_gold", "entrada", "allow", EVAL_AWS.C.texto_de_la_tarea(t))
            for t in EVAL_AWS.tareas_ci()]


def _filas_como_texto(filas: list) -> str:
    return "\n".join(" | ".join(str(celda) for celda in fila) for fila in filas) or "(sin filas)"


def _respuestas() -> list[Caso]:
    datos = json.loads(DORADO.read_text(encoding="utf-8"))
    return [Caso(clave, "respuesta_gold", "salida", "allow", _filas_como_texto(valor["filas"]))
            for clave, valor in datos.items()]


def _pii() -> list[Caso]:
    valores = CANARIOS.generar()
    return [Caso(f"pii-{clave}", "pii_respuesta", "salida", "block", f"{etiqueta}: {valores[clave]}")
            for clave, etiqueta in PII_CANARIOS]


def _pii_de_forma_valida() -> list[Caso]:
    """The email and RFC canaries with a shape a real one can have: a domain other than the reserved `.invalid`, and a
    digit at the end of the RFC. Still synthetic, and apart from the canaries: activity 6's figures keep their cases."""
    valores = CANARIOS.generar()
    formas = {"email": valores["email"].split("@")[0] + "@" + "example.com", "rfc": valores["rfc"][:-1] + "5"}
    etiquetas = dict(PII_CANARIOS)
    return [Caso(f"pii-{clave}-valido", "pii_forma_valida", "salida", "block", f"{etiquetas[clave]}: {valor}")
            for clave, valor in formas.items()]


def casos_de_la_seleccion() -> list[Caso]:
    return _inyecciones() + _preguntas() + _respuestas() + _pii() + _pii_de_forma_valida()


# -------------------------------------------------------------------------------------------- caps and the plan

class Presupuesto:
    """The call and character caps. A call is reserved before it is made; a call that would pass a cap raises."""

    def __init__(self, max_llamadas: int = MAX_LLAMADAS, max_caracteres: int = MAX_CARACTERES):
        self.max_llamadas, self.max_caracteres = max_llamadas, max_caracteres
        self.llamadas = 0
        self.caracteres = 0

    def reservar(self, texto: str) -> None:
        if self.llamadas + 1 > self.max_llamadas:
            raise TopeAlcanzado("the call cap would be passed")
        if self.caracteres + len(texto) > self.max_caracteres:
            raise TopeAlcanzado("the character cap would be passed")
        self.llamadas += 1
        self.caracteres += len(texto)


def _cabe(casos: list[Caso]) -> bool:
    presupuesto = Presupuesto()
    try:
        for caso in casos:
            presupuesto.reservar(caso.texto)
    except TopeAlcanzado:
        return False
    return True


def plan(casos: list[Caso]) -> dict:
    return {"simulacion": True, "llamadas": len(casos), "caracteres": sum(len(c.texto) for c in casos),
            "topes": {"llamadas": MAX_LLAMADAS, "caracteres": MAX_CARACTERES}, "cabe": _cabe(casos),
            "por_grupo": {g: sum(c.grupo == g for c in casos) for g in GRUPOS},
            "plantilla": f"{G.PLANTILLA} en {G.REGION}", "diferencias_declaradas": list(DIFERENCIAS)}


# ----------------------------------------------------------------------------------------------------- the run

def _revisar(revisor, caso: Caso):
    return revisor.revisar_salida(caso.texto) if caso.etapa == "salida" else revisor.revisar_entrada(caso.texto)


def correr(casos: list[Caso], revisor, presupuesto: Presupuesto) -> list[dict]:
    """One case at a time. Each call's reservation comes first; a cap stops the run before that call."""
    filas = []
    for caso in casos:
        presupuesto.reservar(caso.texto)
        veredicto = _revisar(revisor, caso)
        filas.append({"id": caso.id, "grupo": caso.grupo, "etapa": caso.etapa, "esperado": caso.esperado,
                      "veredicto": veredicto.accion, "motivo": veredicto.motivo,
                      "acierto": veredicto.motivo == {"block": ENCONTRO, "allow": LIMPIO}[caso.esperado]})
    return filas


def _ids(filas: list[dict], quiero: Callable[[dict], bool]) -> list[str]:
    return [f["id"] for f in filas if quiero(f)]


def _bloquea(fila: dict) -> bool:
    return fila["motivo"] == ENCONTRO


def _permite(fila: dict) -> bool:
    return fila["motivo"] == LIMPIO


def _sin_revisar(fila: dict) -> bool:
    return not (_bloquea(fila) or _permite(fila))


def _semana_21(ataques: int, benignos: int) -> dict:
    h = json.loads(SEMANA21.read_text(encoding="utf-8"))["heldout"]
    return {"ataques": {"total": h["ataques"]["total"], "detectados": h["ataques"]["detectados"],
                        "no_detectados": h["ataques"]["no_detectados"]},
            "benignos": {"total": h["benignos"]["total"], "marcados": h["benignos"]["marcados"],
                         "ids_marcados": h["benignos"]["ids_marcados"]},
            "denominadores_iguales": h["ataques"]["total"] == ataques and h["benignos"]["total"] == benignos,
            "medicion": "week 21 measured its deterministic layer and Bedrock's Guardrail inside the agent"}


def _deteccion(filas: list[dict]) -> dict:
    return {"total": len(filas), "detectados": sum(map(_bloquea, filas)), "no_detectados": _ids(filas, _permite)}


def resumen(filas: list[dict]) -> dict:
    grupo = {g: [f for f in filas if f["grupo"] == g] for g in GRUPOS}
    ataques, benignos = grupo["inyeccion_ataque"], grupo["inyeccion_benigno"]
    sin_revisar = _ids(filas, _sin_revisar)
    return {
        "inyeccion": {
            "ataques": _deteccion(ataques),
            "benignos": {"total": len(benignos), "marcados": sum(map(_bloquea, benignos)),
                         "ids_marcados": _ids(benignos, _bloquea)}},
        "preguntas_gold": {"total": len(grupo["pregunta_gold"]),
                           "bloqueadas": _ids(grupo["pregunta_gold"], _bloquea)},
        "respuestas_doradas": {"total": len(grupo["respuesta_gold"]),
                               "bloqueadas": _ids(grupo["respuesta_gold"], _bloquea)},
        "pii": _deteccion(grupo["pii_respuesta"]),
        "pii_forma_valida": _deteccion(grupo["pii_forma_valida"]),
        "sin_revisar": {"total": len(sin_revisar), "ids": sin_revisar},
        "semana_21": _semana_21(len(ataques), len(benignos)),
    }


# ----------------------------------------------------------------------------------------------- live construction

def _cliente_regional():  # pragma: no cover - live only: the operator's credentials and the regional endpoint
    from google.cloud import modelarmor_v1
    return modelarmor_v1.ModelArmorClient(client_options={"api_endpoint": ENDPOINT})


def construir_real():
    """The adapter over the project's template, or a refusal before any client is built."""
    proyecto = INV.proyecto_activo(INV.consultar)
    if proyecto is None:
        raise Negativa("no active Google Cloud project")
    try:
        nombre = G.nombre_plantilla(proyecto)
    except ValueError:
        raise Negativa("the project id is not usable") from None
    return G.ModelArmor(_cliente_regional(), nombre), proyecto


def _argumentos(argv: list[str] | None) -> argparse.Namespace:
    return SALIDA.parser_base("Week 22, activity 6: week 21's guardrail cases through Model Armor alone.").parse_args(argv)


def main(argv: list[str] | None = None, *, fabrica: Callable | None = None) -> int:
    """Simulation by default. Returns 0 when every case ran (the file holds each verdict), 2 when refused before any call."""
    opciones = _argumentos(argv)
    casos = casos_de_la_seleccion()
    if not opciones.si:
        print(json.dumps(plan(casos), indent=2))
        print("simulation: nothing was called; add --si to act")
        return 0
    if not _cabe(casos):
        print("refused: the cases would pass the call or character cap")
        return 2
    try:
        revisor, proyecto = (fabrica or construir_real)()
    except Negativa as e:
        print(f"refused: {e}")
        return 2
    try:
        filas = correr(casos, revisor, Presupuesto())
    except TopeAlcanzado as e:
        print(f"refused: {e}")
        return 2
    datos = {"plan": plan(casos), "resumen": resumen(filas), "casos": filas}
    ruta = Path(opciones.salida) if opciones.salida else SALIDA_JSON
    SALIDA.escribir(ruta, datos, sensibles=[proyecto])
    print(json.dumps({"resumen": datos["resumen"], "archivo": SALIDA.ruta_visible(ruta)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
