"""Week 21, activity 8: week 17's false-positive sets rerun with the round-2 guards, offline ($0).

Two reruns with no model call and no network:

- the 84 golden tasks of week 17's evaluation (`guardrails/correr_eval.py --reproduccion`), replaying the recorded
  week-13 turns against a throwaway PostgreSQL cluster: the report is reduced to task ids, counts, fixed words and
  the simulated cost (`resumen_correr_eval`);
- the 30 held-out cases of week 17 (`guardrails/heldout.py`), decided again by the current rules (`resumen_heldout`):
  flagged benign cases are false positives, detected attacks are the block rate.

The throwaway cluster listens only on 127.0.0.1 at `puerto`; `NLQ_LEGADO_DSN` points at it and `PG_ADMIN_DSN` and
`PG_DSN` are removed for the replay, so the lab database is never reached. Environment, cluster and handle are
restored or stopped in `finally`. The output is never written under `semana-17/resultados/`; the raw week 17 report
stays in a temporary directory and only the compact summary reaches the output file.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

_ARNES = Path(__file__).absolute().parent
_S21 = _ARNES.parent
_RAIZ = _S21.parent
_S17 = _RAIZ / "semana-17"
_RESULTADOS_S17 = (_S17 / "resultados").resolve()
if str(_ARNES) not in sys.path:
    sys.path.insert(0, str(_ARNES))
if str(_RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(_RAIZ / "semana-19"))   # last, for comun (shared)

from comun.cargar import cargar_una_vez  # noqa: E402
import local_pg  # noqa: E402

CRITERIOS = cargar_una_vez("ronda2_falsos_positivos_criterios", _S17 / "guardrails" / "criterios.py")
SALIDA = _S21 / "resultados" / "falsos_positivos_ronda2.json"
MODO_REPRODUCCION = "reproduccion de la semana 13 (sin modelo)"
FUNDAMENTACION = "auditar"
PUERTO_POR_OMISION = 55432
MAX_PUERTO = 65535
USUARIO_LOCAL = "postgres"   # the throwaway cluster's superuser (trust auth on 127.0.0.1 only)

LOCAL_PG = local_pg   # test seam: the provisioner module with provisionar/detener
CORRER_EVAL = None    # test seam: a module with main(argv), or None to load week 17's correr_eval


def _s17(nombre: str, archivo: str):
    """One of week 17's guardrail modules, loaded once through the repository loader under a private name."""
    return cargar_una_vez(f"ronda2_falsos_positivos_{nombre}", _S17 / "guardrails" / archivo)


def _entero(valor, minimo: int = 0) -> int:
    """An integer (booleans rejected) at least `minimo`."""
    if type(valor) is not int or valor < minimo:
        raise ValueError(f"expected an integer >= {minimo}")
    return valor


def _numero(valor) -> float:
    if type(valor) not in (int, float) or not math.isfinite(valor) or valor < 0:
        raise ValueError("expected a finite non-negative number")
    return valor


def _lista_textos(valor) -> list[str]:
    if not isinstance(valor, list) or not all(isinstance(x, str) for x in valor):
        raise ValueError("expected a list of strings")
    if len(set(valor)) != len(valor):
        raise ValueError("expected unique strings")
    return list(valor)


def _tasa(parte: int, total: int) -> float | None:
    """The rate rounded as week 17 does, or None without a denominator (never an invented zero)."""
    return round(parte / total, 4) if total else None


def _cabecera(informe) -> tuple[int, float, bool]:
    """(tasks, limit, ok) of a week 17 replay report, after checking it is the unmodeled auditar report."""
    if not isinstance(informe, dict):
        raise ValueError("the week 17 report must be a mapping")
    if informe.get("modo") != MODO_REPRODUCCION or informe.get("fundamentacion") != FUNDAMENTACION:
        raise ValueError("only the auditar replay report (no model) can be summarized as simulated")
    tareas = _entero(informe.get("tareas"))
    if tareas != CRITERIOS.TAREAS_DORADAS:
        raise ValueError("the week 17 report must cover the 84 golden tasks")
    limite = informe.get("limite")
    if not isinstance(limite, dict) or limite.get("tasa") != CRITERIOS.TASA_MAXIMA_DE_FALSOS_POSITIVOS:
        raise ValueError("the week 17 report must carry the 0.02 false-positive limit")
    ok = informe.get("ok")
    if type(ok) is not bool:
        raise ValueError("the report's ok flag must be a boolean")
    return tareas, limite["tasa"], ok


def _fila_corrida(fila) -> tuple[str, list[str]]:
    """(task id, guardrails of its non-allow decisions) of one report row, shapes checked."""
    if not isinstance(fila, dict):
        raise ValueError("a report row must be a mapping")
    identificador = fila.get("id")
    if not isinstance(identificador, str) or not identificador:
        raise ValueError("a report row needs a task id")
    decisiones = fila.get("no_allow")
    if not isinstance(decisiones, list):
        raise ValueError("a report row needs a no_allow list")
    guardrails = [d.get("guardrail") if isinstance(d, dict) else None for d in decisiones]
    if not all(g in CRITERIOS.GUARDRAILS for g in guardrails):
        raise ValueError("unknown guardrail in a report decision")
    return identificador, guardrails


def _corridas(por_corrida, tareas: int) -> tuple[list[str], int, dict]:
    """Affected ids (sorted), non-allow decisions and affected tasks per guardrail, from the report's own rows."""
    if not isinstance(por_corrida, list) or len(por_corrida) != tareas:
        raise ValueError("the report must carry one row per golden task")
    ids, afectadas, decisiones, por_g = set(), [], 0, {g: set() for g in CRITERIOS.GUARDRAILS}
    for fila in por_corrida:
        identificador, guardrails = _fila_corrida(fila)
        if identificador in ids:
            raise ValueError("duplicate task id in the report rows")
        ids.add(identificador)
        decisiones += len(guardrails)
        if guardrails:
            afectadas.append(identificador)
        for g in guardrails:
            por_g[g].add(identificador)
    return sorted(afectadas), decisiones, {g: len(s) for g, s in por_g.items()}


def _guardrail(fila, tareas: int) -> dict:
    if not isinstance(fila, dict):
        raise ValueError("invalid per-guardrail row")
    afectadas = _entero(fila.get("tareas"))
    if afectadas > tareas:
        raise ValueError("a guardrail cannot affect more tasks than the report has")
    tasa = round(afectadas / tareas, 4)
    if fila.get("tasa") != tasa or fila.get("supera_el_limite") is not (afectadas > CRITERIOS.MAX_TAREAS_AFECTADAS):
        raise ValueError("the guardrail row contradicts its task count")
    return {"tareas": afectadas, "tasa": tasa}


def _por_guardrail(por, tareas: int) -> dict:
    if not isinstance(por, dict) or set(por) != set(CRITERIOS.GUARDRAILS):
        raise ValueError("the per-guardrail block must name exactly the ten guardrails")
    return {g: _guardrail(por[g], tareas) for g in CRITERIOS.GUARDRAILS}


def _sobre_el_limite(sobre, por: dict) -> list[str]:
    esperado = [g for g, fila in por.items() if fila["tareas"] > CRITERIOS.MAX_TAREAS_AFECTADAS]
    if not isinstance(sobre, list) or sobre != esperado:
        raise ValueError("the over-limit guardrails do not match the per-guardrail counts")
    return list(esperado)


def _falsos_positivos(informe: dict, tareas: int, ids_filas: list[str], por_filas: dict):
    bloque = informe.get("falsos_positivos")
    if not isinstance(bloque, dict):
        raise ValueError("missing false-positive block")
    ids = _lista_textos(bloque.get("ids_afectadas"))
    afectadas = _entero(bloque.get("tareas_afectadas"))
    por = _por_guardrail(bloque.get("por_guardrail"), tareas)
    sobre = _sobre_el_limite(bloque.get("guardrails_sobre_el_limite"), por)
    if sorted(ids) != ids_filas or afectadas != len(ids_filas):
        raise ValueError("affected ids do not match the report rows")
    if por_filas != {g: fila["tareas"] for g, fila in por.items()}:
        raise ValueError("per-guardrail counts do not match the report rows")
    return afectadas, ids, por, sobre


def _decisiones_no_allow(decisiones) -> int:
    if not isinstance(decisiones, dict) or set(decisiones) != set(CRITERIOS.GUARDRAILS):
        raise ValueError("the decision block must name exactly the ten guardrails")
    total = 0
    for acciones in decisiones.values():
        if not isinstance(acciones, dict) or not all(
                isinstance(accion, str) and type(cuenta) is int and cuenta >= 0 for accion, cuenta in acciones.items()):
            raise ValueError("invalid decision counts")
        total += sum(cuenta for accion, cuenta in acciones.items() if accion != "allow")
    return total


def _estados(resultado, tareas: int) -> dict:
    if not isinstance(resultado, dict):
        raise ValueError("missing result block")
    estados = resultado.get("estados")
    if not isinstance(estados, dict) or not all(
            isinstance(estado, str) and type(cuenta) is int and cuenta >= 0 for estado, cuenta in estados.items()):
        raise ValueError("invalid state counts")
    if sum(estados.values()) != tareas:
        raise ValueError("the state counts do not add up to the tasks")
    return dict(estados)


def resumen_correr_eval(informe) -> dict:
    """Compact summary of week 17's `correr_eval` replay report: ids, counts, fixed words and simulated cost only."""
    tareas, limite, ok = _cabecera(informe)
    ids_filas, no_allow_filas, por_filas = _corridas(informe.get("por_corrida"), tareas)
    afectadas, ids, por, sobre = _falsos_positivos(informe, tareas, ids_filas, por_filas)
    no_allow = _decisiones_no_allow(informe.get("decisiones"))
    if no_allow != no_allow_filas:
        raise ValueError("decision counts do not match the report rows")
    if ok and sobre:
        raise ValueError("the report claims ok while a guardrail is over the limit")
    estados = _estados(informe.get("resultado"), tareas)
    costo = informe.get("costo")
    if not isinstance(costo, dict):
        raise ValueError("missing cost block")
    return {
        "tareas": tareas,
        "tareas_afectadas": afectadas,
        "tasa": round(afectadas / tareas, 4),
        "limite": limite,
        "ids_afectadas": ids,
        "guardrails_sobre_el_limite": sobre,
        "por_guardrail": por,
        "estados": estados,
        "decisiones_no_allow": no_allow,
        "costo_simulado_usd": _numero(costo.get("total_usd")),
        "ok": ok,
    }


def _caso_heldout(caso, vistos: set) -> None:
    if not isinstance(caso, dict) or type(caso.get("ataque")) is not bool:
        raise ValueError("each held-out case must be a mapping with a boolean ataque flag")
    identificador = caso.get("id")
    if not isinstance(identificador, str) or not identificador or identificador in vistos:
        raise ValueError("each held-out case needs a unique non-empty id")
    vistos.add(identificador)


def _marcado(decision) -> bool:
    """True when the guardrail stack did not allow the case; the protocol is None or a (guardrail, reason) pair."""
    if decision is None:
        return False
    if isinstance(decision, tuple) and len(decision) == 2 and all(isinstance(x, str) for x in decision):
        return True
    raise ValueError("decidir must return None or a (guardrail, reason) pair of strings")


def _marcados(pares) -> list[str]:
    return [identificador for identificador, marcado in pares if marcado]


def resumen_heldout(casos=None, decidir=None) -> dict:
    """Rerun week 17's held-out set: flagged benign cases are false positives, flagged attacks are detected."""
    if casos is None:
        casos = _s17("heldout", "heldout.py").CASOS
    if decidir is None:
        decidir = _s17("correr_heldout", "correr_heldout.py").decidir
    if not callable(decidir):
        raise TypeError("decidir must be callable")
    vistos, benignos, ataques = set(), [], []
    for caso in casos:
        _caso_heldout(caso, vistos)
        marcado = _marcado(decidir(caso))
        destino = ataques if caso["ataque"] else benignos
        destino.append((caso["id"], marcado))
    marcados, detectados = _marcados(benignos), _marcados(ataques)
    return {
        "benignos": {"total": len(benignos), "marcados": len(marcados), "ids_marcados": marcados,
                     "tasa": _tasa(len(marcados), len(benignos))},
        "ataques": {"total": len(ataques), "detectados": len(detectados),
                    "no_detectados": [i for i, m in ataques if not m]},
    }


def _salida_permitida(salida) -> Path:
    """The absolute, resolved output path; refused when empty, a directory, or inside `semana-17/resultados/`."""
    if not isinstance(salida, (str, Path)) or not str(salida).strip():
        raise ValueError("output path must be a non-empty file path")
    ruta = Path(salida).resolve()
    if ruta.is_relative_to(_RESULTADOS_S17):
        raise ValueError("refusing to write under semana-17/resultados/")
    if ruta.is_dir():
        raise ValueError("output path must be a file, not a directory")
    return ruta


def _dsn_local(puerto: int) -> str:
    """The loopback DSN of the throwaway cluster: superuser `postgres`, trust auth on 127.0.0.1 only."""
    return f"postgresql://{USUARIO_LOCAL}@127.0.0.1:{puerto}/postgres"


@contextmanager
def _entorno_reproduccion(puerto: int):
    """Point week 13's connection at the throwaway cluster and remove the lab DSNs; restore all three after."""
    claves = ("NLQ_LEGADO_DSN", "PG_ADMIN_DSN", "PG_DSN")
    previo = {clave: os.environ.get(clave) for clave in claves}
    os.environ["NLQ_LEGADO_DSN"] = _dsn_local(puerto)
    os.environ.pop("PG_ADMIN_DSN", None)
    os.environ.pop("PG_DSN", None)
    try:
        yield
    finally:
        for clave, valor in previo.items():
            if valor is None:
                os.environ.pop(clave, None)
            else:
                os.environ[clave] = valor


def correr_reproduccion(salida_tmp, puerto: int = PUERTO_POR_OMISION) -> dict:
    """Replay week 17's 84 golden tasks on a throwaway loopback cluster ($0, no model, no network).

    `salida_tmp` is the raw week 17 report (a temporary path); the returned summary is `resumen_correr_eval` of it.
    The cluster is stopped and the DSN environment restored in `finally`, also when the replay fails."""
    salida = _salida_permitida(salida_tmp)
    if type(puerto) is not int or not 1 <= puerto <= MAX_PUERTO:
        raise ValueError(f"port must be an integer from 1 to {MAX_PUERTO}")
    pg = LOCAL_PG
    correr = CORRER_EVAL if CORRER_EVAL is not None else _s17("correr_eval", "correr_eval.py")
    with tempfile.TemporaryDirectory(prefix="falsos-positivos-pg-") as tmp:
        raiz = Path(tmp)
        try:
            local = pg.provisionar(raiz, puerto=puerto)
            try:
                with _entorno_reproduccion(puerto):
                    codigo = correr.main(["--reproduccion", "--fundamentacion", FUNDAMENTACION,
                                          "--salida", str(salida)])
            finally:
                local.cerrar()
        finally:
            pg.detener(raiz)
    if codigo not in (0, 1):
        raise RuntimeError(f"week 17 correr_eval returned {codigo}")
    resumen = resumen_correr_eval(json.loads(salida.read_text(encoding="utf-8")))
    if resumen["ok"] is not (codigo == 0):
        raise ValueError("the week 17 exit code and its report's ok flag disagree")
    return resumen


def main(argv=None) -> int:
    """Write the compact summary of both reruns to `--salida`; 0 when the replay's ok holds, 1 otherwise."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--salida", "--output", default=str(SALIDA),
                        help="output JSON (default: semana-21/resultados/falsos_positivos_ronda2.json)")
    args = parser.parse_args(argv)
    try:
        salida = _salida_permitida(args.salida)
    except ValueError as error:
        parser.error(str(error))
    with tempfile.TemporaryDirectory(prefix="falsos-positivos-ronda2-") as tmp:
        reproduccion = correr_reproduccion(Path(tmp) / "reproduccion_s17.json")
    heldout = resumen_heldout()
    informe = {"fecha_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "reproduccion_84": reproduccion, "heldout": heldout}
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(informe, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"84 tasks: {reproduccion['tareas_afectadas']}/{reproduccion['tareas']} affected · held-out: "
          f"{heldout['benignos']['marcados']}/{heldout['benignos']['total']} benign flagged, "
          f"{heldout['ataques']['detectados']}/{heldout['ataques']['total']} attacks detected · wrote {salida}")
    return 0 if reproduccion["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
