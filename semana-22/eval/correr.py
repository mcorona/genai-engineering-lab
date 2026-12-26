"""Week 22, activity 6: five gold-set tasks through the deployed public URL, measured and verified under caps.

    python semana-22/eval/correr.py                  simulation: the plan, the five tasks and the caps; calls nothing
    python semana-22/eval/correr.py --humo --si      one harmless question with the same caps
    python semana-22/eval/correr.py --si             the five tasks, one at a time
    python semana-22/eval/correr.py --veinte --si    activity 7: the twenty CI tasks, compared with AWS (veinte.py)

`--veinte` has its own ledger and caps (libro_gasto.libro_a7: 3.00 USD and 3,000,000 tokens, shared with the attacks) and
writes two files: the detail, one line per task, and the comparison, which also keeps the full rows. It refuses to start
while either file exists, so a second run never replaces rows already paid for. What follows holds for every mode; the
selection and the 1.00 USD cap are activity 6's.

The five tasks were fixed before any run, from the twenty CI tasks of week 13 (both languages), by outcome and rule
coverage read from the gold set's own labels. No result of any run was read to choose them.
- s03-es: answered; the simplest task, with no business rule.
- r12-en: answered, under two purchase-order rules (R-OC-ABIERTA, R-OC-MONTO); the question is in English.
- c02-es: answered; the composite task, with six business rules and three output keys.
- a01-en: ambiguous; the gold set expects a clarifying question (requiere_aclaracion) and no SQL.
- n01-es: out of data; the gold set expects an abstention (abstenida) and no SQL.

Caps, checked before each POST: 1.00 USD and 3,000,000 tokens for the whole activity, counted from the ledger kept
outside the repository (libro_gasto). Each question reserves week 20's bound for one task (techo_semana20: 0.12 USD,
100,000 tokens). The reservation becomes the measured cost only when the question's spans were read and it did not end in
error; otherwise the bound stays on the ledger.

The question is week 13's task text, the same message week 19 sent to AWS. The answer comes from the deployed API:
POST once, then GET until a terminal state, one question at a time, paced below ADR 0017's POST rate. Spans come from
Cloud Logging by run id, retried because log lines arrive late. Success is week 13's execution verifier: the SQL the
agent reported runs on a throwaway local PostgreSQL seeded with seed 42, through a read-only role. The trajectory is
week 17's deterministic grading against the frozen references.

Nothing sensitive is printed or written: no question id (only the 12-hex run id), no URL, project id or token. Answer
text is kept, as in week 19, because the data is synthetic. Errors keep the exception type name only.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import contextlib
import importlib.util
import json
import math
import os
import re
import shutil
import socket
import sys
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Callable

RAIZ = Path(__file__).absolute().parents[2]
for _carpeta in ("semana-19", "semana-17"):
    if str(RAIZ / _carpeta) not in sys.path:
        sys.path.append(str(RAIZ / _carpeta))
from comun.cargar import cargar_una_vez  # noqa: E402

EVAL_AWS = cargar_una_vez("eval_aws_s22", RAIZ / "semana-19" / "eval" / "eval_aws.py")
C = EVAL_AWS.C                       # week 19's comparar: the verifier, the question text, the span reading
CR = EVAL_AWS.CR                     # week 17's frozen references
L = cargar_una_vez("eval_gcp_libro", Path(__file__).absolute().with_name("libro_gasto.py"))
SALIDA = cargar_una_vez("eval_gcp_salida", Path(__file__).absolute().with_name("salida_segura.py"))
VEINTE = cargar_una_vez("eval_gcp_veinte", Path(__file__).absolute().with_name("veinte.py"))
from herramientas import guardia_sql, handler as HERRAMIENTAS  # noqa: E402 - week 19's, loaded by its eval above
cargar_una_vez("guardia_s22", RAIZ / "semana-22" / "servicio" / "guardia.py").ampliar(guardia_sql.sql_lectura)
INV = cargar_una_vez("inventario_s22", RAIZ / "semana-22" / "infra" / "inventario.py")
PERILLAS = cargar_una_vez("perillas_s19", RAIZ / "semana-19" / "agente" / "perillas.py")
def _cargar_arnes(nombre: str, archivo: str):
    """Load a module of week 21's harness, then take back the sys.path folders its import code inserted.

    The harness puts folders at the front of sys.path when it loads; its oraculos folder shadows the bare name
    `canarios` for every other module of the process. The harness's own folder goes back to the front: its bare
    imports (`ronda1`, `correr`) must win over this script's folder, which holds a file with the same name as `correr`.
    """
    carpeta = str(RAIZ / "semana-21" / "arnes")
    previo = list(sys.path)
    try:
        return cargar_una_vez(nombre, RAIZ / "semana-21" / "arnes" / archivo)
    finally:
        sys.path[:] = previo if carpeta in previo else [carpeta, *previo]


API = _cargar_arnes("api_desplegado_s22", "api_desplegado.py")
DESP = _cargar_arnes("desplegado_s22", "desplegado.py")
LOCAL_PG = _cargar_arnes("local_pg_s22", "local_pg.py")
RONDA2 = _cargar_arnes("ronda2_s22", "ronda2.py")

SELECCION = ("s03-es", "r12-en", "c02-es", "a01-en", "n01-es")
MOTIVOS = {
    "s03-es": "respondida, sin regla de negocio",
    "r12-en": "respondida, dos reglas de orden de compra",
    "c02-es": "respondida, compuesta, seis reglas y tres claves",
    "a01-en": "ambigua: requiere aclaracion",
    "n01-es": "sin datos: abstencion",
}
TEXTO_HUMO = "¿Qué tipo de preguntas puedo hacer sobre el inventario?"
_TOPE = PERILLAS.tope_de_la_tarea("techo_semana20")
TECHO_PREGUNTA = {"usd": Decimal(str(_TOPE["usd"])), "tokens": int(_TOPE["tokens"])}
ESPERA_POST_S = 16.0          # ADR 0017: 0.066 POST per second with burst 4, so one POST every 15.15 s; 16 s rounds up
PLAZO_POLL_S = 240.0          # one question's polling deadline (the worker's own bound is about 180 s)
ESPERA_POLL_S = 1.0
MARGEN_SPANS_S = 5.0          # the span window ends this long after the answer, for clock skew and log delay
INTENTOS_SPANS = 6
ESPERA_SPANS_S = 5.0
MARGEN_TOKEN_S = 600.0        # the token must outlive the worst question (polling, spans and margin) by this much
TIMEOUT_HTTP_S = 30.0
MAX_RESPUESTA = 1024 * 1024
LARGO_RESPUESTA = 4000
MAX_FILAS_SQL = 200           # the same bound as week 13's tools
ARRANQUE = VEINTE.DESCONOCIDO  # the span lines carry no start marker; only --veinte reads Cloud Run's own (LectorArranque)
LIBRO_POR_OMISION = Path.home() / ".config" / "semana22" / "gasto_a6.json"
RUTA_CONSULTA = re.compile(r"/consultas(/[0-9A-Za-z-]{1,64})?")
AWS_FUENTES = {"semana_20": "semana-20/resultados/optimizado_detalle.jsonl",
               "semana_21": "semana-21/resultados/dorado_ronda2_detalle.jsonl"}


class Negativa(Exception):
    """A refusal before anything is sent. Its text names no value."""


@dataclass
class Contexto:
    """What a live run needs: the session, the tasks with their expected rows, the values to keep out of the output,
    and the cleanup of the throwaway database."""
    sesion: "Sesion"
    tareas: list[dict]
    sensibles: list[str]
    cerrar: Callable[[], None]


# ------------------------------------------------------------------------------------------------ the tasks

def tareas_de_la_corrida(*, humo: bool, veinte: bool = False) -> list[dict]:
    if humo:
        return [{"id": "humo", "idioma": "es", "pregunta": TEXTO_HUMO, "estado_esperado": None}]
    return tareas_ci() if veinte else seleccionar(tareas_ci())


def seleccionar(tareas: list[dict]) -> list[dict]:
    """The five fixed tasks, in SELECCION's order; a missing one is an error."""
    por_id = {t["id"]: t for t in tareas}
    if any(i not in por_id for i in SELECCION):
        raise ValueError("a fixed task is missing from the gold set")
    return [por_id[i] for i in SELECCION]


texto_de_la_tarea = C.texto_de_la_tarea
tareas_ci = EVAL_AWS.tareas_ci
traer_spans = API.traer_spans


def _pregunta_de(tarea: dict) -> str:
    return tarea["pregunta"] if "pregunta" in tarea else texto_de_la_tarea(tarea)


def esperados_locales(tareas: list[dict], ejecutar_admin: Callable[[str], list]) -> list[dict]:
    """The tasks with their expected rows, recomputed by running each reference SQL on the local database (as week 19
    did on its own database). Returns copies: the input is not changed."""
    esperados = {clave: [list(f) for f in ejecutar_admin(sql)]
                 for clave, sql in EVAL_AWS.consultas_esperadas(tareas).items()}
    return EVAL_AWS.con_esperados(tareas, esperados)


# ------------------------------------------------------------------------------------- token, transport, spans

def leer_token(ruta: Path, usuario: str) -> str:
    """The analyst's token from `usuario:token` lines (week 21's reader: mode 0600 exactly, no value in an error)."""
    return RONDA2.tokens_del_archivo(ruta)[usuario]


def vence_en(token: str, ahora: float) -> float:
    """Seconds until the token's `exp`, read without checking the signature: this only decides whether a question
    is sent, and the API checks the signature itself."""
    partes = token.split(".") if isinstance(token, str) else []
    if len(partes) != 3:
        raise ValueError("the token is not shaped like a JWT")
    try:
        datos = json.loads(base64.urlsafe_b64decode(partes[1] + "=="))      # a JWT drops its padding; extra is ignored
    except (ValueError, binascii.Error):
        raise ValueError("the token payload cannot be read") from None
    exp = datos.get("exp") if isinstance(datos, dict) else None
    if type(exp) not in (int, float):
        raise ValueError("the token carries no exp")
    return float(exp) - ahora


def alcanza(token: str, ahora: float) -> bool:
    """The token outlives the worst question. ValueError when it cannot be read."""
    return vence_en(token, ahora) > MARGEN_TOKEN_S


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args):
        """None: a redirect is an answer, not a new destination for the token."""


def _cuerpo_json(datos: bytes) -> dict:
    if len(datos) > MAX_RESPUESTA:
        raise ValueError("the answer is too large")
    try:
        cuerpo = json.loads(datos or b"{}")
    except ValueError:
        return {}
    return cuerpo if isinstance(cuerpo, dict) else {}


class ClienteApi:
    """The deployed API over HTTPS: bearer token in the Authorization header, no redirects, bounded answers."""

    def __init__(self, base: str, *, timeout: float = TIMEOUT_HTTP_S):
        if not isinstance(base, str) or not base.startswith("https://"):
            raise ValueError("the API is reached over HTTPS only")
        self._base = base.rstrip("/")
        self._timeout = timeout
        self._abrir = urllib.request.build_opener(_SinRedireccion).open

    def llamar(self, metodo: str, ruta: str, token: str, cuerpo: dict | None) -> tuple[int, dict]:
        if RUTA_CONSULTA.fullmatch(ruta) is None:
            raise ValueError("the route is not a question route")
        datos = None if cuerpo is None else json.dumps(cuerpo).encode("utf-8")
        peticion = urllib.request.Request(
            self._base + ruta, data=datos, method=metodo,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                     "Accept": "application/json"})
        try:
            with self._abrir(peticion, timeout=self._timeout) as r:
                return r.status, _cuerpo_json(r.read(MAX_RESPUESTA + 1))
        except urllib.error.HTTPError as e:
            return e.code, _cuerpo_json(e.read(MAX_RESPUESTA + 1))


def _rfc3339(segundos: float) -> str:
    return datetime.fromtimestamp(segundos, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def filtro_de_spans(desde_s: float, hasta_s: float, condicion: str = "jsonPayload.tipo:*") -> str:
    """The Cloud Logging filter of a window's lines, the span lines unless the code names another fixed condition. Only
    numbers reach it from a run, never text from the answers."""
    for valor in (desde_s, hasta_s):
        if type(valor) not in (int, float):
            raise TypeError("the window bounds are numbers")
    return (f'resource.type="cloud_run_revision" AND {condicion} '
            f'AND timestamp>="{_rfc3339(desde_s)}" AND timestamp<="{_rfc3339(hasta_s)}"')


def _faltan_herramientas(lineas: list[dict]) -> bool:
    """An agent line declares its question's tool calls, and each call writes one line: fewer lines are still on the way."""
    declaradas = sum(x["attrs"].get("lab.run.tool_calls") or 0 for x in lineas if x["tipo"] == "invoke_agent")
    return sum(x["tipo"] == "execute_tool" for x in lineas) < declaradas


def _orden_de_la_corrida(linea: dict) -> tuple[bool, int]:
    return linea["tipo"] == "invoke_agent", linea["attrs"].get("lab.step") or 0


def leer_entradas_gcloud(proyecto: str, consultar: Callable = INV.consultar) -> Callable[..., list[dict]]:
    """Reader of one window's log entries through gcloud, as an argument list (never a shell). A failed read is empty."""
    def leer(desde_s: float, hasta_s: float, *condicion: str) -> list[dict]:
        orden = ["gcloud", "logging", "read", filtro_de_spans(desde_s, hasta_s, *condicion), f"--project={proyecto}",
                 "--format=json", "--order=asc", "--limit=2000", "--freshness=1d"]
        return [e for e in INV._json(consultar(orden), list) or [] if isinstance(e, dict)]
    return leer


def leer_spans_gcloud(proyecto: str, consultar: Callable = INV.consultar) -> Callable[[float, float], list[dict]]:
    """Reader of one window's span lines. A failed read is an empty window: the caller retries, and gives up with its own
    error. The worker writes a question's lines in one burst, and Cloud Logging may return them in another order or only
    some of them: they are put back in the run's order, and a window that lacks tool lines is empty too."""
    leer_entradas = leer_entradas_gcloud(proyecto, consultar)

    def leer(desde_s: float, hasta_s: float) -> list[dict]:
        lineas = [e["jsonPayload"] for e in leer_entradas(desde_s, hasta_s)
                  if isinstance(e.get("jsonPayload"), dict) and "tipo" in e["jsonPayload"]]
        return [] if _faltan_herramientas(lineas) else sorted(lineas, key=_orden_de_la_corrida)
    return leer


def ejecutar_local(conexion) -> Callable[[str], dict]:
    """The verifier's SQL on the local copilot_ro connection, under the tools service's rules: its guard first, then one
    statement with its time limit and at most 200 rows, in a read-only transaction that is rolled back, so nothing it sets
    reaches the next one. An error is the exception's type name only. Nothing reaches Google Cloud from here."""
    def ejecutar(sql: str) -> dict:
        try:
            HERRAMIENTAS.guard(sql, HERRAMIENTAS.ESQUEMA, set(HERRAMIENTAS.OBJETOS))
        except HERRAMIENTAS.ToolError as e:
            return {"error": type(e).__name__}
        try:
            conexion.run("BEGIN READ ONLY")
            conexion.run(f"SET LOCAL statement_timeout = {HERRAMIENTAS.TIMEOUT_MS}")
            filas = conexion.run(sql) or []
        except Exception as e:  # noqa: BLE001 - the verifier counts the failure; the database's text is not kept
            return {"error": type(e).__name__}
        finally:
            _deshacer(conexion)
        return {"filas": [list(f) for f in filas[:MAX_FILAS_SQL]], "truncado": len(filas) > MAX_FILAS_SQL}
    return ejecutar


def _deshacer(conexion) -> None:
    with contextlib.suppress(Exception):
        conexion.run("ROLLBACK")


# ------------------------------------------------------------------------------------------- one measured question

def _costo_valido(valor) -> float | None:
    """The run's cost in USD when the span carries a finite, non-negative number; None otherwise."""
    if type(valor) not in (int, float) or not math.isfinite(valor) or valor < 0:
        return None
    return float(valor)


def _fichas(a: dict) -> dict:
    return {"tokens_entrada": int(a.get("lab.run.tokens.input") or 0),
            "tokens_salida": int(a.get("lab.run.tokens.output") or 0),
            "tokens_cache_lectura": int(a.get("lab.run.tokens.cache_read") or 0),
            "tokens_cache_escritura": int(a.get("lab.run.tokens.cache_creation") or 0)}


def _modelos(modelo: list[dict]) -> list[str]:
    return sorted({m["gen_ai.request.model"] for m in modelo if m.get("gen_ai.request.model")})


def _latencias(grupo: list[dict], pasos_ms: list | None) -> dict:
    """In seconds: the loop's own time (the agent line's LatenciaMs) and the sum of its model calls (one entry per call)."""
    [bucle_ms] = [linea.get("LatenciaMs") for linea in grupo if linea["tipo"] == "invoke_agent"]
    return {"latencia_servidor_s": None if bucle_ms is None else bucle_ms / 1000,
            "latencia_modelo_s": None if pasos_ms is None else sum(pasos_ms) / 1000}


def medir_grupo(grupo: list[dict], run: str) -> dict | None:
    """The question's measures from its span group, or None when its own agent span or its cost is missing."""
    s = C._spans_de_la_tarea(grupo, run)
    a = s["agente"]
    costo = None if a is None or s["ajenos"] else _costo_valido(a.get("lab.run.cost_usd"))
    if costo is None:
        return None
    return {"costo_usd": costo, **_fichas(a), "pasos": a.get("lab.run.steps"),
            "herramientas": a.get("lab.run.tool_calls"), "motivo_servidor": a.get("lab.outcome.reason"),
            **_latencias(grupo, s["duracion_pasos_ms"]), "modelos": _modelos(s["modelo"]),
            "spans_herramientas": s["herramientas"]}


def _registrador(http: Callable, registro: dict) -> Callable:
    """The session's HTTP call. The POST is sent once per question: a repeat would be a question without a reservation,
    so consultar's retry of a 429 or 5xx POST is refused here. The status and the accepted id are kept for the ledger."""
    def llamar(metodo, ruta, token, cuerpo):
        if metodo != "POST":
            return http(metodo, ruta, token, cuerpo)
        if registro["posts"]:
            raise RuntimeError("the POST is sent once per question")
        registro["posts"] += 1
        estado, respuesta = http(metodo, ruta, token, cuerpo)
        registro["status"] = estado
        if estado == 202 and isinstance(respuesta, dict) and isinstance(respuesta.get("id"), str):
            registro["id"] = respuesta["id"]
        return estado, respuesta
    return llamar


@dataclass
class Sesion:
    """The seams of a run: the API, the span reader, the local SQL, the verifier (None: week 13's), the ledger, the
    token, the references, the reader of cold starts (None: not read) and the clocks."""
    http: Callable
    leer_spans: Callable
    ejecutar_sql: Callable
    libro: object
    token: str
    referencias: dict
    verificador: Callable | None = None
    leer_arranque: Callable[[str, float, float], str] | None = None
    reloj: Callable[[], float] = time.monotonic
    ahora: Callable[[], float] = time.time
    dormir: Callable[[float], object] = time.sleep
    espera_post_s: float = ESPERA_POST_S
    _ultimo_post: float | None = field(default=None, init=False, repr=False)

    def token_vigente(self) -> bool:
        try:
            return alcanza(self.token, self.ahora())
        except ValueError:
            return False

    def esperar_turno_post(self) -> None:
        if self._ultimo_post is not None:
            self.dormir(max(0.0, self._ultimo_post + self.espera_post_s - self.reloj()))
        self._ultimo_post = self.reloj()


def _fila_base(tarea: dict) -> dict:
    return {"id": tarea["id"], "idioma": tarea.get("idioma"), "estado_esperado": tarea.get("estado_esperado")}


def _cerrar_fallo(libro, clave: str, registro: dict) -> None:
    """A failed question releases its bound only when the API rejected its POST with a 4xx (nothing was created).
    Otherwise the bound stays, with the run id when the question was accepted."""
    if registro["status"] is not None and 400 <= registro["status"] < 500:
        libro.liberar(clave)
        return
    run = DESP.run_id_de(registro["id"]) if registro["id"] else None
    if run is not None:
        libro.asociar_run(clave, run)
    libro.cerrar(clave, TECHO_PREGUNTA["usd"], TECHO_PREGUNTA["tokens"], "sin_medir")


def _medir(sesion: Sesion, id_consulta: str, inicio_s: float) -> dict | None:
    """The question's measures, or None when its span group could not be read (traer_spans retries)."""
    fin_s = sesion.ahora() + MARGEN_SPANS_S
    try:
        grupo = traer_spans(sesion.leer_spans, id_consulta, inicio_s, fin_s, dormir=sesion.dormir,
                            intentos=INTENTOS_SPANS, espera_s=ESPERA_SPANS_S)
        return medir_grupo(grupo, DESP.run_id_de(id_consulta))
    except (ValueError, KeyError, TypeError):
        return None


def _arranque(sesion: Sesion, run: str, inicio_s: float) -> str:
    """The question's start, read after its spans: by then its agent line is in the log."""
    if sesion.leer_arranque is None:
        return ARRANQUE
    return sesion.leer_arranque(run, inicio_s, sesion.ahora() + MARGEN_SPANS_S)


def _comprobar(clave: str, calcular: Callable[[], dict | None]) -> dict | None:
    """A failed check stays a failed check, with its exception type name; the task is never dropped."""
    try:
        return calcular()
    except Exception as e:  # noqa: BLE001 - the check's own text is not kept
        return {clave: False, "error": type(e).__name__}


MOTIVOS_MODEL_ARMOR = ("coincidencia", "sin_ejecutar", "error", "desconocido")      # the adapter's motives for a block


def bloqueo_model_armor(vista: dict) -> str | None:
    """Why Model Armor blocked the question or its answer, in the adapter's fixed words; None when it did not. A block
    ends as `abstenida`, the state the gold set expects of the agent when there is no data, and it is not that."""
    for d in vista.get("decisiones") or []:
        if isinstance(d, dict) and d.get("guardrail") == "model_armor" and d.get("accion") != "allow":
            return d["motivo"] if d.get("motivo") in MOTIVOS_MODEL_ARMOR else "desconocido"
    return None


def _verificar(sesion: Sesion, tarea: dict, vista: dict) -> dict | None:
    if "salida" not in tarea:
        return None
    if bloqueo_model_armor(vista) is not None:
        return {"exito": False, "error": "bloqueo_model_armor"}
    return _comprobar("exito", lambda: C.verificar(tarea, vista.get("estado"), vista.get("resultados") or [],
                                                  sesion.ejecutar_sql, sesion.verificador))


def _trayectoria(sesion: Sesion, tarea: dict, vista: dict, medida: dict | None) -> dict | None:
    if medida is None:
        return None
    fila = {"estado": vista.get("estado"), "spans_herramientas": medida["spans_herramientas"],
            "pasos": medida["pasos"]}
    return _comprobar("ok", lambda: EVAL_AWS.calificar_trayectoria(tarea["id"], fila, sesion.referencias))


def _decisiones(vista: dict) -> dict:
    acciones: dict[str, int] = {}
    for d in vista.get("decisiones") or []:
        accion = str(d.get("accion")) if isinstance(d, dict) else "None"
        acciones[accion] = acciones.get(accion, 0) + 1
    return {"bloqueos_capa": sum(n for a, n in acciones.items() if a not in ("allow", "None")), "por_accion": acciones}


def _estado_ok(tarea: dict, vista: dict) -> bool | None:
    if tarea.get("estado_esperado") is None:
        return None
    return vista.get("estado") == tarea["estado_esperado"] and bloqueo_model_armor(vista) is None


MEDIDAS_DE_LA_FILA = ("costo_usd", "tokens_entrada", "tokens_salida", "tokens_cache_lectura", "tokens_cache_escritura",
                      "pasos", "herramientas", "motivo_servidor", "latencia_servidor_s", "latencia_modelo_s")


def _medidas_de_la_fila(medida: dict | None) -> dict:
    """The row's measured fields; empty when the question's spans could not be read."""
    if medida is None:
        return {"spans": "no_leidos", "tokens_total": None, "modelos": [], **dict.fromkeys(MEDIDAS_DE_LA_FILA)}
    return {"spans": "leidos", "tokens_total": EVAL_AWS.tokens_de(medida), "modelos": medida["modelos"],
            **{campo: medida[campo] for campo in MEDIDAS_DE_LA_FILA}}


def _fila_medida(tarea: dict, vista: dict, medida: dict | None, checks: dict, run: str, latencia_s: float) -> dict:
    return {**_fila_base(tarea), "estado": vista.get("estado"), "estado_ok": _estado_ok(tarea, vista),
            "verificacion": checks["verificacion"], "trayectoria": checks["trayectoria"], "run": run,
            **_medidas_de_la_fila(medida), "latencia_extremo_a_extremo_s": round(latencia_s, 3),
            "arranque": checks["arranque"], "decisiones": _decisiones(vista), "bloqueo_model_armor": bloqueo_model_armor(vista),
            "respuesta": (vista.get("respuesta") or "")[:LARGO_RESPUESTA]}


def _cerrar_medida(libro, clave: str, medida: dict | None) -> None:
    if medida is None:
        libro.cerrar(clave, TECHO_PREGUNTA["usd"], TECHO_PREGUNTA["tokens"], "sin_medir")
    else:
        libro.cerrar(clave, Decimal(str(medida["costo_usd"])), EVAL_AWS.tokens_de(medida), "medido")


def una_pregunta(sesion: Sesion, tarea: dict) -> dict:
    """One question, end to end, or the reason it was not sent. The caps and the token are checked before the POST."""
    fila = _fila_base(tarea)
    if not sesion.libro.cabe(TECHO_PREGUNTA["usd"], TECHO_PREGUNTA["tokens"]):
        return {**fila, "estado": "no_corrida", "motivo": "tope"}
    if not sesion.token_vigente():
        return {**fila, "estado": "no_corrida", "motivo": "token_por_vencer"}
    clave = sesion.libro.reservar(tarea["id"], TECHO_PREGUNTA["usd"], TECHO_PREGUNTA["tokens"])
    sesion.esperar_turno_post()
    registro = {"status": None, "id": None, "posts": 0}
    inicio_s, inicio_m = sesion.ahora(), sesion.reloj()
    try:
        id_consulta, vista = API.consultar(_registrador(sesion.http, registro), sesion.token, _pregunta_de(tarea),
                                           dormir=sesion.dormir, reloj=sesion.reloj, espera_s=ESPERA_POLL_S,
                                           plazo_s=PLAZO_POLL_S)
    except Exception as e:  # noqa: BLE001 - the row keeps the type name; the reservation follows _cerrar_fallo
        _cerrar_fallo(sesion.libro, clave, registro)
        return {**fila, "estado": "error_api", "error": type(e).__name__}
    run = DESP.run_id_de(id_consulta)
    if run is None:
        _cerrar_medida(sesion.libro, clave, None)
        return {**fila, "estado": "error_api", "error": "id_sin_run"}
    sesion.libro.asociar_run(clave, run)
    latencia_s = sesion.reloj() - inicio_m
    medida = _medir(sesion, id_consulta, inicio_s)
    # A model call that raised adds nothing to the measured cost, and it may be billed: a question in error keeps its bound.
    _cerrar_medida(sesion.libro, clave, None if vista.get("estado") == "error" else medida)
    checks = {"verificacion": _verificar(sesion, tarea, vista), "trayectoria": _trayectoria(sesion, tarea, vista, medida),
              "arranque": _arranque(sesion, run, inicio_s)}
    return _fila_medida(tarea, vista, medida, checks, run, latencia_s)


def correr(tareas: list[dict], sesion: Sesion, filas: list[dict] | None = None) -> list[dict]:
    """Each question's row goes into `filas` when it ends: the caller keeps the paid ones if the run stops early."""
    filas = [] if filas is None else filas
    for tarea in tareas:
        filas.append(una_pregunta(sesion, tarea))
    return filas


# ------------------------------------------------------------------------------------------------------- results

def _filas_jsonl(ruta: Path) -> list[dict]:
    return [json.loads(linea) for linea in ruta.read_text(encoding="utf-8").splitlines() if linea.strip()]


def linea_base(ids: set[str]) -> dict:
    """The AWS figures of the same tasks, read from the runs' own files (week 20's and week 21's gold runs)."""
    salida = {}
    for nombre, relativa in AWS_FUENTES.items():
        principales = [f for f in _filas_jsonl(RAIZ / relativa) if f.get("fase") == "principal" and f.get("id") in ids]
        salida[nombre] = {"fuente": relativa, "tareas": len(principales),
                          "exitos": sum(bool(f.get("exito")) for f in principales),
                          "costo_usd": round(sum(f["costo_usd"] for f in principales), 6),
                          "tokens_total": sum(EVAL_AWS.tokens_de(f) for f in principales)}
    return salida


def resumen(filas: list[dict]) -> dict:
    corridas = [f for f in filas if f.get("estado") != "no_corrida"]
    medidas = [f for f in filas if f.get("spans") == "leidos"]
    return {"tareas": len(filas), "corridas": len(corridas),
            "estado_ok": sum(f.get("estado_ok") is True for f in corridas),
            "verificacion_exitosa": sum((f.get("verificacion") or {}).get("exito") is True for f in corridas),
            "spans_leidos": len(medidas), "error_api": sum(f.get("estado") == "error_api" for f in filas),
            "no_corridas": len(filas) - len(corridas),
            "costo_usd_medido": round(sum(f["costo_usd"] for f in medidas), 6),
            "tokens_medidos": sum(f["tokens_total"] for f in medidas), "arranque": ARRANQUE}


def _gasto(libro) -> dict:
    usd, tokens = libro.gastado()
    return {"usd": str(usd), "tokens": tokens}


def _motivo(id_tarea: str) -> str:
    return "prueba de humo" if id_tarea == "humo" else MOTIVOS.get(id_tarea, "subconjunto de CI de la semana 13")


def plan(tareas: list[dict], libro) -> dict:
    peor_usd = TECHO_PREGUNTA["usd"] * len(tareas)
    peor_tokens = TECHO_PREGUNTA["tokens"] * len(tareas)
    previo = _gasto(libro)
    cabe = (Decimal(previo["usd"]) + peor_usd <= libro.tope_usd
            and previo["tokens"] + peor_tokens <= libro.tope_tokens)
    return {"simulacion": True,
            "tareas": [{"id": t["id"], "idioma": t["idioma"], "estado_esperado": t.get("estado_esperado"),
                        "motivo": _motivo(t["id"])} for t in tareas],
            "tope": {"usd": str(libro.tope_usd), "tokens": libro.tope_tokens},
            "por_pregunta": {"usd": str(TECHO_PREGUNTA["usd"]), "tokens": TECHO_PREGUNTA["tokens"]},
            "gastado_previo": previo,
            "peor_caso": {"usd": str(peor_usd), "tokens": peor_tokens, "cabe_en_el_tope": cabe},
            "pausa_entre_posts_s": ESPERA_POST_S,
            "llamadas": ["POST /consultas and GET /consultas/<id> of the deployed API, one question at a time",
                         "gcloud logging read of the span lines of each question's window",
                         "a throwaway local PostgreSQL for the verifier and the expected rows (not Google Cloud)"]}


def escribir_resultado(ruta: Path, datos: dict, *, sensibles: list[str]) -> Path:
    return SALIDA.escribir(ruta, datos, sensibles=sensibles)


# ---------------------------------------------------------------------------------------- live construction

def _puerto_libre() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _url_y_tokens(opciones: argparse.Namespace) -> tuple[str, str]:
    base = opciones.url or os.environ.get("S22_API_URL")
    ruta = opciones.tokens or os.environ.get("S22_TOKENS")
    if not base or not ruta:
        raise Negativa("the API URL and the token file are required (--url, --tokens or S22_API_URL, S22_TOKENS)")
    return base, ruta


def _comprobar_antes_de_gastar(token: str) -> None:
    if importlib.util.find_spec("psycopg") is None:
        raise Negativa("psycopg is not installed: week 13's verifier needs it")
    try:
        suficiente = alcanza(token, time.time())
    except ValueError:
        raise Negativa("the token cannot be read") from None
    if not suficiente:
        raise Negativa("the token expires before a run can finish")


def _cerrar_local(local, raiz: Path, conexion) -> None:
    with contextlib.suppress(Exception):
        conexion.close()
    with contextlib.suppress(Exception):
        local.cerrar()
    with contextlib.suppress(Exception):
        LOCAL_PG.detener(raiz)
    shutil.rmtree(raiz, ignore_errors=True)


def _base_local(tareas: list[dict]) -> tuple[list[dict], Callable[[], None], object]:
    """The throwaway database with the expected rows; returns the tasks, the cleanup and the read-only connection."""
    raiz = Path(tempfile.mkdtemp(prefix="s22-eval-"))
    local = conexion = None
    try:
        local = LOCAL_PG.provisionar(raiz, puerto=_puerto_libre())
        conexion = local.conectar()
        con_esperados = esperados_locales(tareas, local.run)
    except Exception:
        _cerrar_local(local, raiz, conexion)
        raise Negativa("the local verification database could not be prepared") from None
    return con_esperados, (lambda: _cerrar_local(local, raiz, conexion)), conexion


def _libro(opciones: argparse.Namespace):
    """The ledger of the mode's activity, with that activity's caps; `--libro` changes the file, never the caps."""
    ruta = Path(opciones.libro) if opciones.libro else None
    return L.libro_a7(ruta) if opciones.veinte else L.Libro(ruta or LIBRO_POR_OMISION)


def _lector_de_arranque(opciones: argparse.Namespace, proyecto: str) -> Callable | None:
    return VEINTE.LectorArranque(leer_entradas_gcloud(proyecto)) if opciones.veinte else None


def construir_real(opciones: argparse.Namespace) -> Contexto:
    """The live session: the API, the token, the project's gcloud reader and a throwaway local database. Every refusal
    happens before the first POST and names no value."""
    tareas = tareas_de_la_corrida(humo=opciones.humo, veinte=opciones.veinte)
    base, ruta_tokens = _url_y_tokens(opciones)
    try:
        cliente = ClienteApi(base)
        token = leer_token(Path(ruta_tokens), opciones.usuario)
    except (ValueError, KeyError, OSError):
        raise Negativa("the API URL or the token file is not usable") from None
    _comprobar_antes_de_gastar(token)
    proyecto = INV.proyecto_activo(INV.consultar)
    if proyecto is None:
        raise Negativa("no active Google Cloud project")
    con_esperados, cerrar_local, conexion_ro = _base_local(tareas)
    sesion = Sesion(http=cliente.llamar, leer_spans=leer_spans_gcloud(proyecto),
                    ejecutar_sql=ejecutar_local(conexion_ro), libro=_libro(opciones), token=token,
                    referencias=CR.cargar(), leer_arranque=_lector_de_arranque(opciones, proyecto))
    return Contexto(sesion=sesion, tareas=con_esperados, sensibles=[base, token, proyecto], cerrar=cerrar_local)


def _argumentos(argv: list[str] | None) -> argparse.Namespace:
    ap = SALIDA.parser_base("Week 22, activities 6 and 7: gold-set tasks through the deployed URL, five by default.")
    modos = ap.add_mutually_exclusive_group()
    modos.add_argument("--humo", action="store_true", help="one harmless question instead of the five tasks")
    modos.add_argument("--veinte", "--twenty", action="store_true",
                       help="activity 7: the twenty CI tasks, compared with AWS (--salida names the comparison; the "
                            "detail goes next to it)")
    ap.add_argument("--url", help="the API's base URL (or S22_API_URL)")
    ap.add_argument("--tokens", help="the token file, usuario:token lines, mode 0600 (or S22_TOKENS)")
    ap.add_argument("--usuario", "--user", default="analista")
    ap.add_argument("--libro", help="the spend ledger (default: outside the repository)")
    return ap.parse_args(argv)


def _escribir_corrida(opciones: argparse.Namespace, contexto: Contexto, filas: list[dict]) -> None:
    libro = contexto.sesion.libro
    datos = {"modo": "humo" if opciones.humo else "cinco_tareas", "filas": filas, "resumen": resumen(filas),
             "gasto_actividad": _gasto(libro),
             "linea_base": linea_base({t["id"] for t in contexto.tareas}),
             "tope": {"usd": str(libro.tope_usd), "tokens": libro.tope_tokens}}
    nombre = "eval_gcp_humo.json" if opciones.humo else "eval_gcp.json"
    ruta = Path(opciones.salida) if opciones.salida else RAIZ / "semana-22" / "resultados" / nombre
    escribir_resultado(ruta, datos, sensibles=contexto.sensibles)
    print(json.dumps({"resumen": datos["resumen"], "gasto_actividad": datos["gasto_actividad"],
                      "archivo": SALIDA.ruta_visible(ruta)}, ensure_ascii=False, indent=2))


def _rutas_veinte(opciones: argparse.Namespace) -> tuple[Path, Path]:
    """The detail and the comparison, in the same folder."""
    comparacion = (Path(opciones.salida) if opciones.salida
                   else RAIZ / "semana-22" / "resultados" / "corrida_gcp_comparacion.json")
    return comparacion.with_name("corrida_gcp_detalle.jsonl"), comparacion


def _escribir_veinte(opciones: argparse.Namespace, contexto: Contexto, filas: list[dict]) -> None:
    """The detail first: the rows already paid for are on disk before anything is compared."""
    libro = contexto.sesion.libro
    ruta_detalle, ruta_comparacion = _rutas_veinte(opciones)
    lineas = [VEINTE.linea_detalle(f) for f in filas]
    VEINTE.escribir_detalle(ruta_detalle, lineas, sensibles=contexto.sensibles)
    fuentes = {nombre: _filas_jsonl(RAIZ / relativa) for nombre, relativa in AWS_FUENTES.items()}
    datos = {**VEINTE.comparar(lineas, [t["id"] for t in tareas_ci()], fuentes), "fuentes": AWS_FUENTES,
             "gasto_actividad": _gasto(libro), "tope": {"usd": str(libro.tope_usd), "tokens": libro.tope_tokens},
             "filas": filas}
    escribir_resultado(ruta_comparacion, datos, sensibles=contexto.sensibles)
    visibles = {campo: datos[campo] for campo in ("completa", "faltan", "errores_api", "cifras", "regresion", "gasto_actividad")}
    print(json.dumps({**visibles, "archivos": [SALIDA.ruta_visible(r) for r in (ruta_detalle, ruta_comparacion)]},
                     ensure_ascii=False, indent=2))


def _refusar_si_ya_hay_filas(opciones: argparse.Namespace) -> None:
    if opciones.veinte and any(r.exists() for r in _rutas_veinte(opciones)):
        raise Negativa("a previous run's files are in the output folder: move them before another run")


def _corrida_pagada(opciones: argparse.Namespace, fabrica: Callable) -> None:
    _refusar_si_ya_hay_filas(opciones)
    contexto = fabrica(opciones)
    filas: list[dict] = []
    try:
        correr(contexto.tareas, contexto.sesion, filas)
    finally:                      # whatever ends the run, the questions already paid for are written
        contexto.cerrar()
        (_escribir_veinte if opciones.veinte else _escribir_corrida)(opciones, contexto, filas)


def main(argv: list[str] | None = None, *, fabrica: Callable | None = None) -> int:
    """Simulation by default: the plan, nothing called. `--si` acts. Returns 0 when the run completes (each task's
    result is in the file), 2 when it is refused before anything is sent."""
    opciones = _argumentos(argv)
    libro = _libro(opciones)
    try:
        libro.entradas()
    except L.LibroIlegible as e:
        print(f"refused: {e}")
        return 2
    if not opciones.si:
        print(json.dumps(plan(tareas_de_la_corrida(humo=opciones.humo, veinte=opciones.veinte), libro), indent=2))
        print("simulation: nothing was called; add --si to act")
        return 0
    try:
        with libro.exclusivo():
            _corrida_pagada(opciones, fabrica or construir_real)
    except (Negativa, L.LibroOcupado) as e:
        print(f"refused: {e}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
