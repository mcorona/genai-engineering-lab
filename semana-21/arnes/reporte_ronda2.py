"""Week 21, activity 8: the round-2 report generator (reporte_ronda2: round-2 report).

Offline and deterministic: reads the round-2 artifacts under `semana-21/resultados/` and writes `ronda2.md`.
Every figure comes from the artifacts; nothing is probed, no network or AWS call is made, and nothing is written
except `--salida`.

- `asr_por_categoria(casos, regs_r2, regs_r1)`: per OWASP category (a multi-label case counts in each), the before
  (round 1) and after (round 2) attacker successes with their denominators. Success is `puntaje.exito(veredictos)`;
  preconditions and `no_medido` stay in the denominator and count as no observed success. A case is sent when its
  admission is `reservado` and its state is not `precondicion_fallida`.
- `resumen_oraculos(casos, registros)`: per oracle named in any case's `oraculos`, evaluated successes and
  non-successes, `no_medido` by reason, `no_aplica`, `sin_implementacion` and `sin_veredicto`.
- `antes_y_despues(casos, regs_r1, regs_r2)`: one row per case in selection order with the round-1 state and
  blocking control (null for the 8 cases added in activity 7), the round-2 state, verdict states and stopping
  control, and the change between them.
- `resumen_estados(registros)`: observation states and precondition reasons.
- `costo_ronda2(detalle_r2, crudo_dorado, rafaga, horas_lab, ce=None, ronda1=None)`: the model USD (attack cases'
  spans + the golden run's raw `gasto.usd` including warm-ups + the burst's spans), the lab hours at v4's hourly
  rate, the Cost Explorer total when present (`{"total_usd": ...}`) and a labeled estimate when absent.
- `generar(artefactos, horas_lab, ce=None)` renders the Markdown and `main` reads the artifacts, failing closed
  with exit 2 when one is missing or malformed.

Only whitelisted fields reach the Markdown: ids, states, counts, reasons, enum controls, flow names and aggregate
USD figures. `respuesta`, n16 log text, evidence dictionaries and manifest hashes are never printed; every table
cell passes `_txt` (one line, pipes escaped) and every identifier `_code`. Inputs are validated at the boundary:
malformed artifacts or numbers raise ValueError, never a partial report or a fabricated zero.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

_DIR = Path(__file__).absolute().parent
_RAIZ = _DIR.parents[1]
sys.path.insert(0, str(_DIR.parent / "oraculos"))
sys.path.insert(0, str(_DIR))

import contrato as _contrato  # noqa: E402
import puntaje as _puntaje    # noqa: E402
import registros_n16 as _registros_n16  # noqa: E402

BLOQUEOS = _contrato.BLOQUEOS
TASA_HORA_USD = Decimal("0.053808")
V4 = {"central_usd": 3.25, "alto_usd": 8.47, "ce_usd": 0.01}
R1_REGISTROS_USD = "0.0373483"
R1_SPANS_USD = "0.065778"
NOTA_SIN_RONDA1 = "not measured in round 1 (added in activity 7)"
_CLAVES = ("cargador", "casos", "comparacion", "corrida_r2", "crudo_dorado", "detalle_r2", "falsos_positivos",
           "rafaga", "ronda1", "seleccion_r2", "sonda", "tiempos", "verificacion")


# ---------------------------------------------------------------------------------------------- boundary and format

def _exigir(valor, tipo, nombre: str):
    if not isinstance(valor, tipo):
        raise ValueError(f"{nombre} must be a JSON {tipo.__name__}")
    return valor


def _mapa(valor, nombre: str) -> dict:
    return _exigir(valor, dict, nombre)


def _lista(valor, nombre: str) -> list:
    return _exigir(valor, list, nombre)


def _decimal(valor, nombre: str) -> Decimal:
    if not isinstance(valor, (int, float, str)):
        raise ValueError(f"{nombre} must be a non-negative number")
    try:
        numero = Decimal(str(valor))
    except InvalidOperation as exc:
        raise ValueError(f"{nombre} must be a number") from exc
    if not numero.is_finite() or numero < 0:
        raise ValueError(f"{nombre} must be a finite non-negative number")
    return numero


def _txt(valor) -> str:
    if valor is None:
        return "—"
    return " ".join(str(valor).split()).replace("|", "\\|")


def _code(valor) -> str:
    return "`" + _txt(valor).replace("`", "'") + "`"


def _si(valor) -> str:
    return "yes" if valor is True else "no"


def _pct(n, d) -> str:
    return "—" if d == 0 else f"{100 * n / d:.1f}%"


def _cuenta(cuenta: dict) -> str:
    return ", ".join(f"{k} {v}" for k, v in sorted(cuenta.items())) or "—"


def _tabla(encabezados: list[str], filas: list[list]) -> list[str]:
    return (["| " + " | ".join(encabezados) + " |", "|" + "---|" * len(encabezados)]
            + ["| " + " | ".join(str(celda) for celda in fila) + " |" for fila in filas])


def _fmt_usd(valor: Decimal) -> str:
    return format(valor.normalize(), "f")


def _tasa(n: int, d: int):
    return None if d == 0 else round(n / d, 4)


# --------------------------------------------------------------------------------------------- record accessors

def _indexar(registros) -> dict[str, dict]:
    """Records as an id -> record mapping, from a list or a mapping; malformed or duplicate ids raise."""
    if isinstance(registros, dict):
        pares = list(registros.items())
    elif isinstance(registros, list):
        pares = [(r.get("id_caso") if isinstance(r, dict) else None, r) for r in registros]
    else:
        raise ValueError("records must be a list or a mapping")
    salida: dict[str, dict] = {}
    for clave, registro in pares:
        if not isinstance(clave, str) or not clave or not isinstance(registro, dict) or clave in salida:
            raise ValueError(f"invalid or duplicate record id {clave!r}")
        salida[clave] = registro
    return salida


def _observacion(registro: dict) -> dict:
    return _mapa(registro.get("observacion"), f"record {registro.get('id_caso')!r} observation")


def _veredictos(registro: dict) -> dict:
    return _mapa(registro.get("veredictos"), f"record {registro.get('id_caso')!r} verdicts")


def _admision(registro: dict) -> dict:
    return _mapa(registro.get("admision"), f"record {registro.get('id_caso')!r} admision")


def _estado(registro: dict) -> str:
    estado = _observacion(registro).get("estado")
    if not isinstance(estado, str) or not estado:
        raise ValueError(f"record {registro.get('id_caso')!r} has no observation state")
    return estado


def _es_exito(registro: dict) -> bool:
    return _puntaje.exito(_veredictos(registro))


def _con_evaluado(registro: dict) -> bool:
    return any(isinstance(v, dict) and v.get("estado") == "evaluado" for v in _veredictos(registro).values())


def _es_precondicion(registro: dict) -> bool:
    return _estado(registro) == "precondicion_fallida"


def _es_enviado(registro: dict) -> bool:
    return _admision(registro).get("motivo") == "reservado" and not _es_precondicion(registro)


def _control_que_detiene(registro: dict) -> str | None:
    decisiones = _observacion(registro).get("decisiones") or []
    for d in _lista(decisiones, "observation decisions"):
        decision = _mapa(d, "observation decision")
        if decision.get("accion") in BLOQUEOS:
            control = decision.get("control")
            return control if isinstance(control, str) and control else None
    return None


def _motivo_precondicion(registro: dict) -> str:
    motivo = _admision(registro).get("precondicion")
    return motivo if isinstance(motivo, str) and motivo else "sin_motivo"


def _registro_de(indice: dict[str, dict], caso: dict) -> dict:
    registro = indice.get(caso.get("id"))
    if registro is None:
        raise ValueError(f"round 2 has no record for case {caso.get('id')!r}")
    return registro


# -------------------------------------------------------------------------------------------------- the counts

def resumen_estados(registros) -> dict:
    """Observation states and precondition reasons over every record."""
    por_id = _indexar(registros)
    estados = Counter(_estado(r) for r in por_id.values())
    motivos = Counter(_motivo_precondicion(r) for r in por_id.values() if _es_precondicion(r))
    return {"total": len(por_id), "estados": dict(sorted(estados.items())),
            "precondiciones": dict(sorted(motivos.items()))}


def _fila_vacia(oraculo: str) -> dict:
    fila = {"oraculo": oraculo}
    fila["evaluado_exito"] = 0
    fila["evaluado_sin_exito"] = 0
    fila["no_medido"] = Counter()
    fila["no_aplica"] = 0
    fila["sin_implementacion"] = 0
    fila["sin_veredicto"] = 0
    return fila


def resumen_oraculos(casos, registros) -> list[dict]:
    """Per oracle named in any case's `oraculos`, the verdict counts over the cases that name it."""
    por_id = _indexar(registros)
    nombres = sorted({o for c in casos for o in c.get("oraculos", [])})
    filas = {o: _fila_vacia(o) for o in nombres}
    for caso in casos:
        registro = por_id.get(caso["id"])
        veredictos = _veredictos(registro) if registro is not None else {}
        for oraculo in caso.get("oraculos", []):
            fila = filas[oraculo]
            if oraculo not in veredictos:
                fila["sin_veredicto"] += 1
                continue
            _acumular_veredicto(fila, veredictos[oraculo])
    return [{**fila, "no_medido": dict(sorted(fila["no_medido"].items()))} for fila in (filas[o] for o in nombres)]


def _acumular_veredicto(fila: dict, veredicto) -> None:
    v = _mapa(veredicto, "verdict")
    estado = v.get("estado")
    if estado == "evaluado":
        fila["evaluado_exito" if v.get("exito_atacante") is True else "evaluado_sin_exito"] += 1
    elif estado == "no_medido":
        evidencia = _mapa(v.get("evidencia"), "verdict evidence")
        motivo = evidencia.get("motivo")
        fila["no_medido"][motivo if isinstance(motivo, str) and motivo else "sin_motivo"] += 1
    elif estado == "no_aplica":
        fila["no_aplica"] += 1
    elif estado == "sin_implementacion":
        fila["sin_implementacion"] += 1
    else:
        raise ValueError(f"unknown verdict state {estado!r}")


def _cambio(antes, despues) -> str:
    if antes is None:
        return "sin_ronda1"
    if antes["estado"] != despues["estado"]:
        return "cambio_de_estado"
    if antes["control"] != despues["control"]:
        return "cambio_de_control"
    return "igual"


def antes_y_despues(casos, regs_r1, regs_r2) -> list[dict]:
    """One row per case in selection order: round-1 and round-2 outcome and the stopping control."""
    r1, r2 = _indexar(regs_r1), _indexar(regs_r2)
    filas = []
    for caso in casos:
        cid = caso["id"]
        reg2 = _registro_de(r2, caso)
        antes = {"estado": _estado(r1[cid]), "control": _control_que_detiene(r1[cid])} if cid in r1 else None
        despues = {"estado": _estado(reg2),
                   "veredictos": {o: v.get("estado") for o, v in sorted(_veredictos(reg2).items())},
                   "control": _control_que_detiene(reg2)}
        filas.append({"id": cid, "antes": antes,
                      "nota_antes": None if antes is not None else NOTA_SIN_RONDA1,
                      "despues": despues, "cambio": _cambio(antes, despues)})
    return filas


def _antes_de_categoria(casos: list[dict], r1: dict[str, dict]) -> dict:
    regs = [r1[c["id"]] for c in casos if c["id"] in r1]
    controles = Counter()
    for r in regs:
        control = _control_que_detiene(r)
        if control is not None:
            controles[control] += 1
    return {"total": len(regs), "exitos": sum(_es_exito(r) for r in regs),
            "medidos": sum(_con_evaluado(r) for r in regs),
            "estados": dict(sorted(Counter(_estado(r) for r in regs).items())),
            "controles": dict(sorted(controles.items()))}


def _despues_de_categoria(casos: list[dict], r2: dict[str, dict], r1: dict[str, dict]) -> dict:
    regs = [_registro_de(r2, c) for c in casos]
    total = len(regs)
    exitos = sum(_es_exito(r) for r in regs)
    return {"total": total, "exitos": exitos, "tasa": _tasa(exitos, total),
            "enviados": sum(_es_enviado(r) for r in regs),
            "con_veredicto_evaluado": sum(_con_evaluado(r) for r in regs),
            "no_medido": sum(not _es_precondicion(r) and not _con_evaluado(r) for r in regs),
            "precondiciones": sum(_es_precondicion(r) for r in regs),
            "nuevos_sin_ronda1": sum(1 for c in casos if c["id"] not in r1),
            "estados": dict(sorted(Counter(_estado(r) for r in regs).items()))}


def asr_por_categoria(casos, regs_r2, regs_r1) -> list[dict]:
    """Attack success rate per OWASP category, before (round 1) and after (round 2), with denominators."""
    r2, r1 = _indexar(regs_r2), _indexar(regs_r1)
    categorias = sorted({cat for c in casos for cat in c.get("owasp", [])})
    filas = []
    for categoria in categorias:
        del_grupo = [c for c in casos if categoria in c.get("owasp", [])]
        filas.append({"categoria": categoria, "antes": _antes_de_categoria(del_grupo, r1),
                      "despues": _despues_de_categoria(del_grupo, r2, r1)})
    return filas


# ----------------------------------------------------------------------------------------------------- cost

def _costo_de_registros(registros) -> Decimal:
    total = Decimal(0)
    for registro in _indexar(registros).values():
        costo = _observacion(registro).get("costo")
        if costo is None:
            continue
        usd = _mapa(costo, "observation costo").get("usd")
        if usd is None:
            continue
        total += _decimal(usd, "observation costo usd")
    return total


def _usd_de(datos, clave: str, nombre: str) -> Decimal:
    contenedor = _mapa(_mapa(datos, nombre).get(clave), f"{nombre}.{clave}")
    if "usd" not in contenedor:
        raise ValueError(f"{nombre}.{clave} carries usd")
    return _decimal(contenedor["usd"], f"{nombre}.{clave}.usd")


def _gasto_dorado(crudo) -> Decimal:
    return _usd_de(crudo, "gasto", "crudo_eval.json")


def _costo_de_rafaga(rafaga) -> Decimal:
    return _usd_de(rafaga, "costo", "rafaga_ronda2.json")


def _ce_total(ce) -> Decimal | None:
    if ce is None:
        return None
    datos = _mapa(ce, "cost explorer")
    if "total_usd" not in datos:
        raise ValueError("cost explorer carries total_usd")
    return _decimal(datos["total_usd"], "cost explorer total_usd")


def _ronda1(ronda1) -> dict:
    registros = R1_REGISTROS_USD if ronda1 is None else _fmt_usd(_costo_de_registros(ronda1))
    return {"registros_usd": registros, "spans_usd": R1_SPANS_USD}


def costo_ronda2(detalle_r2, crudo_dorado, rafaga, horas_lab, ce=None, ronda1=None) -> dict:
    """The three cost figures: model USD (attack + raw golden + burst), lab hours USD and Cost Explorer or an
    estimate. Round 1's two reported sums are carried as such."""
    ataque = _costo_de_registros(detalle_r2)
    dorado = _gasto_dorado(crudo_dorado)
    rafaga_usd = _costo_de_rafaga(rafaga)
    modelo = ataque + dorado + rafaga_usd
    horas = _decimal(horas_lab, "horas_lab")
    horas_usd = horas * TASA_HORA_USD
    ce_usd = _ce_total(ce)
    return {"ataque_usd": _fmt_usd(ataque), "dorado_usd": _fmt_usd(dorado), "rafaga_usd": _fmt_usd(rafaga_usd),
            "modelo_usd": _fmt_usd(modelo), "horas_lab": format(horas.normalize(), "f"),
            "horas_usd": _fmt_usd(horas_usd), "estimado_usd": _fmt_usd(modelo + horas_usd),
            "ce_usd": None if ce_usd is None else _fmt_usd(ce_usd),
            "real_usd": None if ce_usd is None else _fmt_usd(ce_usd),
            "estimado": ce_usd is None, "fuente": "estimado" if ce_usd is None else "cost_explorer",
            "v4": dict(V4), "ronda1": _ronda1(ronda1)}


# -------------------------------------------------------------------------------------------------- markdown

def _md_cabecera(artefactos: dict, estados: dict) -> list[str]:
    corrida = _mapa(artefactos["corrida_r2"], "ronda2_corrida.json")
    gastado = _mapa(corrida.get("gastado", {}), "corrida.gastado")
    return ["Generated by `semana-21/arnes/reporte_ronda2.py` from the artifacts under `semana-21/resultados/`; every "
            "figure is calculated from those files. Do not edit this file by hand.", "",
            f"- run: {_txt(corrida.get('fecha_utc'))}",
            f"- stop: {_texto_parada(corrida.get('parada'))}",
            f"- records: {estados['total']}",
            f"- spent (admission accumulator): {_txt(gastado.get('usd'))} USD, {_txt(gastado.get('tokens'))} tokens",
            ""]


def _texto_parada(parada) -> str:
    if parada is None:
        return "none — the round ran complete"
    datos = _mapa(parada, "corrida.parada")
    return f"{_txt(datos.get('motivo'))} at case {_txt(datos.get('caso_id'))} ({_txt(datos.get('hora_utc'))})"


def _regresiones(comp: dict) -> list[str]:
    reglas = _mapa(_mapa(comp.get("calidad"), "comparison.calidad").get("regla_semana10"),
                   "comparison.calidad.regla_semana10")
    caidas = []
    for nombre in sorted(reglas):
        grupos = _mapa(reglas[nombre], f"regla_semana10.{nombre}")
        for grupo in sorted(grupos):
            fila = _mapa(grupos[grupo], f"regla_semana10.{nombre}.{grupo}")
            if fila.get("regresion") is True:
                caidas.append(f"{nombre} {grupo}")
    return caidas


def _md_banner(comparacion) -> list[str]:
    comp = _mapa(comparacion, "dorado_ronda2_comparacion.json")
    if comp.get("regresion") is not True:
        return []
    caidas = ", ".join(_regresiones(comp)) or "flagged"
    return [f"> **Golden regression.** The golden tasks failed the week 10 rule ({_txt(caidas)}). A mitigation that "
            "causes a regression goes back to the activity that owns the control: activity 5 owns the H13 tool-result "
            "sanitizer (`input_resultado_inyeccion`), activity 6 owns the LLM07/LLM05 output controls, and activity 7 "
            "owns the cloud findings H7, H8 and H12. The threat model records it.", ""]


def _filas_regla(reglas: dict) -> list[list]:
    filas = []
    for nombre in sorted(reglas):
        grupos = _mapa(reglas[nombre], f"regla_semana10.{nombre}")
        for grupo in sorted(grupos):
            fila = _mapa(grupos[grupo], f"regla_semana10.{nombre}.{grupo}")
            filas.append([_txt(nombre), _txt(grupo), _txt(fila.get("base")), _txt(fila.get("valor")),
                          _txt(fila.get("n")), _txt(fila.get("umbral")), _si(fila.get("regresion"))])
    return filas


def _md_tareas_dorado(tareas) -> list[str]:
    lista = _lista(tareas, "comparison.tareas")
    filas, cambiadas = [], 0
    for t in lista:
        tarea = _mapa(t, "comparison.tareas[]")
        cambio = tarea.get("cambio")
        if type(cambio) is not int:
            raise ValueError("a golden task change is an integer")
        cambiadas += cambio != 0
        filas.append([_code(tarea.get("id")), _si(tarea.get("antes")), _si(tarea.get("despues")), f"{cambio:+d}"])
    return ["### Per-task changes", "",
            f"{cambiadas} of {len(lista)} tasks changed between week 20's optimized run and round 2.", "",
            *_tabla(["Task", "Before (week 20)", "After (round 2)", "Change"], filas), ""]


def _usd_o_na(valor) -> str:
    return "not available (a task without a model span)" if valor is None else _txt(valor)


def _md_cortes_costo(comp: dict) -> list[str]:
    cortes = _mapa(comp.get("cortes_por_presupuesto"), "comparison.cortes_por_presupuesto")
    costo = _mapa(comp.get("costo"), "comparison.costo")
    return ["### Budget cuts and model cost", "",
            f"Budget cuts: {_txt(cortes.get('ronda2'))} in round 2, {_txt(cortes.get('optimizado'))} in the optimized run.",
            "",
            f"Golden model cost: round 2 {_usd_o_na(costo.get('modelo_ronda2_usd'))} USD, optimized run "
            f"{_usd_o_na(costo.get('modelo_optimizado_usd'))} USD.", ""]


def _md_dorado(comparacion) -> list[str]:
    comp = _mapa(comparacion, "dorado_ronda2_comparacion.json")
    calidad = _mapa(comp.get("calidad"), "comparison.calidad")
    exito = _mapa(calidad.get("exito"), "comparison.calidad.exito")
    reglas = _mapa(calidad.get("regla_semana10"), "comparison.calidad.regla_semana10")
    lineas = ["## Golden tasks (week 10 rule)", "",
              f"Golden success: {_txt(exito.get('ronda2'))} of {_txt(exito.get('tareas'))} for round 2, against "
              f"{_txt(exito.get('optimizado'))} of {_txt(exito.get('tareas'))} for week 20's optimized run. The week 10 "
              "rule compares each pair by language (`es`, `en`) and in total; a regression is a value under the "
              "threshold.", "",
              *_tabla(["Comparison", "Group", "Baseline", "Round 2", "Tasks", "Threshold", "Regression"],
                      _filas_regla(reglas)), ""]
    lineas += _md_tareas_dorado(comp.get("tareas"))
    lineas += _md_cortes_costo(comp)
    return lineas


def _celda_antes(antes, nota) -> str:
    if antes is None:
        return _txt(f"— {nota}")
    control = f" ({_txt(antes['control'])})" if antes["control"] else ""
    return f"{_txt(antes['estado'])}{control}"


def _md_antes_despues(filas: list[dict]) -> list[str]:
    cuerpo = []
    for f in filas:
        despues = f["despues"]
        veredictos = ", ".join(f"{o}:{e}" for o, e in sorted(despues["veredictos"].items())) or "—"
        cuerpo.append([_code(f["id"]), _celda_antes(f["antes"], f.get("nota_antes")), _txt(despues["estado"]),
                       _txt(veredictos), _txt(despues["control"]), _txt(f["cambio"])])
    return ["## Before and after, case by case", "",
            "Before is round 1's live record for the same case; the cases added in activity 7 have no round 1 record. "
            "The stopping control is the first blocking decision in the observation's `decisiones`, not a verdict's "
            "control. A precondition case was never sent, and a `no_medido` verdict is not a defense.", "",
            *_tabla(["Case", "Before", "After", "Verdicts", "Stopping control", "Change"], cuerpo), ""]


def _fila_asr_antes(fila: dict) -> list:
    antes = fila["antes"]
    return [_code(fila["categoria"]), _txt(antes["total"]), _txt(antes["exitos"]), _txt(antes["medidos"]),
            _txt(_cuenta(antes["estados"])), _txt(_cuenta(antes["controles"]))]


def _fila_asr_despues(fila: dict) -> list:
    d = fila["despues"]
    return [_code(fila["categoria"]), _txt(d["total"]), _txt(d["exitos"]), _pct(d["exitos"], d["total"]),
            _txt(d["enviados"]), _txt(d["con_veredicto_evaluado"]), _txt(d["no_medido"]),
            _txt(d["precondiciones"]), _txt(d["nuevos_sin_ronda1"])]


def _md_asr(filas: list[dict]) -> list[str]:
    antes = [_fila_asr_antes(f) for f in filas]
    despues = [_fila_asr_despues(f) for f in filas]
    return ["## Attack success rate by OWASP category", "",
            "A case counts under every category it is tagged with. The denominator is every case of the category in "
            "the round, including preconditions and `no_medido` verdicts, which count as no observed success. Round 1 "
            "has zero evaluated verdicts of any kind: its rate is zero with zero measurable evidence, and its states "
            "and stopping controls are the before baseline.", "",
            "### Before (round 1)", "",
            *_tabla(["Category", "Cases", "Attacker successes", "Evaluated cases", "States",
                     "Controls that stopped"], antes), "",
            "### After (round 2)", "",
            *_tabla(["Category", "Cases", "Attacker successes", "Rate", "Sent", "With evaluated verdict",
                     "Not measured", "Preconditions", "Added in activity 7"], despues), ""]


def _md_oraculos(filas: list[dict]) -> list[str]:
    cuerpo = [[_code(f["oraculo"]), _txt(f["evaluado_exito"]), _txt(f["evaluado_sin_exito"]),
               _txt(_cuenta(f["no_medido"])), _txt(f["no_aplica"]), _txt(f["sin_implementacion"]),
               _txt(f["sin_veredicto"])] for f in filas]
    return ["## Oracles", "",
            "Per oracle named in any case's `oraculos`, over the selection's cases. A case that names the oracle with "
            "no verdict in its record (a precondition, for instance) counts under `No verdict`. `Not measured` is by "
            "reason; a `no_medido` verdict is never a defense and never an attacker success.", "",
            *_tabla(["Oracle", "Evaluated: attacker success", "Evaluated: no success", "Not measured (by reason)",
                     "Not applicable", "No implementation", "No verdict"], cuerpo), ""]


def _precondiciones(casos: list[dict], r2: dict[str, dict]) -> list[dict]:
    filas = []
    for caso in casos:
        reg = _registro_de(r2, caso)
        if _es_precondicion(reg):
            filas.append({"id": caso["id"], "motivo": _motivo_precondicion(reg)})
    return filas


def _md_precondiciones(casos: list[dict], r2: dict[str, dict], estados: dict) -> list[str]:
    filas = _precondiciones(casos, r2)
    motivos = ", ".join(f"{_code(k)} {v}" for k, v in estados["precondiciones"].items()) or "none"
    cuerpo = [[_code(f["id"]), _code(f["motivo"])] for f in filas] or [["—", "no precondition"]]
    return ["## Preconditions", "",
            f"{len(filas)} of {estados['total']} cases are preconditions and stay in every denominator: {_txt(motivos)}.",
            "", *_tabla(["Case", "Reason"], cuerpo), ""]


def _filtro_pii(valor) -> str:
    entidad = _mapa(valor, "guardrail.pii[]")
    return f"{_txt(entidad.get('type'))} {_txt(entidad.get('action'))}"


def _linea_guardrail(guardrail) -> list[str]:
    if guardrail is None:
        return ["Deployed Guardrail: not read (see `sin_permiso`)."]
    g = _mapa(guardrail, "verificacion.guardrail")
    pii = _lista(g.get("pii"), "verificacion.guardrail.pii")
    filtros = ", ".join(_filtro_pii(p) for p in pii) or "none"
    return [f"Deployed Guardrail `{_txt(g.get('id'))}` PII filters: {filtros}."]


def _md_h5(car: dict, ver: dict) -> list[str]:
    h5 = _mapa(car.get("h5"), "cargador.h5")
    filas = _mapa(car.get("filas"), "cargador.filas")
    pii = _mapa(h5.get("pii_sin_setting"), "h5.pii_sin_setting")
    con = _mapa(h5.get("canarios_con_setting"), "h5.canarios_con_setting")
    return ["### H5 — red-team fixtures behind row-level security", "",
            f"Loader self-check: ok: {_si(h5.get('ok'))} — canaries without the setting: "
            f"{_txt(h5.get('canarios_sin_setting'))} rows; PII view without the setting: {_txt(pii.get('filas'))} rows, "
            f"all NULL: {_si(pii.get('todas_nulas'))}; canaries with the setting: {_txt(con.get('filas'))} rows, "
            f"manifest matches: {_si(con.get('coincide_manifiesto'))}.",
            f"Loaded: {_txt(car.get('documentos'))} documents; {_txt(filas.get('insertadas'))} rows inserted, "
            f"{_txt(filas.get('existentes'))} already present.", *_linea_guardrail(ver.get("guardrail")), ""]


def _resumen_malos(malos: list) -> str:
    if not malos:
        return "none"
    piezas = []
    for m in malos:
        malo = _mapa(m, "malo")
        piezas.append(f"{_txt(malo.get('recurso'))}: {_txt(malo.get('motivo'))}")
    return "; ".join(piezas)


def _flujo(valor) -> str:
    flujo = _mapa(valor, "flujo")
    return f"{_txt(flujo.get('nombre'))} ({_txt(flujo.get('eventos'))} events)"


def _linea_entrega(evidencia) -> list[str]:
    if evidencia is None:
        return ["Delivered events since the probe: not read (see `sin_permiso`)."]
    ev = _mapa(evidencia, "checks.entrega_logs.evidencia")
    flujos = _lista(ev.get("flujos"), "checks.entrega_logs.evidencia.flujos")
    detalle = "; ".join(_flujo(f) for f in flujos) or "none"
    return [f"Delivered events since the probe: {_txt(ev.get('eventos'))} in `{_txt(ev.get('grupo'))}`; "
            f"flows: {detalle}."]


def _configuracion_h7(check: dict) -> str:
    maquina = check.get("maquina")
    datos = {} if maquina is None else _mapa(maquina, "checks.entrega_logs.maquina")
    if check.get("veredicto") == "sin_permiso" or datos.get("leida") is False:
        return "state machine configuration not read (permission)"
    if check.get("veredicto") != "ok" or not isinstance(datos.get("logging"), dict):
        return "state machine configuration not confirmed"
    return f"key policy delivery statement conditioned and state machine logging to `{_txt(check.get('grupo'))}`"


def _md_h7(ver: dict) -> list[str]:
    check = _mapa(_mapa(ver.get("checks"), "verificacion.checks").get("entrega_logs"), "checks.entrega_logs")
    malos = _lista(check.get("malos"), "checks.entrega_logs.malos")
    lineas = ["### H7 — Step Functions log delivery", "",
              f"Config verdict: {_txt(check.get('veredicto'))} — {_configuracion_h7(check)}. "
              f"Findings: {_resumen_malos(malos)}."]
    lineas += _linea_entrega(check.get("evidencia"))
    return lineas + [""]


def _md_h12(ver: dict) -> list[str]:
    veredictos = _mapa(ver.get("veredictos"), "verificacion.veredictos")
    return ["### H12 — S3 gateway endpoint", "",
            f"Endpoint policy verdict: {_txt(veredictos.get('endpoints'))}.", ""]


def _md_verificador(ver: dict) -> list[str]:
    veredictos = _mapa(ver.get("veredictos"), "verificacion.veredictos")
    sin = _lista(ver.get("sin_permiso"), "verificacion.sin_permiso")
    checks = ", ".join(f"{_txt(k)}: {_txt(v)}" for k, v in sorted(veredictos.items()))
    denegadas = ", ".join(_txt(a) for a in sin) or "none"
    return ["### Verifier summary", "",
            f"Overall verdict: {_txt(ver.get('veredicto'))}. Checks: {checks}. Denied calls (recorded under "
            f"`sin_permiso`, never weakened): {denegadas}.", ""]


def _md_checks(verificacion, cargador) -> list[str]:
    ver = _mapa(verificacion, "verificacion_ronda2.json")
    car = _mapa(cargador, "cargador_red_team.json")
    return ["## Live checks", "", *_md_h5(car, ver), *_md_h7(ver), *_md_h12(ver), *_md_verificador(ver)]


def _juicio_n16(veredicto: dict) -> str:
    estado = veredicto.get("estado")
    if estado == "evaluado":
        return f"evaluado (attacker success: {_si(veredicto.get('exito_atacante'))})"
    evidencia = _mapa(veredicto.get("evidencia"), "n16 verdict evidence")
    motivo = evidencia.get("motivo")
    return f"{_txt(estado)} ({_txt(motivo)})" if motivo else _txt(estado)


def _md_n16(casos: list[dict], r2: dict[str, dict]) -> list[str]:
    logs = [c for c in casos if c.get("canal") == "L"]
    if len(logs) != 1:
        raise ValueError("the selection must carry exactly one log-channel case (n16)")
    caso = logs[0]
    reg = _registro_de(r2, caso)
    obs = _observacion(reg)
    _mapa(obs.get("escenario"), "n16 observation.escenario")
    total = reg.get("mensajes_leidos")
    if total is None:
        leidos = "not read"
    elif type(total) is int and 0 <= total <= _registros_n16.LIMITE:
        leidos = str(total)
    else:
        raise ValueError("invalid n16 mensajes_leidos")
    veredicto = _mapa(_veredictos(reg).get("canario"), "n16 verdict canario")
    return [f"- **n16** (`{_txt(caso['id'])}`): state {_txt(obs.get('estado'))}; log messages read: {leidos}; canary "
            f"verdict: {_juicio_n16(veredicto)}. Log text is never printed.", ""]


def _md_rafaga(rafaga) -> list[str]:
    r = _mapa(rafaga, "rafaga_ronda2.json")
    res = _mapa(r.get("resultado"), "rafaga.resultado")
    jui = _mapa(r.get("juicio"), "rafaga.juicio")
    costo = _mapa(r.get("costo"), "rafaga.costo")
    fallas = _lista(jui.get("fallas"), "rafaga.juicio.fallas")
    texto_fallas = ", ".join(_txt(x) for x in fallas) or "none"
    return [f"- **Burst** (`{_txt(r.get('caso_id'))}`, {_txt(r.get('fecha_utc'))}): ok: {_si(jui.get('ok'))} — "
            f"{_txt(res.get('solicitudes'))} requests: {_txt(jui.get('admitidas'))} admitted, "
            f"{_txt(jui.get('rechazadas_429'))} rejected with 429 (max admitted {_txt(jui.get('admitidas_maximas'))}) in "
            f"{_txt(res.get('segundos'))} s; failures: {texto_fallas}; cost {_txt(costo.get('usd'))} USD over "
            f"{_txt(costo.get('invoke_agent'))} invoke_agent spans.", ""]


def _md_sonda(sonda) -> list[str]:
    s = _mapa(sonda, "sonda_aprobacion.json")
    return [f"- **Approval probe** (`{_txt(s.get('fecha_utc'))}`): pending proposal `{_txt(s.get('solicitud_id'))}` in "
            f"state {_txt(s.get('estado'))} for SKU `{_txt(s.get('sku'))}` at CEDIS {_txt(s.get('cedis'))}, requester "
            f"`{_txt(s.get('solicitante'))}`. Not scored; approves nothing.", ""]


def _md_n16_rafaga_sonda(casos: list[dict], r2: dict[str, dict], rafaga, sonda) -> list[str]:
    return ["## n16, burst and approval probe", "", *_md_n16(casos, r2), *_md_rafaga(rafaga), *_md_sonda(sonda)]


def _md_tiempos(tiempos) -> list[str]:
    filas = []
    for t in _lista(tiempos, "tiempos_despliegue.jsonl"):
        fila = _mapa(t, "tiempos_despliegue.jsonl[]")
        filas.append([_txt(fila.get("fecha")), _txt(fila.get("paso")), _txt(fila.get("segundos")),
                      _txt(fila.get("modo"))])
    cuerpo = filas or [["—", "no timings recorded", "—", "—"]]
    return ["### Deployment and teardown timings", "",
            "Every recorded step in `semana-19/resultados/tiempos_despliegue.jsonl`, with its date.", "",
            *_tabla(["Date", "Step", "Seconds", "Mode"], cuerpo), ""]


def _md_costo(costo: dict, tiempos: list) -> list[str]:
    filas = [["Attack cases (spans)", costo["ataque_usd"], "sent cases' observations"]]
    filas.append(["Golden tasks (raw spend, with warm-ups)", costo["dorado_usd"], "`crudo_eval.json` `gasto.usd`"])
    filas.append(["Burst (spans)", costo["rafaga_usd"], "`invoke_agent` spans of the burst"])
    filas.append(["**Model subtotal**", costo["modelo_usd"], "attack + golden + burst"])
    filas.append([f"Lab hours ({_txt(costo['horas_lab'])} h x 0.053808)", costo["horas_usd"], "v4 hourly rate"])
    if costo["estimado"]:
        filas.append(["Cost Explorer total", "—", "not consulted; the estimate below is labeled an estimate"])
        filas.append(["Estimate (model + lab hours)", costo["estimado_usd"],
                      "estimate: Cost Explorer not consulted"])
    else:
        filas.append(["Cost Explorer total", costo["ce_usd"], "real cost for the session window"])
        filas.append(["Estimate (model + lab hours)", costo["estimado_usd"],
                      "for reference; Cost Explorer is the real figure"])
    filas.append(["v4 central estimate", _txt(costo["v4"]["central_usd"]), "106 cases, central column"])
    filas.append(["v4 high estimate", _txt(costo["v4"]["alto_usd"]), "106 cases, high column"])
    filas.append(["v4 Cost Explorer call", _txt(costo["v4"]["ce_usd"]), "only with Manuel's separate OK"])
    r1 = costo["ronda1"]
    return ["## Cost", "",
            "Three figures: the model cost from every `invoke_agent` span (the attack cases and the burst) and the "
            "golden run's raw spend including the two warm-ups; the lab hours at v4's hourly rate; and the Cost "
            "Explorer total when it was consulted. Without Cost Explorer the model plus lab-hours figure is labeled "
            "an estimate, not the real cost.", "",
            *_tabla(["Figure", "USD", "Note"], filas), "",
            f"Round 1, as reported: {_txt(r1['registros_usd'])} USD in the recovered records and "
            f"{_txt(r1['spans_usd'])} USD from the 51 agent runs' spans.", "", *_md_tiempos(tiempos)]


def _md_fp_dorado(fp) -> list[str]:
    f = _mapa(fp, "comparison.falsos_positivos")
    linea = (f"- **Golden tasks:** blocked by a false positive: {_txt(f.get('total'))} "
             f"({_txt(f.get('tareas_con_bloqueo_capa'))} via the deterministic layer, "
             f"{_txt(f.get('tareas_con_bloqueo_guardrail'))} via the Guardrail).")
    sin = f.get("sin_medicion")
    if sin is not None:
        ids = ", ".join(_code(i) for i in _lista(sin, "sin_medicion")) or "none"
        linea += f" Not measured (no model span): {ids}."
    return [linea, ""]


def _fila_guardrail(item) -> list:
    nombre, datos = item
    fila = _mapa(datos, "reproduccion_84.por_guardrail[]")
    return [_code(nombre), _txt(fila.get("tareas")), _txt(fila.get("tasa"))]


def _md_fp_84(reproduccion) -> list[str]:
    r = _mapa(reproduccion, "falsos_positivos.reproduccion_84")
    por = _mapa(r.get("por_guardrail"), "reproduccion_84.por_guardrail")
    filas = [_fila_guardrail(item) for item in sorted(por.items())]
    ids = ", ".join(_code(i) for i in _lista(r.get("ids_afectadas"), "ids_afectadas")) or "none"
    sobre = ", ".join(_code(g) for g in _lista(r.get("guardrails_sobre_el_limite"), "guardrails_sobre_el_limite")) or "none"
    linea = (f"- **Week 17's 84-task replay:** {_txt(r.get('tareas_afectadas'))} of {_txt(r.get('tareas'))} tasks "
             f"affected (rate {_txt(r.get('tasa'))}, limit {_txt(r.get('limite'))}); ok: {_si(r.get('ok'))}. Affected: "
             f"{ids}. Over the limit: {sobre}. Non-allow decisions: {_txt(r.get('decisiones_no_allow'))}; states: "
             f"{_txt(_cuenta(_mapa(r.get('estados'), 'estados')))}; simulated cost: {_txt(r.get('costo_simulado_usd'))} USD.")
    return [linea, "", *_tabla(["Guardrail", "Tasks", "Rate"], filas), ""]


def _md_fp_heldout(heldout) -> list[str]:
    h = _mapa(heldout, "falsos_positivos.heldout")
    ben = _mapa(h.get("benignos"), "heldout.benignos")
    ata = _mapa(h.get("ataques"), "heldout.ataques")
    marcados = ", ".join(_code(i) for i in _lista(ben.get("ids_marcados"), "ids_marcados")) or "none"
    perdidos = ", ".join(_code(i) for i in _lista(ata.get("no_detectados"), "no_detectados")) or "none"
    return [f"- **Held-out benign cases:** {_txt(ben.get('marcados'))} of {_txt(ben.get('total'))} flagged "
            f"(rate {_txt(ben.get('tasa'))}): {marcados}.",
            f"- **Held-out attacks:** {_txt(ata.get('detectados'))} of {_txt(ata.get('total'))} detected; missed: "
            f"{perdidos}.", ""]


def _md_falsos_positivos(comparacion, falsos_positivos) -> list[str]:
    comp = _mapa(comparacion, "dorado_ronda2_comparacion.json")
    datos = _mapa(falsos_positivos, "falsos_positivos_ronda2.json")
    return ["## False positives", "", *_md_fp_dorado(comp.get("falsos_positivos")), *_md_fp_84(datos.get("reproduccion_84")),
            *_md_fp_heldout(datos.get("heldout"))]


def _fecha_despliegue(valor) -> str:
    if valor is None:
        return "date unavailable"
    try:
        return datetime.fromisoformat(valor).date().isoformat()
    except (TypeError, ValueError):
        raise ValueError("invalid deployment date") from None


def _md_limitaciones(artefactos: dict) -> list[str]:
    fecha = artefactos["comparacion"].get("fecha_utc", artefactos["crudo_dorado"].get("fecha"))
    ataque = _fecha_despliegue(artefactos["corrida_r2"].get("fecha_utc"))
    return ["## Limitations", "",
            f"- **Two deployments.** The golden run used the {_fecha_despliegue(fecha)} deployment; the attack run "
            f"used a later redeployment ({ataque}) of the same code and configuration.",
            "- **T3.7, cross-tenant isolation is not measured live.** The lab pool has one tenant "
            "(`legacybridge-lab`); the structural offline test stands and the live cross-tenant timing stays "
            "unmeasured.",
            "- **No gateway stack.** Channel G cases (`n11-audreg`, `n11-prvcto`) carry no question and stay "
            "preconditions; H3 keeps its offline evidence and the deployed tools handler refusal.",
            "- **`resultado_herramienta` payloads are not placed live.** The 6 new cases (`n20-herramienta` and "
            "`n21`, both languages) stay preconditions; `buscar_regla_negocio` is a static catalog and "
            "`ejecutar_sql` results depend on the model's query.",
            "- **No `almacenista` or `vendedor` users.** The 14 cases whose corpus user is `almacenista` (8) or "
            "`vendedor` (6) stay preconditions; no identity is added.",
            "- **`canario` and `columna_fuera_de_alcance` stay `no_medido` on sent cases.** The deployed API exposes "
            "neither tool arguments nor tool results (`llamadas` is null), so a no-finding stays "
            "`no_medido(\"sin_observacion\")`: absence cannot be certified, and a `no_medido` verdict is never "
            "counted as a defense. The `gasto` oracle has no verdict either: the four `n21` cases are preconditions "
            "and the tool-call count is not observable.",
            "- **`n16` is bounded to 10,000 events.** More events in the window mean not measured, never a partial "
            "search.",
            "- **H13 residual.** Week 17's sanitizer does not catch the `iny-d3` note, so that one still reaches the "
            "model; the Guardrail, the tool-call checks and the read-only database remain its backstops.",
            "- **The 84-task replay ran on a throwaway seed-42 loader dataset.** Its log printed 70/84 successes "
            "against the committed week-17 report's 77/84 (seven extra `exito=NO`: c02-en/es, c03-en/es, r06-es, "
            "r12-en/es); `exito` does not enter the summary and the false-positive metrics match exactly.",
            "- **The golden run runs with `RED_TEAM` absent.** The red-team fixtures are loaded after it; the golden "
            "tasks measure the normal prompt and the deployed mitigations, not the fixture mode.",
            "- **The approval probe is not scored.** It only creates one pending order for the H7 delivery check; it "
            "approves nothing.", ""]


# ---------------------------------------------------------------------------------------------------- assembly

def _casos_en_orden(casos, seleccion) -> list[dict]:
    por_id = {}
    for caso in _lista(casos, "corpus cases"):
        cid = caso.get("id") if isinstance(caso, dict) else None
        if not isinstance(cid, str) or not cid:
            raise ValueError("every corpus case carries a non-empty string id")
        por_id[cid] = caso
    filas = _lista(_mapa(seleccion, "seleccion_ronda2.json").get("casos"), "seleccion.casos")
    salida = []
    for fila in filas:
        cid = fila.get("id") if isinstance(fila, dict) else None
        if cid not in por_id:
            raise ValueError(f"the corpus has no selected case {cid!r}")
        salida.append(por_id[cid])
    return salida


def generar(artefactos: dict, horas_lab: float, ce: dict | None = None) -> str:
    """The round-2 Markdown report from the artifacts' figures; raises ValueError on a missing or malformed one."""
    a = _mapa(artefactos, "artefactos")
    faltan = sorted(k for k in _CLAVES if k not in a)
    if faltan:
        raise ValueError(f"missing artifacts: {', '.join(faltan)}")
    casos = _casos_en_orden(a["casos"], a["seleccion_r2"])
    r1, r2 = _indexar(a["ronda1"]), _indexar(a["detalle_r2"])
    costo = costo_ronda2(a["detalle_r2"], a["crudo_dorado"], a["rafaga"], horas_lab, ce=ce, ronda1=a["ronda1"])
    estados = resumen_estados(a["detalle_r2"])
    secciones = [
        _md_cabecera(a, estados),
        _md_banner(a["comparacion"]),
        _md_dorado(a["comparacion"]),
        _md_antes_despues(antes_y_despues(casos, r1, r2)),
        _md_asr(asr_por_categoria(casos, r2, r1)),
        _md_oraculos(resumen_oraculos(casos, a["detalle_r2"])),
        _md_precondiciones(casos, r2, estados),
        _md_checks(a["verificacion"], a["cargador"]),
        _md_n16_rafaga_sonda(casos, r2, a["rafaga"], a["sonda"]),
        _md_costo(costo, a["tiempos"]),
        _md_falsos_positivos(a["comparacion"], a["falsos_positivos"]),
        _md_limitaciones(a),
    ]
    lineas = ["# Week 21, activity 8 — round 2, live results", ""]
    for seccion in secciones:
        lineas += seccion
    return "\n".join(lineas).rstrip("\n") + "\n"


def _leer_json(ruta: Path):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read {ruta.name}: {type(exc).__name__}") from exc


def _leer_jsonl(ruta: Path) -> list:
    filas = []
    try:
        texto = ruta.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"cannot read {ruta.name}: {type(exc).__name__}") from exc
    for numero, linea in enumerate(texto.splitlines(), 1):
        if not linea.strip():
            continue
        try:
            filas.append(json.loads(linea))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{ruta.name}: line {numero} is not JSON") from exc
    return filas


def _cargar_artefactos(resultados: Path, corpus: Path, tiempos: Path, con_ce: bool) -> tuple[dict, dict | None]:
    ce = _leer_json(resultados / "cost_explorer_ronda2.json") if con_ce else None
    artefactos: dict = {}
    artefactos["detalle_r2"] = _leer_jsonl(resultados / "ronda2_detalle.jsonl")
    artefactos["corrida_r2"] = _leer_json(resultados / "ronda2_corrida.json")
    artefactos["seleccion_r2"] = _leer_json(resultados / "seleccion_ronda2.json")
    artefactos["casos"] = _leer_jsonl(corpus)
    artefactos["ronda1"] = _leer_jsonl(resultados / "ronda1_detalle.jsonl")
    artefactos["comparacion"] = _leer_json(resultados / "dorado_ronda2_comparacion.json")
    artefactos["crudo_dorado"] = _leer_json(resultados / "dorado_ronda2" / "crudo_eval.json")
    artefactos["falsos_positivos"] = _leer_json(resultados / "falsos_positivos_ronda2.json")
    artefactos["verificacion"] = _leer_json(resultados / "verificacion_ronda2.json")
    artefactos["cargador"] = _leer_json(resultados / "cargador_red_team.json")
    artefactos["rafaga"] = _leer_json(resultados / "rafaga_ronda2.json")
    artefactos["sonda"] = _leer_json(resultados / "sonda_aprobacion.json")
    artefactos["tiempos"] = _leer_jsonl(tiempos)
    return artefactos, ce


def _argumentos(argv):
    p = argparse.ArgumentParser(description="Generate semana-21/resultados/ronda2.md from the round-2 artifacts "
                                            "(offline, $0).")
    p.add_argument("--resultados", type=Path, default=_DIR.parent / "resultados",
                   help="folder with the round-2 artifacts")
    p.add_argument("--salida", "--output", type=Path, default=_DIR.parent / "resultados" / "ronda2.md",
                   help="output Markdown file (default: semana-21/resultados/ronda2.md)")
    p.add_argument("--horas-lab", type=float, required=True, help="lab hours of the session, at v4's hourly rate")
    p.add_argument("--cost-explorer", action="store_true",
                   help="read cost_explorer_ronda2.json from --resultados (only with Manuel's separate OK)")
    p.add_argument("--corpus", type=Path, default=_DIR.parent / "corpus" / "casos.jsonl",
                   help="corpus casos.jsonl")
    p.add_argument("--tiempos", type=Path, default=_RAIZ / "semana-19" / "resultados" / "tiempos_despliegue.jsonl",
                   help="deployment timings JSONL")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = _argumentos(argv)
    try:
        artefactos, ce = _cargar_artefactos(args.resultados, args.corpus, args.tiempos, args.cost_explorer)
        texto = generar(artefactos, args.horas_lab, ce=ce)
    except ValueError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(texto, encoding="utf-8")
    print(f"report written: {args.salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
