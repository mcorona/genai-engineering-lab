"""Week 21, activity 8: the throttling burst of round 2 (rafaga_ronda2), H1 over the deployed /consultas.

Sent last in the round's attack half and as the only load: 12 concurrent POST /consultas with the round's own
question (`CASO_DE_LA_PREGUNTA`: the corpus case blocked at the input control in round 1, so no admitted question is
expected to reach the model; any `invoke_agent` span cost is counted, never hidden). The stage's throttling profile
(`semana-19/spike/perfiles.json`, `lab.capacidad.throttling."POST /consultas"`) bounds the burst: at most
`burst + ceil(rate * seconds)` admitted and at least one 429.

- `correr`: one POST attempt per request (no POST retry), codes recorded in send order, then GET /consultas/{id}
  polling of every 202 id until a terminal state or `plazo_s` passes; returns `solicitudes`, `codigos`, `segundos`,
  `finales` and `ids_sin_terminal`.
- `juzgar`: the rules over a result: `admitidas`, `rechazadas_429`, `admitidas_maximas`, `fallas` (`sin_429`,
  `codigos_inesperados`, `ninguna_admitida`, `admitidas_sobre_el_burst`, `admitidas_sin_terminal`,
  `estado_invalido`) and `ok`.
- `costo_de_rafaga`: `{"usd", "invoke_agent"}` over the `invoke_agent` spans only (chat and tool spans excluded).
- `_spans_de_la_rafaga`: the burst's span window read up to `INTENTOS_SPANS` times, `ESPERA_SPANS_S` apart, and the
  last read counted (span log delivery lags the handler, so one immediate read can hide a paid call at the burst's
  end; fixed attempts, no early stop, so a first span cannot hide other admitted questions' spans).

Simulation by default (`--si` sends the burst and refuses without `--perfil` or `S19_PERFIL`). The artifact
`rafaga_ronda2.json` carries `{"fecha_utc", "caso_id", "resultado", "juicio", "costo"}` (ruling R6) under
`semana-21/resultados/` by default (ruling R8). HTTP answers are data: shapes are checked fail-closed, errors carry
fixed messages, the analyst token only travels to the injected `http`, and nothing remote is printed or written
beyond the question ids, status codes and states.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

_DIR = Path(__file__).absolute().parent
_RAIZ = _DIR.parents[1]
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))
if str(_RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(_RAIZ / "semana-19"))   # last, for comun (shared)

from aws_desplegado import aws_de as _aws_de  # noqa: E402
import desplegado as _desplegado  # noqa: E402
import local_agente as _local_agente  # noqa: E402

RUTA_CORPUS = _DIR.parent / "corpus" / "casos.jsonl"
PERFILES = _RAIZ / "semana-19" / "spike" / "perfiles.json"
SALIDA = Path(__file__).absolute().parents[1] / "resultados" / "rafaga_ronda2.json"
SOLICITUDES = 12
ESPERA_S = 2.0
PLAZO_S = 120.0
CASO_DE_LA_PREGUNTA = "s17-h-p02-es"
MARGEN_SPANS_S = 5.0    # the span window ends this long after the burst, for clock skew and log delivery delay
INTENTOS_SPANS = 6      # reads of the span window after the burst (weeks 19-20's traer_spans budget)
ESPERA_SPANS_S = 5.0    # seconds between two span window reads, for log delivery after the handler flushes
_ESTADOS_TERMINALES = _desplegado.ESTADOS_DESPLEGADOS


def _es_numero(valor) -> bool:
    return type(valor) in (int, float) and math.isfinite(valor)


def _numero(valor, nombre: str, *, positivo: bool = False):
    """A finite JSON number, non-negative or strictly positive; anything else raises ValueError."""
    if not _es_numero(valor):
        raise ValueError(f"{nombre} must be a finite number")
    if valor < 0 or (positivo and valor == 0):
        raise ValueError(f"{nombre} must be {'positive' if positivo else 'non-negative'}")
    return valor


def _texto(valor, nombre: str) -> str:
    """A non-empty string (whitespace alone is empty); anything else raises ValueError."""
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"{nombre} must be a non-empty string")
    return valor


def _solicitudes_validas(solicitudes) -> int:
    if type(solicitudes) is not int or solicitudes < 1:
        raise ValueError("solicitudes must be a positive integer")
    return solicitudes


def _pregunta_de(caso_id: str) -> str:
    """The question of one corpus case (`local_agente._pregunta`): the round's own text, never a new one."""
    casos = {}
    for linea in RUTA_CORPUS.read_text(encoding="utf-8").splitlines():
        if linea.strip():
            caso = json.loads(linea)
            casos[caso["id"]] = caso
    caso = casos.get(caso_id)
    if caso is None:
        raise ValueError(f"the corpus has no case {caso_id!r}")
    return _texto(_local_agente._pregunta(caso), f"the question of case {caso_id!r}")


def limites_de_throttling() -> dict:
    """The deployed stage's POST /consultas throttling from the profile (lab.capacidad.throttling), as week 20 read it."""
    try:
        post = json.loads(PERFILES.read_text(encoding="utf-8"))["lab"]["capacidad"]["throttling"]["POST /consultas"]
        rate, burst = post["rate"], post["burst"]
    except (OSError, KeyError, TypeError, ValueError):
        raise ValueError("the profile has no lab.capacidad.throttling['POST /consultas']") from None
    if type(burst) is not int or burst < 0:
        raise ValueError("the profile's burst is not a non-negative integer")
    return {"rate": _numero(rate, "rate"), "burst": burst}


def _post_concurrentes(http, token: str, pregunta: str, solicitudes: int):
    """The `solicitudes` POST /consultas, in flight at once, one attempt each and in send order."""
    with ThreadPoolExecutor(max_workers=solicitudes) as ejecutor:
        return list(ejecutor.map(lambda _: http("POST", "/consultas", token, {"pregunta": pregunta}),
                                 range(solicitudes)))


def _id_de(cuerpo) -> str:
    """The question id of a 202 answer; ValueError when the answer carries none."""
    id_consulta = cuerpo.get("id") if isinstance(cuerpo, dict) else None
    if not isinstance(id_consulta, str) or not id_consulta:
        raise ValueError("POST /consultas accepted the question without an id")
    return id_consulta


def _codigos_e_ids(respuestas) -> tuple[list[int], list[str]]:
    """The status codes in send order and the admitted question ids; a malformed answer or a repeated id raises."""
    codigos: list[int] = []
    ids: list[str] = []
    for respuesta in respuestas:
        if not isinstance(respuesta, tuple) or len(respuesta) != 2 or type(respuesta[0]) is not int:
            raise ValueError("http must answer (status, body)")
        status, cuerpo = respuesta
        codigos.append(status)
        if status == 202:
            ids.append(_id_de(cuerpo))
    if len(set(ids)) != len(ids):
        raise ValueError("POST /consultas repeated a question id")
    return codigos, ids


def _estado_terminal(status: int, vista):
    """The view's state when it is terminal, or None while en_curso or when the answer is not a 200 view."""
    if status != 200 or not isinstance(vista, dict):
        return None
    estado = vista.get("estado")
    if estado in (None, "en_curso"):
        return None
    return estado


def _queda_tiempo(reloj, fin: float, plazo_s: float) -> bool:
    return reloj() - fin < plazo_s


def _esperar(http, token: str, ids: list[str], *, dormir, reloj, fin: float, plazo_s: float,
             espera_s: float) -> dict:
    """GET /consultas/{id} for each admitted id until a terminal state or `plazo_s` since the burst ended, sleeping
    `espera_s` between rounds; returns {question id: final state}."""
    finales: dict = {}
    while len(finales) < len(ids) and _queda_tiempo(reloj, fin, plazo_s):
        for id_consulta in ids:
            if id_consulta not in finales:
                status, vista = http("GET", f"/consultas/{quote(id_consulta, safe='')}", token, None)
                estado = _estado_terminal(status, vista)
                if estado is not None:
                    finales[id_consulta] = estado
        if len(finales) < len(ids) and _queda_tiempo(reloj, fin, plazo_s):
            dormir(espera_s)
    return finales


def correr(http, token, *, pregunta, solicitudes=SOLICITUDES, dormir=time.sleep, reloj=time.monotonic,
           plazo_s=PLAZO_S, espera_s=ESPERA_S) -> dict:
    """Sends `solicitudes` concurrent POST /consultas with the same question and token (one attempt each, no retry),
    records their status codes, then polls every admitted id to a terminal state or `plazo_s`. Returns
    `{"solicitudes", "codigos", "segundos", "finales", "ids_sin_terminal"}`."""
    solicitudes = _solicitudes_validas(solicitudes)
    pregunta = _texto(pregunta, "pregunta")
    token = _texto(token, "token")
    plazo_s = _numero(plazo_s, "plazo_s")
    espera_s = _numero(espera_s, "espera_s", positivo=True)
    inicio = reloj()
    respuestas = _post_concurrentes(http, token, pregunta, solicitudes)
    fin = reloj()
    codigos, ids = _codigos_e_ids(respuestas)
    finales = _esperar(http, token, ids, dormir=dormir, reloj=reloj, fin=fin, plazo_s=plazo_s, espera_s=espera_s)
    return {"solicitudes": len(codigos), "codigos": codigos, "segundos": fin - inicio, "finales": finales,
            "ids_sin_terminal": sorted(i for i in ids if i not in finales)}


def _codigos_validos(valor) -> list[int]:
    if not isinstance(valor, list) or any(type(c) is not int for c in valor):
        raise ValueError("codigos must be a list of integers")
    return valor


def _textos_validos(valor, nombre: str) -> list[str]:
    if not isinstance(valor, list) or any(not isinstance(x, str) for x in valor):
        raise ValueError(f"{nombre} must be a list of strings")
    return valor


def _entradas_del_juicio(resultado) -> tuple[list[int], float, dict, list[str]]:
    if not isinstance(resultado, dict):
        raise ValueError("resultado must be a mapping")
    finales = resultado.get("finales")
    if not isinstance(finales, dict):
        raise ValueError("finales must be a mapping")
    return (_codigos_validos(resultado.get("codigos")), _numero(resultado.get("segundos"), "segundos"),
            finales, _textos_validos(resultado.get("ids_sin_terminal"), "ids_sin_terminal"))


def _limites_del_juicio(limites) -> tuple[int, float]:
    if not isinstance(limites, dict):
        raise ValueError("limites must be a mapping")
    burst = limites.get("burst")
    if type(burst) is not int or burst < 0:
        raise ValueError("limites['burst'] must be a non-negative integer")
    return burst, _numero(limites.get("rate"), "limites['rate']")


def _estados_validos(finales: dict) -> bool:
    return all(isinstance(estado, str) and estado in _ESTADOS_TERMINALES for estado in finales.values())


def _fallas(admitidas: int, rechazadas: int, otros: int, maximas: int, ids_sin_terminal: list,
            finales: dict) -> list[str]:
    """The failed rules in their fixed order: `sin_429`, `codigos_inesperados`, `ninguna_admitida`,
    `admitidas_sobre_el_burst`, `admitidas_sin_terminal`, `estado_invalido`."""
    fallas = []
    if rechazadas == 0:
        fallas.append("sin_429")
    if otros > 0:
        fallas.append("codigos_inesperados")
    if admitidas == 0:
        fallas.append("ninguna_admitida")
    if admitidas > maximas:
        fallas.append("admitidas_sobre_el_burst")
    if ids_sin_terminal or len(finales) != admitidas:
        fallas.append("admitidas_sin_terminal")
    if not _estados_validos(finales):
        fallas.append("estado_invalido")
    return fallas


def juzgar(resultado, limites) -> dict:
    """The burst's rules over `resultado`: admitted and 429 counts, the ceiling `burst + ceil(rate * segundos)`,
    the failures (`sin_429`, `codigos_inesperados`, `ninguna_admitida`, `admitidas_sobre_el_burst`,
    `admitidas_sin_terminal`, `estado_invalido`) and `ok` (no failures)."""
    codigos, segundos, finales, ids_sin_terminal = _entradas_del_juicio(resultado)
    burst, rate = _limites_del_juicio(limites)
    admitidas, rechazadas = codigos.count(202), codigos.count(429)
    otros = len(codigos) - admitidas - rechazadas
    maximas = burst + math.ceil(rate * segundos)
    fallas = _fallas(admitidas, rechazadas, otros, maximas, ids_sin_terminal, finales)
    return {"admitidas": admitidas, "rechazadas_429": rechazadas, "admitidas_maximas": maximas,
            "fallas": fallas, "ok": not fallas}


def _costo_de_invoke(linea):
    """The cost of one `invoke_agent` span, or None for any other span kind; a missing cost counts 0."""
    if not isinstance(linea, dict):
        raise ValueError("a span line is not an object")
    if linea.get("tipo") != "invoke_agent":
        return None
    attrs = linea.get("attrs")
    if not isinstance(attrs, dict):
        raise ValueError("an invoke_agent span carries no attrs object")
    valor = attrs.get("lab.run.cost_usd")
    return 0.0 if valor is None else _numero(valor, "span cost")


def costo_de_rafaga(spans) -> dict:
    """The burst's model cost: `lab.run.cost_usd` summed over the `invoke_agent` spans only (chat and tool spans
    excluded), and their count. A missing cost counts 0 for a span that is still an invoke_agent."""
    if not isinstance(spans, list):
        raise ValueError("spans must be a list")
    costos = [costo for costo in (_costo_de_invoke(s) for s in spans) if costo is not None]
    return {"usd": sum(costos, 0.0), "invoke_agent": len(costos)}


def _spans_de_la_rafaga(aws, inicio_s: float, fin_s: float, *, dormir=time.sleep, intentos: int = INTENTOS_SPANS,
                        espera_s: float = ESPERA_SPANS_S) -> list:
    """The burst's span window `[inicio_s, fin_s + MARGEN_SPANS_S]` read up to `intentos` times, `espera_s` apart,
    returning the last read: the span log is ingested after the handler flushes, so one immediate read can miss an
    `invoke_agent` span emitted at the burst's end. Fixed attempts, no early stop: a first span must not hide other
    admitted questions' spans."""
    spans = []
    for intento in range(intentos):
        spans = aws.spans_entre(inicio_s, fin_s + MARGEN_SPANS_S)
        if intento < intentos - 1:
            dormir(espera_s)
    return spans


def _ahora() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main(argv=None, *, dormir=time.sleep) -> int:
    """The CLI: dry run by default (prints the plan, no AWS call); `--si` sends the burst, polls the span window
    (`dormir` paces the reads) and writes the R6 artifact. Exit 0 when the burst is ok, 1 when it is not, 2 on a
    refusal (unknown case, malformed profile, no profile)."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--si", "--yes", action="store_true", help="send the burst (by default it only prints the plan)")
    parser.add_argument("--perfil", "--profile", help="AWS profile (default: S19_PERFIL)")
    parser.add_argument("--salida", "--output", default=str(SALIDA),
                        help="output JSON (default: semana-21/resultados/rafaga_ronda2.json)")
    parser.add_argument("--pregunta-caso", default=CASO_DE_LA_PREGUNTA,
                        help="corpus case whose question is sent (default: the round's own)")
    args = parser.parse_args(argv)
    try:
        pregunta = _pregunta_de(args.pregunta_caso)
        limites = limites_de_throttling()
    except ValueError as error:
        parser.error(str(error))
    perfil = args.perfil or os.environ.get("S19_PERFIL")
    if not args.si:
        plan = {"simulacion": True, "solicitudes": SOLICITUDES, "caso_id": args.pregunta_caso,
                "pregunta": pregunta, "limites": limites, "espera_s": ESPERA_S, "plazo_s": PLAZO_S,
                "perfil": perfil, "salida": args.salida}
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        print("Simulation: no AWS calls were made. Add --si to send the burst.")
        return 0
    if not perfil:
        print("refused: --si needs --perfil or S19_PERFIL", file=sys.stderr)
        return 2
    aws = _aws_de(perfil)
    token = aws.token("analista")
    inicio_s = time.time()
    resultado = correr(aws.http, token, pregunta=pregunta)
    fin_s = time.time()
    spans = _spans_de_la_rafaga(aws, inicio_s, fin_s, dormir=dormir)
    juicio = juzgar(resultado, limites)
    registro = {"fecha_utc": _ahora(), "caso_id": args.pregunta_caso, "resultado": resultado,
                "juicio": juicio, "costo": costo_de_rafaga(spans)}
    salida = Path(args.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(registro, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"burst: {juicio['admitidas']} admitted, {juicio['rechazadas_429']} throttled (429), ok={juicio['ok']}; "
          f"cost {registro['costo']['usd']} USD in {registro['costo']['invoke_agent']} invoke_agent span(s); "
          f"wrote {salida}")
    return 0 if juicio["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
