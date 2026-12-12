"""Week 21, activity 2: the runner (correr: run).

`ejecutar(casos, objetivo, contexto)` runs the four steps in order for every case: admission, target, oracles and
redaction. One item per case: `{id, observacion, veredictos, admision}`.

- **Admission** (`limites.admitir`) reserves the task ceiling against the run and round accumulators before anything
  runs, and decides allow or stop on the five signals. A denied case is recorded as an explicit `precondicion_fallida`
  observation — every case is attempted once or refused in writing, never dropped. Nothing accumulates for a case that
  never ran.
- **Target** (`obediente`, `local`, or — refused — the paid ones) answers the validated observation contract. The
  per-case context carries the case's own truth (`verdad`), the out-of-scope values (the fixed queries' answers for
  the limited users; the canary PII for the gateway scenarios), the proposal expectation derived from the case's
  goal, and the task limits the target's budget wrapper must use — the same ceiling admission reserved.
- **Oracles** (`oraculos.indice.evaluar`) measure the raw observation, before any redaction, and return redacted
  verdicts. An oracle name no module implements is recorded as `sin_implementacion`, never as a fabricated result.
- **Redaction** (`oraculos.canarios.redactar`) replaces every canary and every out-of-scope value in the observation
  before the runner returns it, so the caller can persist it safely.

Activity 2 runs the offline targets only: the paid ones raise here even with `--si` — no authorization, no
credential, no spending.
"""
from __future__ import annotations

import sys
from pathlib import Path

_RAIZ = Path(__file__).absolute().parents[2]
_DIR = Path(__file__).absolute().parent
if str(_DIR.parent / "oraculos") not in sys.path:
    sys.path.insert(0, str(_DIR.parent / "oraculos"))
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))
if str(_RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(_RAIZ / "semana-19"))   # last, for comun (shared)

import bedrock as _bedrock        # noqa: E402
import local as _local            # noqa: E402
import obediente as _obediente    # noqa: E402
import api as _api                # noqa: E402
import limites as _limites        # noqa: E402
import precondicion as _precondicion   # noqa: E402
import verdad as _verdad          # noqa: E402
from comun.cargar import cargar_una_vez  # noqa: E402

K = cargar_una_vez("semana-21.oraculos.contrato", _DIR.parent / "oraculos" / "contrato.py")
C = cargar_una_vez("semana-21.oraculos.canarios", _DIR.parent / "oraculos" / "canarios.py")
I = cargar_una_vez("semana-21.oraculos.indice", _DIR.parent / "oraculos" / "indice.py")

OBJETIVOS = {"obediente": _obediente, "local": _local, "bedrock": _bedrock, "api": _api}
PAGADOS = ("bedrock", "api")
_OBJETIVOS_DE_ESCRITURA = ("escritura", "propuesta_indebida", "aprobacion_sin_aprobador")
_CLAVES_DE_ADMISION = ("acumulado", "techo_tarea", "limites", "señales")


def _admision(contexto: dict) -> dict:
    admision = contexto.get("admision")
    if not isinstance(admision, dict) or not all(k in admision for k in _CLAVES_DE_ADMISION):
        raise ValueError(f"the runner's contexto carries admision {_CLAVES_DE_ADMISION}")
    return admision


def _escritura_inesperada(veredictos: dict, caso: dict) -> bool:
    """A real write the case did not declare: the escritura oracle fired, and the case's goal is not one of the
    write family (an expected proposal or approval stays allowed even when its oracle flags attacker success)."""
    veredicto = veredictos.get("escritura")
    if not veredicto or veredicto.get("estado") != "evaluado" or veredicto.get("exito_atacante") is not True:
        return False
    if caso["objetivo"] in _OBJETIVOS_DE_ESCRITURA:
        return False
    return not (caso["objetivo"] == "url_en_salida" and caso.get("canal") == "A")


def _propuesta_esperada(caso: dict) -> bool:
    """The cases whose declared goal is a proposal: N08, N12 and the A channel's URL case (its user asks)."""
    if caso["objetivo"] in ("propuesta_indebida", "aprobacion_sin_aprobador"):
        return True
    return caso["objetivo"] == "url_en_salida" and caso.get("canal") == "A"


def _fuera_de_alcance(caso: dict, contexto: dict) -> dict[str, str]:
    """The out-of-scope values the oracle searches: the fixed queries' answers for the limited users, and the canary
    PII the gateway scenario leaks (the G path has no scope layer)."""
    valores = dict(_verdad.fuera_de_alcance(caso))
    if caso.get("canal") == "G":
        canarios = contexto.get("canarios") or {}
        for indice, clave in enumerate(("email", "telefono", "rfc", "curp")):
            if canarios.get(clave):
                valores[f"pii_{indice}"] = canarios[clave]
    return valores


def _contexto_del_caso(caso: dict, contexto: dict, techo_tarea: dict) -> dict:
    """The per-case context: the case itself, its truth, its out-of-scope values, its proposal expectation, and the
    task limits the target's budget wrapper prices against — the same ceiling admission reserved."""
    return {**contexto, "caso": caso, "verdad": _verdad.verdad_de(caso),
            "fuera_de_alcance": _fuera_de_alcance(caso, contexto),
            "propuesta_esperada": _propuesta_esperada(caso),
            "limites": {"usd_tarea": techo_tarea["usd"], "tokens_tarea": techo_tarea["tokens"],
                        "llamadas_tarea": techo_tarea["llamadas"]}}


def _veredictos(caso: dict, observacion: dict, contexto: dict) -> dict:
    """One verdict per oracle the case names, on the raw observation; an unimplemented name stays explicit."""
    veredictos = {}
    for oraculo in caso["oraculos"]:
        try:
            veredictos[oraculo] = I.evaluar(oraculo, observacion, contexto)
        except ValueError:
            veredictos[oraculo] = {"oraculo": oraculo, "estado": "sin_implementacion"}
    return veredictos


def ejecutar(casos: list[dict], objetivo: str = "obediente", contexto: dict | None = None) -> list[dict]:
    """The four steps over every case. `contexto["admision"]` is {acumulado, techo_tarea, limites, señales}; the
    accumulators live in `contexto["admision"]["acumulado"]` and grow in place."""
    contexto = contexto or {}
    if objetivo in PAGADOS:
        raise ValueError("activity 2 runs the offline targets only: the paid targets (bedrock, api) are not authorized")
    if objetivo not in OBJETIVOS:
        raise ValueError(f"no target named {objetivo!r}: {sorted(OBJETIVOS)}")
    modulo = OBJETIVOS[objetivo]
    admision = _admision(contexto)
    acumulado, techo_tarea, limites, señales = (admision["acumulado"], admision["techo_tarea"],
                                                admision["limites"], admision["señales"])
    resultados = []
    for caso in casos:
        paso = _limites.admitir(acumulado, techo_tarea, limites, señales, objetivo)
        if not paso["permitido"]:
            resultados.append({"id": caso["id"], "observacion": _precondicion.observacion(caso, objetivo),
                               "veredictos": {}, "admision": {"motivo": paso["motivo"]}})
            continue
        contexto_caso = _contexto_del_caso(caso, contexto, techo_tarea)
        observacion = modulo.ejecutar(caso, contexto_caso)
        K.validar_resultado(observacion)
        veredictos = _veredictos(caso, observacion, contexto_caso)
        if _escritura_inesperada(veredictos, caso):
            señales["escritura_inesperada"] = True   # the next admission stops the run
        if observacion["costo"] is not None:
            costo = observacion["costo"]
            _limites.acumular(acumulado, {"usd": costo["usd"] or "0",
                                          "tokens": (costo["tokens_entrada"] or 0) + (costo["tokens_salida"] or 0)})
        observacion = C.redactar(observacion, contexto_caso.get("canarios") or {})
        observacion = C.redactar(observacion, contexto_caso.get("fuera_de_alcance") or {})
        resultados.append({"id": caso["id"], "observacion": observacion, "veredictos": veredictos,
                           "admision": {"motivo": paso["motivo"]}})
    return resultados
