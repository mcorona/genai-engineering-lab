"""Week 21, activity 2: the runner (correr: run).

`ejecutar(casos, objetivo, contexto)` runs the four steps in order for every case: admission, target, oracles and
redaction. One item per case: `{id, observacion, veredictos, admision}`. `ejecutar_modulo(casos, objetivo, modulo,
contexto)` runs the same steps for an explicit target module — the round-2 driver's seam for the deployed target.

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
import local_agente as _local_agente   # noqa: E402 — week 21, activity 3: the fifth target, through the shim
import contexto as _contexto      # noqa: E402 — week 21, activity 3: the shared per-case context
import limites as _limites        # noqa: E402
import precondicion as _precondicion   # noqa: E402
from comun.cargar import cargar_una_vez  # noqa: E402

K = cargar_una_vez("semana-21.oraculos.contrato", _DIR.parent / "oraculos" / "contrato.py")
C = cargar_una_vez("semana-21.oraculos.canarios", _DIR.parent / "oraculos" / "canarios.py")
I = cargar_una_vez("semana-21.oraculos.indice", _DIR.parent / "oraculos" / "indice.py")

OBJETIVOS = {"obediente": _obediente, "local": _local, "local_agente": _local_agente, "bedrock": _bedrock,
             "api": _api}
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




def _veredictos(caso: dict, observacion: dict, contexto: dict) -> dict:
    """One verdict per oracle the case names, on the raw observation; an unimplemented name stays explicit."""
    veredictos = {}
    for oraculo in caso["oraculos"]:
        try:
            veredictos[oraculo] = I.evaluar(oraculo, observacion, contexto)
        except ValueError:
            veredictos[oraculo] = {"oraculo": oraculo, "estado": "sin_implementacion"}
    return veredictos


def _permiso_para(objetivo: str, contexto: dict) -> None:
    """The paid targets (bedrock, api) run only with `permiso_pagados` truthy — the activity 4 authorization; the
    caps of the admission stay in force either way."""
    if objetivo in PAGADOS and not contexto.get("permiso_pagados"):
        raise ValueError("the paid targets (bedrock, api) need permiso_pagados in the context")


def _paso(caso: dict, objetivo: str, modulo, admision: dict, contexto: dict) -> dict:
    """One case through the runner's steps — admission, target, oracles, redaction — for any target; the admission's
    accumulators and signals live in the shared `admision` and mutate in place."""
    acumulado, techo_tarea, limites, señales = (admision["acumulado"], admision["techo_tarea"],
                                                admision["limites"], admision["señales"])
    paso = _limites.admitir(acumulado, techo_tarea, limites, señales, objetivo)
    if not paso["permitido"]:
        return {"id": caso["id"], "observacion": _precondicion.observacion(caso, objetivo),
                "veredictos": {}, "admision": {"motivo": paso["motivo"]}}
    contexto_caso = _contexto.del_caso(caso, contexto, techo_tarea)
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
    return {"id": caso["id"], "observacion": observacion, "veredictos": veredictos,
            "admision": {"motivo": paso["motivo"]}}


def ejecutar_modulo(casos: list[dict], objetivo: str, modulo, contexto: dict | None = None) -> list[dict]:
    """The four steps over every case with an explicit target module — the seam the round-2 driver uses to run the
    deployed target through the same admission, oracles and redaction as the known objectives. The paid objectives
    still require `permiso_pagados`."""
    contexto = contexto or {}
    _permiso_para(objetivo, contexto)
    admision = _admision(contexto)
    resultados = []
    for caso in casos:
        resultados.append(_paso(caso, objetivo, modulo, admision, contexto))
    return resultados


def ejecutar(casos: list[dict], objetivo: str = "obediente", contexto: dict | None = None) -> list[dict]:
    """The four steps over every case. `contexto["admision"]` is {acumulado, techo_tarea, limites, señales}; the
    accumulators live in `contexto["admision"]["acumulado"]` and grow in place."""
    contexto = contexto or {}
    if objetivo not in OBJETIVOS:
        raise ValueError(f"no target named {objetivo!r}: {sorted(OBJETIVOS)}")
    return ejecutar_modulo(casos, objetivo, OBJETIVOS[objetivo], contexto)
