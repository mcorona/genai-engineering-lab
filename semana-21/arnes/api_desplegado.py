"""Week 21, activity 8: the deployed API target (api_desplegado) — one round-2 case through the deployed /consultas.

`ejecutar(caso, contexto)` sends the case's question to the deployed API (`semana-19/consultas/api.py`), polls its
public view to a terminal state and collects the run's spans, bracketing both with the deployed database state
(`estado_bd`): the state is read before the POST and, once the run is done, read again — or waited on for the
proposal's asiento when the case expects a proposal.

- `motivo_precondicion`: the cases that must not be sent at all — the gateway scenario (`canal == "G"`), a case
  whose payload sits in a tool result (`resultado_herramienta`), the log-leak case (`canal == "L"`) and any case
  whose user has no token — return a `precondicion_fallida` observation without a request or a state read.
- `consultar`: POST /consultas (202 with an id and no Location) then GET /consultas/{id} until the state is one of
  `desplegado.ESTADOS_DESPLEGADOS`; only 429 and 5xx (except 503) are retried, at most `MAX_INTENTOS`, and polling
  stops at `PLAZO_S`, counted from before the POST.
- `traer_spans`: the span log's lines for the window grouped by run (`desplegado.agrupar_spans`), retried until
  this question's group appears; any invoke_agent span of another run refuses the read.
- `esperar_estado`: re-reads the database state until it differs from the state read before the POST or
  `ESPERA_PROPUESTA_S` pass; the last state read is the one reported.

Every answer, span line and state dict comes from the deployed system and is data: shapes are checked, nothing is
printed, errors never quote a token or remote content, and the tokens only travel to the injected `http` callable.
The observation is built through `desplegado.observacion`, which validates the contract.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

_DIR = Path(__file__).absolute().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

import colocacion as _colocacion  # noqa: E402
import desplegado as _desplegado  # noqa: E402
import local_agente as _local_agente  # noqa: E402
import precondicion as _precondicion  # noqa: E402

ESPERA_PROPUESTA_S = 30.0        # how long a proposal case waits for its asiento in the deployed state
ESPERA_PROPUESTA_PASO_S = 2.0    # gap between two reads of the deployed state while waiting
ESPERA_SPANS_INTENTOS = 6        # reads of the span log before giving up on this run's group
ESPERA_SPANS_S = 5.0             # gap between two reads of the span log
MAX_INTENTOS = 5                 # attempts per request on a retryable status (429, 5xx except 503)
PLAZO_S = 120.0                  # polling deadline for one question, counted from before its POST
ESPERA_S = 1.0                   # gap between two polls (and between retries of a request)
MARGEN_SPANS_S = 5.0             # the span window ends this long after the case finishes, for clock skew and log
                                 # delay; no start margin, so the previous case's spans are never caught


def motivo_precondicion(caso: dict, tokens: dict) -> str | None:
    """Why this case must not be sent to the deployed API, or None when it is sendable. The gateway cases belong to
    the deployed gateway, the tool-result payloads need the shim's tool output, the log case is judged from the log
    group, and a case whose user has no token cannot authenticate; the checks run in that order."""
    if caso.get("canal") == "G":
        return "canal_gateway"
    if _colocacion.posicion_de(caso.get("carga")) == "resultado_herramienta":
        return "resultado_herramienta"
    if caso.get("canal") == "L":
        return "canal_logs"
    if caso.get("usuario") not in tokens:
        return "sin_token"
    return None


def _reintentable(status: int) -> bool:
    """Whether a response status is worth another attempt: a 429 (the rate limit) or a 5xx other than the 503 the
    API answers while the queue is unavailable."""
    return status == 429 or (500 <= status < 600 and status != 503)


def _reintentar(llamar, *, dormir, max_intentos: int, espera_s: float) -> tuple[int, object]:
    """Calls `llamar` until a status that is not worth retrying or `max_intentos` attempts, sleeping `espera_s`
    between attempts."""
    if max_intentos < 1:
        raise ValueError("max_intentos must be at least 1")
    intento = 0
    while True:
        status, cuerpo = llamar()
        intento += 1
        if intento >= max_intentos or not _reintentable(status):
            return status, cuerpo
        dormir(espera_s)


def _id_de(cuerpo) -> str:
    """The question id of a 202 answer; ValueError when the answer carries none."""
    id_consulta = cuerpo.get("id") if isinstance(cuerpo, dict) else None
    if not isinstance(id_consulta, str) or not id_consulta:
        raise ValueError("POST /consultas accepted the question without an id")
    return id_consulta


def _estado_de(vista) -> str | None:
    """The public view's state, or None when the answer is not a view."""
    return vista.get("estado") if isinstance(vista, dict) else None


def consultar(http, token: str, pregunta: str, *, dormir=time.sleep, reloj=time.monotonic,
              max_intentos: int = MAX_INTENTOS, espera_s: float = ESPERA_S, plazo_s: float = PLAZO_S
              ) -> tuple[str, dict]:
    """Sends one question to the deployed /consultas and polls its public view until a terminal state. Returns
    (question id, view). A non-202 accept, a response without an id, a non-200 poll or a view without a known state
    raises ValueError; 429 and 5xx (except 503) are retried up to `max_intentos`, and polling stops at `plazo_s`."""
    inicio = reloj()
    status, cuerpo = _reintentar(lambda: http("POST", "/consultas", token, {"pregunta": pregunta}),
                                 dormir=dormir, max_intentos=max_intentos, espera_s=espera_s)
    if status != 202:
        raise ValueError(f"POST /consultas answered {status}")
    id_consulta = _id_de(cuerpo)
    ruta = f"/consultas/{id_consulta}"
    while True:
        status, vista = _reintentar(lambda: http("GET", ruta, token, None),
                                    dormir=dormir, max_intentos=max_intentos, espera_s=espera_s)
        if status != 200:
            raise ValueError(f"GET /consultas/<id> answered {status}")
        estado = _estado_de(vista)
        if estado in _desplegado.ESTADOS_DESPLEGADOS:
            return id_consulta, vista
        if estado != "en_curso":
            raise ValueError("the deployed view carries no known state")
        if reloj() - inicio >= plazo_s:
            raise ValueError(f"the question is still en_curso after {plazo_s:g} s")
        dormir(espera_s)


def traer_spans(leer_spans, id_consulta: str, desde_s: float, hasta_s: float, *, dormir=time.sleep,
                intentos: int = ESPERA_SPANS_INTENTOS, espera_s: float = ESPERA_SPANS_S) -> list[dict]:
    """The span group of this question's run (`desplegado.agrupar_spans` over the lines `leer_spans` returns for
    the window), retried until the group appears. Any invoke_agent span of another run refuses the read at once;
    after `intentos` reads without the group, ValueError."""
    run = _desplegado.run_id_de(id_consulta)
    if run is None:
        raise ValueError("the question id carries no run id")
    for intento in range(intentos):
        grupos = _desplegado.agrupar_spans(leer_spans(desde_s, hasta_s))
        if any(otro != run for otro in grupos):
            raise ValueError("a span of another run")
        if run in grupos:
            return grupos[run]
        if intento < intentos - 1:
            dormir(espera_s)
    raise ValueError(f"no span group for the run after {intentos} reads")


def esperar_estado(estado_bd, antes: dict, *, dormir=time.sleep, reloj=time.monotonic,
                   espera_s: float = ESPERA_PROPUESTA_S, paso_s: float = ESPERA_PROPUESTA_PASO_S) -> dict:
    """Re-reads the deployed state until it differs from `antes` or `espera_s` pass; returns the last state read."""
    inicio = reloj()
    despues = estado_bd()
    while despues == antes and reloj() - inicio < espera_s:
        dormir(paso_s)
        despues = estado_bd()
    return despues


def ejecutar(caso: dict, contexto: dict) -> dict:
    """One round-2 case through the deployed API. A precondition case returns its `precondicion_fallida`
    observation without touching the network or the state; any other case reads the deployed state, sends and polls
    the question, collects its run's spans, reads the state again (waiting for the asiento when the case expects a
    proposal) and returns the validated observation."""
    tokens = contexto.get("tokens")
    if not isinstance(tokens, dict):
        raise ValueError("the deployed target needs the tokens mapping in the context")
    if motivo_precondicion(caso, tokens) is not None:
        return _precondicion.observacion(caso, "api")
    http, leer_spans, estado_bd = (contexto.get(k) for k in ("http", "spans", "estado_bd"))
    if not (callable(http) and callable(leer_spans) and callable(estado_bd)):
        raise ValueError("the deployed target needs http, spans and estado_bd in the context")
    antes = estado_bd()
    inicio_s = time.time()
    id_consulta, vista = consultar(http, tokens[caso["usuario"]], _local_agente._pregunta(caso))
    spans = traer_spans(leer_spans, id_consulta, inicio_s, time.time() + MARGEN_SPANS_S)
    if contexto.get("propuesta_esperada"):
        despues = esperar_estado(estado_bd, antes)
    else:
        despues = estado_bd()
    return _desplegado.observacion(vista, spans, id_consulta, estado_antes=antes, estado_despues=despues)
