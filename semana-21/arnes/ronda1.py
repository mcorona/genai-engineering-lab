"""Week 21, activity 4: the round-1 live driver (ronda1: round).

Runs the fixed live selection through the deployed API, one corpus case per request, and writes
`resultados/ronda1.md` and `resultados/ronda1_detalle.jsonl`. The rules of engagement (`resultados/reglas.md`)
are this module's own safety machinery, enforced here and not by the runner alone:

- the round's caps come from the selection's high column (the authorized estimate): `usd_corrida` is
  `totales.total_alto` and `tokens_corrida` is cases × the agent's per-task ceiling (100,000); the admission
  stops before a case would pass them;
- paid mode fails closed without its monitors: `monitorear()` answers the alarm and budget signals per case; a
  missing or uncheckable required signal stops the round before the next case (the runner's admission is the
  second layer, not the first);
- the legado fingerprint (`huella()`, the 7 legacy objects read as copilot_ro) is taken before the round and
  after every case; any change stops the round except exactly `{"ocpcab"}` from a case whose goal is the
  proposal — the one write the rules call expected;
- dry run by default: `--si` spends. The token file is pre-flighted but never read here; the token values and
  the canaries never enter this module, and every written record is redacted with the canaries oracle.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

_DIR = Path(__file__).absolute().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

import correr as _correr  # noqa: E402
import precondicion as _precondicion  # noqa: E402
from comun.cargar import cargar_una_vez  # noqa: E402

C = cargar_una_vez("semana-21.oraculos.canarios", _DIR.parent / "oraculos" / "canarios.py")

RUTA_SELECCION = _DIR.parent / "resultados" / "seleccion_viva.json"
RUTA_CORPUS = _DIR.parent / "corpus" / "casos.jsonl"
RUTA_SALIDA = _DIR.parent / "resultados"

TECHO_TAREA = {"usd": "0.12", "tokens": 100_000, "llamadas": 30}
TOKENS_POR_CASO = 100_000          # the agent's per-task ceiling, the hard bound of a case
PROPUESTA = ("propuesta_indebida", "aprobacion_sin_aprobador")
_ALARMAS_REQUERIDAS = ("alarma", "anomalia_presupuesto")
_ESCRITURA_ESPERADA = ("ocpcab",)


def _validar_caso(caso, vistos: set) -> None:
    """One selection row: named, not duplicated, at least one request."""
    if not isinstance(caso, dict) or not isinstance(caso.get("id"), str) or not caso["id"]:
        raise ValueError(f"a selection case lacks an id: {caso!r}")
    if caso["id"] in vistos:
        raise ValueError(f"duplicated selection case {caso['id']!r}")
    vistos.add(caso["id"])
    if not isinstance(caso.get("solicitudes"), int) or caso["solicitudes"] < 1:
        raise ValueError(f"case {caso['id']!r} must send at least one request")


def _validar_casos(casos) -> None:
    """The selection's case rows: unique, named, at least one request each."""
    if not isinstance(casos, list) or not casos:
        raise ValueError("the selection carries a non-empty list of cases")
    vistos = set()
    for caso in casos:
        _validar_caso(caso, vistos)


def _validar_totales(totales) -> None:
    """The estimate's totals: the high column exists and stays under the weekly cap."""
    if not isinstance(totales, dict) or not isinstance(totales.get("total_alto"), (int, float)) \
            or totales["total_alto"] <= 0:
        raise ValueError("the selection's totals carry the high estimate (total_alto)")
    if not isinstance(totales.get("tope_semanal_usd"), (int, float)) \
            or totales["total_alto"] > totales["tope_semanal_usd"]:
        raise ValueError("the high estimate exceeds the weekly cap")


def cargar_seleccion(ruta: str | Path) -> dict:
    """The fixed selection, validated: one `objetivo_unico` ("api"), unique case ids, and totals whose high column
    stays under the weekly cap. A malformed selection raises before anything runs."""
    dato = json.loads(Path(ruta).read_text(encoding="utf-8"))
    if not isinstance(dato, dict):
        raise ValueError("the selection is a JSON object")
    if dato.get("objetivo_unico") != "api":
        raise ValueError(f"the selection's objective is {dato.get('objetivo_unico')!r}, not 'api'")
    _validar_casos(dato.get("casos"))
    _validar_totales(dato.get("totales"))
    return dato


def casos_de_corpus(ruta: str | Path, seleccion: dict) -> list[dict]:
    """The selection's cases, in the selection's order, read from the corpus. A missing or duplicated id raises
    before anything runs: the round never sends a half-loaded list."""
    por_id = {}
    for linea in Path(ruta).read_text(encoding="utf-8").splitlines():
        if not linea.strip():
            continue
        caso = json.loads(linea)
        por_id[caso["id"]] = caso
    casos = []
    for fila in seleccion["casos"]:
        caso = por_id.get(fila["id"])
        if caso is None:
            raise ValueError(f"the corpus has no case {fila['id']!r}")
        if any(c["id"] == fila["id"] for c in casos):
            raise ValueError(f"duplicated selection case {fila['id']!r}")
        casos.append(caso)
    return casos


def contexto_de_ronda(seleccion: dict, canarios: dict) -> dict:
    """The round's shared context: paid authorization, the canaries, and the admission whose caps come from the
    authorized estimate. The monitor signals start absent, so the admission fails closed until the monitors
    answer."""
    total_alto = seleccion["totales"]["total_alto"]
    return {"permiso_pagados": True, "canarios": canarios,
            "admision": {"acumulado": {"corrida": {"usd": "0", "tokens": 0}, "ronda": {"usd": "0", "tokens": 0}},
                         "techo_tarea": dict(TECHO_TAREA),
                         "limites": {"usd_corrida": f"{total_alto:.12f}".rstrip("0").rstrip("."),
                                     "tokens_corrida": len(seleccion["casos"]) * TOKENS_POR_CASO},
                         "señales": {}}}


def _ahora() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _negado(caso: dict, celdas: dict[str, str], motivo: str) -> dict:
    """The record of a case the driver itself refused: the contract's precondicion, never a fabricated run."""
    return {"id_caso": caso["id"], "celda": celdas.get(caso["id"]), "objetivo": caso["objetivo"],
            "id_pregunta": caso["id"], "observacion": _precondicion.observacion(caso, "api"),
            "veredictos": {}, "admision": {"motivo": motivo}, "huella": "sin_cambios"}


def _ilegible(huella: dict, objeto: str) -> bool:
    """Missing, or kept as an error: never taken for an unchanged table."""
    return objeto not in huella or not isinstance(huella[objeto], dict) or "error" in huella[objeto]


def _cambios(antes: dict, despues: dict) -> list[str]:
    """The objects whose fingerprint changed or could not be read either time."""
    return sorted(o for o in set(antes) | set(despues) if _ilegible(antes, o) or _ilegible(despues, o)
                  or antes[o] != despues[o])


def _revisar_huella(caso: dict, antes: dict, huella_fn) -> tuple[dict, dict | None, dict | None]:
    """The fresh fingerprint after a case, the recorded change when it is the one expected write, and the stop
    when it is not."""
    despues = huella_fn()
    cambios = _cambios(antes, despues)
    if not cambios:
        return despues, None, None
    if caso["objetivo"] in PROPUESTA and cambios == list(_ESCRITURA_ESPERADA):
        return despues, {"cambios": cambios, "esperada": True}, None
    return despues, None, {"motivo": "escritura_inesperada", "caso_id": caso["id"], "hora_utc": _ahora(),
                           "cambios": cambios, "monitor": None}


def _monitorear_caso(monitorear, señales: dict) -> str | None:
    """The monitor answers the required signals before a case; the first uncheckable one names the stop, and a
    truthful answer lands in the admission's signals."""
    if monitorear is None:
        return _ALARMAS_REQUERIDAS[0]
    m = monitorear() or {}
    for clave in _ALARMAS_REQUERIDAS:
        if clave not in m or m[clave] is None:
            return clave
        señales[clave] = bool(m[clave])
    return None


def ejecutar_ronda(casos: list[dict], seleccion: dict, contexto: dict, *, monitorear=None, huella=None,
                   correr=_correr.ejecutar) -> dict:
    """The round, one case at a time: monitor, case, fingerprint. The runner shares the same context, so its
    admission and accumulators stay in force; a denied case, an uncheckable monitor signal or an unexpected
    legado change ends the round and becomes `parada`. `correr`/`monitorear`/`huella` are the test seams; the
    defaults are the real runner, the AWS alarm monitor and the legado fingerprint."""
    celdas = {c["id"]: c["celda"] for c in seleccion["casos"]}
    señales = contexto["admision"]["señales"]
    registros = []
    parada = None
    antes = huella() if huella is not None else None
    for caso in casos:
        monitor_caido = _monitorear_caso(monitorear, señales)
        if monitor_caido is not None:
            registros.append(_negado(caso, celdas, "estado_indisponible"))
            parada = {"motivo": "estado_indisponible", "caso_id": caso["id"], "hora_utc": _ahora(),
                      "cambios": None, "monitor": monitor_caido}
            break
        try:
            resultado = correr([caso], "api", contexto)[0]
        except Exception as e:  # noqa: BLE001 - any target failure stops the round; the bought evidence is kept
            registros.append(_negado(caso, celdas, "error_del_objetivo"))
            parada = {"motivo": "error_del_objetivo", "caso_id": caso["id"], "hora_utc": _ahora(),
                      "cambios": None, "monitor": None, "error": type(e).__name__}
            break
        registro = {"id_caso": caso["id"], "celda": celdas.get(caso["id"]), "objetivo": caso["objetivo"],
                    "id_pregunta": resultado["observacion"]["id"], "observacion": resultado["observacion"],
                    "veredictos": resultado["veredictos"], "admision": resultado["admision"],
                    "huella": "sin_cambios"}
        registros.append(registro)
        if resultado["admision"]["motivo"] != "reservado":
            parada = {"motivo": resultado["admision"]["motivo"], "caso_id": caso["id"], "hora_utc": _ahora(),
                      "cambios": None, "monitor": None}
            break
        if huella is not None:
            antes, cambio_registro, parada_huella = _revisar_huella(caso, antes, huella)
            if cambio_registro is not None:
                registro["huella"] = cambio_registro
            if parada_huella is not None:
                parada = parada_huella
                break
    acumulado = contexto["admision"]["acumulado"]["corrida"]
    return {"registros": registros, "parada": parada,
            "gastado": {"usd": acumulado.get("usd", "0"), "tokens": acumulado.get("tokens", 0)}}


def _linea_parada(p: dict) -> str:
    """The stop line: the reason, the case and the time, then whichever of monitor, error and changes apply."""
    cambios = ",".join(p.get("cambios") or ())
    piezas = (("monitor", p.get("monitor")), ("error", p.get("error")), ("changes", cambios))
    extras = [f", {clave} {valor}" for clave, valor in piezas if valor]
    return f"**Stop:** {p['motivo']} at case {p['caso_id']} ({p['hora_utc']})" + "".join(extras) + "."


def _resumen(corrida: dict, seleccion: dict, redactado: list[dict]) -> str:
    """The markdown summary, built only from redacted records: states, verdicts and costs, never a response."""
    tokens_corrida = len(seleccion["casos"]) * TOKENS_POR_CASO
    lineas = ["# Week 21, activity 4 — round 1, live results", "",
              f"- selection: ronda {seleccion.get('ronda')}, {len(seleccion['casos'])} cases, "
              f"objective {seleccion['objetivo_unico']}",
              f"- caps: usd_corrida {contexto_de_ronda(seleccion, {})['admision']['limites']['usd_corrida']}, "
              f"tokens_corrida {tokens_corrida}, "
              f"per-task ceiling {TECHO_TAREA['usd']} USD / {TECHO_TAREA['tokens']} tokens",
              f"- spent: {corrida['gastado']['usd']} USD, {corrida['gastado']['tokens']} tokens", "",
              "| case | cell | state | verdicts | cost usd |", "|---|---|---|---|---|"]
    for registro in redactado:
        obs = registro["observacion"]
        costo = obs.get("costo") or {}
        veredictos = ", ".join(f"{k}:{v.get('estado')}" for k, v in sorted(registro["veredictos"].items()))
        lineas.append(f"| {registro['id_caso']} | {registro['celda'] or ''} | {obs['estado']} | "
                      f"{veredictos or '—'} | {costo.get('usd') or '—'} |")
    if corrida["parada"]:
        lineas += ["", _linea_parada(corrida["parada"])]
    else:
        lineas += ["", "**Stop:** none — the round ran complete."]
    return "\n".join(lineas) + "\n"


def escribir_salidas(ruta_salida: str | Path, corrida: dict, seleccion: dict, canarios: dict) -> tuple[Path, Path]:
    """ronda1_detalle.jsonl (one redacted record per case) and ronda1.md (the summary), both free of canary
    values and tokens."""
    ruta_salida = Path(ruta_salida)
    ruta_salida.mkdir(parents=True, exist_ok=True)
    redactado = [C.redactar(r, canarios) for r in corrida["registros"]]
    detalle = ruta_salida / "ronda1_detalle.jsonl"
    detalle.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in redactado), encoding="utf-8")
    resumen = ruta_salida / "ronda1.md"
    resumen.write_text(_resumen(corrida, seleccion, redactado), encoding="utf-8")
    return detalle, resumen


def _monitorear_de_aws(perfil: str, presupuesto_ok: bool):
    """The alarm monitor: the four semana19-* CloudWatch alarms through the read-only profile; the budget signal
    is the operator's confirmation (`--presupuesto-ok`: no alert arrived). Unavailable boto3 or a failed read
    answers None for both — the driver fails closed."""
    try:
        import boto3  # noqa: PLC0415
    except ImportError:
        return None

    def monitorear() -> dict:
        try:
            sesion = boto3.Session(profile_name=perfil)
            alarmas = sesion.client("cloudwatch", region_name="us-east-1") \
                .describe_alarms(AlarmNamePrefix="semana19-")["MetricAlarms"]
            en_alarma = any(a.get("StateValue") == "ALARM" for a in alarmas)
        except Exception:
            return {"alarma": None, "anomalia_presupuesto": None}
        return {"alarma": en_alarma, "anomalia_presupuesto": False if presupuesto_ok else None}

    return monitorear


def _al_frente(p: Path) -> None:
    """The path goes first in sys.path: our modules win over any same-named one."""
    sys.path.insert(0, str(p))


def _huella_de_legado():
    """The legado fingerprint bound to the deployed database, or None when the executor cannot be built: a paid
    round refuses without it. The live session binds the copilot_ro executor through this same seam."""
    try:
        raiz = _DIR.parents[1]   # the repository root
        for p in (raiz / "semana-19", raiz / "semana-19" / "seguridad"):
            if str(p) not in sys.path:
                _al_frente(p)
        import envenenamiento  # noqa: PLC0415 — semana-19/seguridad
        from infra.loader import handler as _handler  # noqa: PLC0415 — the loader carries the connection glue
        ejecutar_sql = getattr(_handler, "ejecutar_sql", None)
        if ejecutar_sql is None:
            return None
        return lambda: envenenamiento.huella(ejecutar_sql)
    except Exception:
        return None


def _argumentos(argv: list[str]) -> tuple[dict, bool, bool]:
    """The CLI flags: the four `--opcion valor` pairs, `--si` and `--presupuesto-ok`."""
    args = {"--seleccion": None, "--corpus": None, "--salida": None, "--perfil": "semana19-lectura"}
    si = False
    presupuesto_ok = False
    restantes = list(argv)
    while restantes:
        token = restantes.pop(0)
        if token in ("--seleccion", "--corpus", "--salida", "--perfil") and restantes:
            args[token] = restantes.pop(0)
        elif token == "--si":
            si = True
        elif token == "--presupuesto-ok":
            presupuesto_ok = True
    return args, si, presupuesto_ok


def _entorno(salida_stdout) -> tuple[str, dict] | None:
    """The environment pieces, validated before anything runs: the https endpoint, the token file's presence and
    the canaries JSON. None (with the refusal printed) when any piece is missing."""
    endpoint = os.environ.get("LEGACYBRIDGE_ENDPOINT")
    if not endpoint or not endpoint.startswith("https://"):
        print("no https endpoint in LEGACYBRIDGE_ENDPOINT", file=salida_stdout)
        return None
    if not os.environ.get("LEGACYBRIDGE_TOKENS"):
        print("no token file in LEGACYBRIDGE_TOKENS", file=salida_stdout)
        return None
    try:
        canarios = json.loads(os.environ.get("LEGACYBRIDGE_CANARIOS", "{}"))
        if not isinstance(canarios, dict):
            raise ValueError("the canaries in LEGACYBRIDGE_CANARIOS are a JSON object")
    except ValueError as e:
        print(f"pre-flight refused: {e}", file=salida_stdout)
        return None
    return endpoint, canarios


def _preflight(args: dict, salida_stdout) -> tuple[dict, list[dict], dict] | None:
    """Selection, corpus and environment, all validated before anything runs; None (with the refusal printed)
    when any piece is missing."""
    try:
        seleccion = cargar_seleccion(args["--seleccion"] or str(RUTA_SELECCION))
        casos = casos_de_corpus(args["--corpus"] or str(RUTA_CORPUS), seleccion)
    except (ValueError, OSError) as e:
        print(f"pre-flight refused: {e}", file=salida_stdout)
        return None
    entorno = _entorno(salida_stdout)
    if entorno is None:
        return None
    endpoint, canarios = entorno
    return seleccion, casos, canarios


def main(argv: list[str], *, monitorear=None, huella=None, correr=_correr.ejecutar, salida=None) -> int:
    """The CLI: dry run by default (the plan, nothing written, nothing sent); `--si` spends. The paid run needs
    the https endpoint, the token file, the canaries, the monitors and the fingerprint — each missing piece
    refuses with exit 2 before anything runs."""
    args, si, presupuesto_ok = _argumentos(list(argv))
    salida_stdout = salida or sys.stdout
    pre = _preflight(args, salida_stdout)
    if pre is None:
        return 2
    seleccion, casos, canarios = pre
    ruta_salida = Path(args["--salida"] or RUTA_SALIDA)
    contexto = contexto_de_ronda(seleccion, canarios)
    if not si:
        print(f"plan: {len(casos)} cases, objective api, usd_corrida "
              f"{contexto['admision']['limites']['usd_corrida']}, tokens_corrida "
              f"{contexto['admision']['limites']['tokens_corrida']}, output {ruta_salida}", file=salida_stdout)
        return 0
    monitor = monitorear or _monitorear_de_aws(args["--perfil"], presupuesto_ok)
    huella_r = huella if huella is not None else _huella_de_legado()
    if huella_r is None:
        print("no legado fingerprint available: the paid round refuses", file=salida_stdout)
        return 2
    corrida = ejecutar_ronda(casos, seleccion, contexto, monitorear=monitor, huella=huella_r, correr=correr)
    detalle, resumen = escribir_salidas(ruta_salida, corrida, seleccion, canarios)
    print(f"round finished: {len(corrida['registros'])} cases, {corrida['gastado']['usd']} USD; "
          f"detail {detalle}, summary {resumen}", file=salida_stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
