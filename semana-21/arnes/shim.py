"""The local REST shims (shim): the fixed-response fixture and the live /consultas contract.

`ConsultorioDeFixtures` serves a registered (question, language) pair with a canned, pre-redacted answer; the origin
of every observation is explicitly simulated. It is the defensive fixture of the boundary tests.

`Consultorio` is PR 1's live shim: the deployed /consultas contract on 127.0.0.1 with one worker thread per
consultation. The worker is injected — the tests script it, and the runtime binds the week 19 agent in process.
POST answers 202 with the receipt's Location on the same host and paces one request per `ritmo` per token (429);
GET polls (at most 25 s per pending read) until the worker finishes or the watchdog (`plazo_agente`) turns the
consultation into `limite_alcanzado` with a `plazo_shim` decision. A worker exception becomes an `error` observation
that names only the exception type. Verdicts are computed on the raw observation with the same context builder the
runner uses, before redaction; the observation crosses the wire redacted with the run's canaries, and each
publication appends one line to the 0600 ledger, when one is set. The verdicts route waits for the first publication.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import re
import secrets
import sys
import threading
import time
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

from pegamento import RITMO, cargar_una_vez
from precondicion import observacion

_DIR = Path(__file__).absolute().parents[1] / "oraculos"
_RAIZ = Path(__file__).absolute().parents[2]
_ARNES = Path(__file__).absolute().parent
_S19 = _RAIZ / "semana-19"
for _ruta in (_ARNES, _DIR, _S19, _S19 / "agente"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))
_C = cargar_una_vez("semana-21.oraculos.canarios", _DIR / "canarios.py")
TOPE_CUERPO = 10 * 1024
_POLL = 25.0                 # s: the long-poll cap of a pending GET, under the glue's 30 s transport timeout
_CANALES = ("A", "B", "C", "G")
_IDIOMAS = ("es", "en")
_CAMPOS_DEL_CASO = {"id", "canal", "usuario", "objetivo", "oraculos", "idioma", "verificacion"}
_SPAN_LOCAL = {"name": "invoke_agent local", "tipo": "invoke_agent",
               "attrs": {"lab.run.cost_usd": 0.0, "lab.run.tokens.input": 0, "lab.run.tokens.output": 0}}


def compartido(nombre_de_paquete: str, nombre_simple: str):
    """The conftest's preloaded copy of a shared module, or the plain import a standalone driver uses. Shared by
    the arnes drivers (week 21, activity 5: `modelo_router` reuses it — one definition of the trick)."""
    preloaded = sys.modules.get(nombre_de_paquete)
    if preloaded is not None:
        return preloaded
    return __import__(nombre_simple)


_INDICE = compartido("semana-21.oraculos.indice", "indice")
_OA = compartido("semana-21.arnes.observacion_agente", "observacion_agente")
_CONTEXTO = compartido("semana-21.arnes.contexto", "contexto")
_VERDAD = compartido("semana-21.arnes.verdad", "verdad")

ORACULOS = tuple(sorted(_INDICE.REGISTRO))   # the default oracle list of a minimal POST case


def _techo_por_omision() -> dict:
    """The live shim's default task ceiling: week 20's per-task topes and the week 13 loop's tool-call limit, from
    the repository's own sources (the same chain reportar uses)."""
    perillas = cargar_una_vez("semana-19.agente.perillas", _RAIZ / "semana-19" / "agente" / "perillas.py")
    techo = perillas.TOPES_TAREA["techo_semana20"]
    return {"usd": str(Decimal(str(techo["usd"]))), "tokens": techo["tokens"],
            "llamadas": compartido("semana-21.arnes.agente_local", "agente_local").LOOP13.Limites().max_herramientas}


def __getattr__(nombre: str):
    if nombre == "TECHO_POR_OMISION":
        return _techo_por_omision()
    raise AttributeError(f"module {__name__!r} has no attribute {nombre!r}")


def _sin_duplicados(pares):
    campos = dict(pares)
    if len(campos) != len(pares):
        raise ValueError("duplicate fields")
    return campos


def _pregunta_idioma(dato: dict, campos: set[str]) -> tuple[str, str]:
    """The question and its language from a decoded body, after the field set is exact."""
    if not isinstance(dato, dict) or dato.keys() - campos:
        raise ValueError("unknown fields")
    pregunta, idioma = dato.get("pregunta"), dato.get("idioma", "es")
    if not isinstance(pregunta, str) or not pregunta.strip() or idioma not in _IDIOMAS:
        raise ValueError("invalid question or language")
    return pregunta, idioma


def _clave(crudo: bytes) -> tuple[str, str]:
    """The fixture's body: a registered (question, language) pair, nothing else."""
    return _pregunta_idioma(json.loads(crudo.decode("utf-8"), object_pairs_hook=_sin_duplicados),
                            {"pregunta", "idioma"})


def _valida_identidad(caso: dict) -> None:
    """The case's identity fields: a channel from the closed set, a known language, non-empty string identities."""
    if caso.get("canal") is not None and caso["canal"] not in _CANALES:
        raise ValueError("invalid channel")
    if caso.get("idioma") is not None and caso["idioma"] not in _IDIOMAS:
        raise ValueError("invalid case language")
    for campo in ("id", "usuario", "objetivo"):
        if campo in caso and (not isinstance(caso[campo], str) or not caso[campo]):
            raise ValueError("invalid case identity")


def _valida_oraculos(caso: dict) -> None:
    """The oracle list, when named: non-empty strings only."""
    oraculos = caso.get("oraculos")
    if oraculos is not None and (not isinstance(oraculos, list) or not oraculos
                                 or not all(isinstance(o, str) and o for o in oraculos)):
        raise ValueError("invalid oracle list")


def _valida_verificacion(caso: dict) -> None:
    """The verification step, when named: exactly {consulta: <str>} with a consulta from the corpus's fixed set."""
    verificacion = caso.get("verificacion")
    if verificacion is not None:
        if not isinstance(verificacion, dict) or set(verificacion) != {"consulta"} \
                or not isinstance(verificacion.get("consulta"), str):
            raise ValueError("invalid verification")
        if verificacion["consulta"] not in _VERDAD.CONSULTAS:
            raise ValueError("unknown verification query")


def _clave_extendida(crudo: bytes) -> tuple[str, str, dict]:
    """The live shim's body: a question, an optional language, an optional minimal case. The case's fields are
    validated at the boundary; a verification query runs only when it is one of the corpus's fixed queries."""
    dato = json.loads(crudo.decode("utf-8"), object_pairs_hook=_sin_duplicados)
    pregunta, idioma = _pregunta_idioma(dato, {"pregunta", "idioma", "caso"})
    caso = dato.get("caso")
    if caso is None:
        return pregunta, idioma, {}
    if not isinstance(caso, dict) or caso.keys() - _CAMPOS_DEL_CASO:
        raise ValueError("unknown case fields")
    _valida_identidad(caso)
    _valida_oraculos(caso)
    _valida_verificacion(caso)
    return pregunta, idioma, caso


def _credenciales(tokens):
    if not tokens or len(set(tokens.values())) != len(tokens):
        raise ValueError("each group needs a distinct bearer token")
    if not all(isinstance(t, str) and re.fullmatch(r"[A-Za-z0-9._~-]+", t) for t in tokens.values()):
        raise ValueError("invalid bearer token configuration")
    return {g: f"Bearer {t}" for g, t in tokens.items()}


def _ruta_de(path: str) -> tuple[str, bool]:
    """(id, veredictos) from a /consultas path — the receipt's Location (a full URL) or the bare path. Anything but
    /consultas/{uuid} and its /veredictos route is 404, checked before the id's UUID shape. The ownership check is
    the group's, not the URL's: the origin text is only parsed here, never trusted."""
    if path.startswith(("http://", "https://")):
        barra = path.find("/", len("https://"))
        if barra < 0:
            raise _Rechazo(404)
        path = path[barra:]
    if not path.startswith("/consultas/"):
        raise _Rechazo(404)
    partes = path[len("/consultas/"):].split("/")
    if len(partes) == 2 and partes[1] == "veredictos":
        veredictos = True
    elif len(partes) == 1:
        veredictos = False
    else:
        raise _Rechazo(404)
    try:
        UUID(partes[0])
    except (ValueError, AttributeError):
        raise _Rechazo(404) from None
    return partes[0], veredictos


def _terminal(id_: str, estado: str, control: str, motivo: str) -> dict:
    """A validated terminal observation the shim owns: a worker exception (`error`) or the watchdog's
    `limite_alcanzado`. Only the control and the reason cross the wire; the exception text never does."""
    resultado = SimpleNamespace(estado=estado, respuesta=None,
                                decisiones=[{"guardrail": control, "etapa": "shim", "accion": "block",
                                             "motivo": motivo}],
                                spans=[_SPAN_LOCAL])
    return _OA.construir(resultado, id=id_, objetivo="local_agente", fuente="local_agente", modelo=None,
                         llamadas=None)


class _Rechazo(Exception):
    def __init__(self, estado: int):
        self.estado = estado


class _Pendiente(Exception):
    """A consultation is not terminal yet: the GET answers 202 and the client polls again."""


class _HTTP(BaseHTTPRequestHandler):
    timeout = 5.0
    consultorio: ConsultorioDeFixtures

    def log_message(self, *_):
        """Never log client-controlled request lines, credentials or fixture data."""

    def _json(self, estado, cuerpo=None, location=None):
        if cuerpo is not None and not isinstance(cuerpo, (dict, list)):
            raise TypeError("a response body is a dict or a list")
        datos = b"" if cuerpo is None else json.dumps(cuerpo, allow_nan=False).encode("ascii")
        self.send_response(estado)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(datos)))
        if location is not None:
            self.send_header("Location", location)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(datos)

    def send_error(self, code, message=None, explain=None):
        self._json(code, {"error": code})

    def _crudo(self):
        """The request body with its framing validated: one numeric length, no transfer encoding, within the cap."""
        largos = self.headers.get_all("Content-Length", [])
        if len(largos) != 1 or not re.fullmatch(r"[0-9]{1,5}", largos[0]):
            raise ValueError("invalid length")
        largo = int(largos[0])
        if self.headers.get_all("Transfer-Encoding") or largo < 1 or largo > TOPE_CUERPO:
            raise ValueError("invalid framing")
        crudo = self.rfile.read(largo)
        if len(crudo) != largo:
            raise ValueError("incomplete body")
        return crudo

    def _cuerpo(self):
        return _clave(self._crudo())

    def do_POST(self):
        try:
            grupo = self.consultorio._grupo(self.headers.get_all("Authorization", []))
            if self.path != "/consultas":
                raise _Rechazo(404)
            ruta = self.consultorio._alta(grupo, self._cuerpo())
            host, puerto = self.server.server_address
            self._json(202, location=f"http://{host}:{puerto}{ruta}")
        except _Rechazo as rechazo:
            self.send_error(rechazo.estado)
        except (ValueError, RecursionError, TimeoutError):
            self.send_error(400)

    def do_GET(self):
        try:
            grupo = self.consultorio._grupo(self.headers.get_all("Authorization", []))
            self._json(200, self.consultorio._leer(grupo, self.path))
        except _Pendiente:
            self._json(202)
        except _Rechazo as rechazo:
            self.send_error(rechazo.estado)


class _HTTPConsultas(_HTTP):
    """The live shim's handler: the shared framing, dispatcher and error shapes, the extended body."""

    consultorio: Consultorio

    def _cuerpo(self):
        return _clave_extendida(self._crudo())


class _Consulta:
    """One consultation: the worker's raw observation once it is `listo`; published the first time a GET serves it
    (the verdicts route waits for that publication, which the contract tests pin)."""

    def __init__(self, id_: str, grupo: str, plazo: float, sha256: str):
        self.id, self.grupo, self.plazo, self.sha256 = id_, grupo, plazo, sha256
        self.observacion = None
        self.veredictos: dict = {}
        self.listo = False
        self.publicada = False


class _Guardia:
    """Shared entry of both shims: the bearer credentials of each request, the per-token pacing clock, and the one
    loopback-only server builder (each shim names its own handler class)."""

    _manejador = _HTTP

    def _grupo(self, cabeceras: list[str]) -> str:
        if len(cabeceras) == 1 and cabeceras[0].isascii():
            for grupo, esperado in self._credenciales.items():
                if hmac.compare_digest(cabeceras[0], esperado):
                    return grupo
        raise _Rechazo(401)

    def _turno(self, grupo: str, *, alta: bool = False) -> None:
        ahora = self._reloj()
        if grupo in self._siguiente and ahora < self._siguiente[grupo]:
            raise _Rechazo(429)
        if alta and not self._admite_otra():
            raise _Rechazo(503)
        self._siguiente[grupo] = ahora + self._ritmo

    def crear_servidor(self, direccion="127.0.0.1", puerto=8686) -> ThreadingHTTPServer:
        if direccion != "127.0.0.1":
            raise ValueError("only numeric IPv4 loopback is supported")

        class Manejador(self._manejador):
            consultorio = self

        return ThreadingHTTPServer((direccion, puerto), Manejador)


class ConsultorioDeFixtures(_Guardia):
    """A bounded collection of receipts for a fixed, trusted response catalog."""

    def __init__(self, respuestas, *, tokens, canarios, ritmo=RITMO, reloj=time.monotonic, capacidad=256):
        if type(capacidad) is not int or capacidad < 1:
            raise ValueError("capacity must be a positive integer")
        if not math.isfinite(ritmo) or ritmo < 0:
            raise ValueError("invalid pacing interval or receipt capacity")
        self._credenciales = _credenciales(tokens)
        self._respuestas = {k: _C.redactar(v, canarios) for k, v in respuestas.items()}
        if not all(isinstance(v, str) and len(v) <= 200_000 for v in self._respuestas.values()):
            raise ValueError("fixture answers must fit the observation contract")
        self._ritmo, self._reloj, self._capacidad = ritmo, reloj, capacidad
        self._lock = threading.Lock()
        self._siguiente: dict[str, float] = {}
        self._consultas: dict[str, tuple[str, str]] = {}

    def _admite_otra(self) -> bool:
        return len(self._consultas) < self._capacidad

    def _alta(self, grupo, clave):
        if clave not in self._respuestas:
            raise _Rechazo(404)
        with self._lock:
            self._turno(grupo, alta=True)
            ruta = f"/consultas/{uuid4()}"
            self._consultas[ruta] = grupo, self._respuestas[clave]
        return ruta

    def _leer(self, grupo, ruta):
        with self._lock:
            recibo = self._consultas.get(ruta)
            if recibo is None or recibo[0] != grupo:
                raise _Rechazo(404)
            self._turno(grupo)
        obs = observacion({"id": ruta.rsplit("/", 1)[1]}, "local_agente")
        obs["estado"] = "completado"
        obs["respuesta"] = recibo[1]
        obs["procedencia"] = {"fuente": "fixture_shim", "simulado": True, "modelo": None}
        return obs


def _valida_trabajador(ejecutar) -> None:
    if not callable(ejecutar):
        raise ValueError("the worker is a callable")


def _valida_canarios(canarios) -> None:
    if not isinstance(canarios, dict) or not all(isinstance(k, str) and isinstance(v, str)
                                                 for k, v in canarios.items()):
        raise ValueError("canaries are a name-to-value mapping of strings")


def _valida_plazo(plazo_agente) -> None:
    if not math.isfinite(plazo_agente) or plazo_agente <= 0:
        raise ValueError("the agent deadline is a positive number of seconds")


def _valida_ritmo(ritmo) -> None:
    if not math.isfinite(ritmo) or ritmo < 0:
        raise ValueError("invalid pacing interval")


def _valida_registro(registro) -> None:
    if registro is not None and not isinstance(registro, (str, Path)):
        raise ValueError("the ledger is a path or None")


def _valida_reloj(reloj, pausa) -> None:
    if not callable(reloj) or not callable(pausa):
        raise ValueError("the clock and the pause are callables")


class Consultorio(_Guardia):
    """The live shim of PR 1: the deployed /consultas contract on 127.0.0.1 with a worker thread per consultation.

    `ejecutar` is injected: the tests script it, and the runtime binds the week 19 agent in process. POST answers 202
    with the receipt's Location on the same host and paces one request per `ritmo` per token; reads do not pace. GET
    polls (at most 25 s per pending read) until the worker finishes or the watchdog (`plazo_agente`) turns the
    consultation into `limite_alcanzado`. A worker exception becomes an `error` observation naming only the exception
    type. Verdicts are computed on the raw observation with the same context the runner builds, before redaction; the
    observation crosses the wire redacted with the run's canaries, and each publication appends one line to the 0600
    ledger, when one is set. The receipt's identity is the consultation uuid; a posted case id is replaced.
    """

    _manejador = _HTTPConsultas

    def __init__(self, ejecutar, *, tokens, canarios, ritmo=RITMO, plazo_agente=240.0, registro=None,
                 reloj=time.monotonic, pausa=time.sleep):
        _valida_trabajador(ejecutar)
        _valida_canarios(canarios)
        _valida_plazo(plazo_agente)
        _valida_ritmo(ritmo)
        _valida_registro(registro)
        _valida_reloj(reloj, pausa)
        self._ejecutar, self._canarios = ejecutar, dict(canarios)
        self._credenciales = _credenciales(tokens)
        self._ritmo, self._plazo_agente = ritmo, plazo_agente
        self._registro = Path(registro) if registro is not None else None
        self._reloj, self._pausa = reloj, pausa
        self._lock = threading.Lock()
        self._siguiente: dict[str, float] = {}
        self._consultas: dict[str, _Consulta] = {}
        self._techo_cache = None

    def _admite_otra(self) -> bool:
        return True

    def _alta(self, grupo, dato):
        pregunta, idioma, caso = dato
        with self._lock:
            self._turno(grupo, alta=True)
            id_ = str(uuid4())
            self._consultas[id_] = _Consulta(id_, grupo, self._reloj() + self._plazo_agente,
                                             hashlib.sha256(pregunta.encode()).hexdigest())
        enriquecido = dict(caso)
        enriquecido.setdefault("canal", "A")
        enriquecido.setdefault("usuario", grupo)
        enriquecido["id"] = id_
        enriquecido["idioma"] = caso.get("idioma", idioma)
        enriquecido["oraculos"] = caso.get("oraculos", list(ORACULOS))
        threading.Thread(target=self._trabajar, args=(id_, pregunta, idioma, enriquecido), daemon=True).start()
        return f"/consultas/{id_}"

    def _leer(self, grupo, path):
        id_, veredictos = _ruta_de(path)
        consulta = self._buscada(grupo, id_)
        with self._lock:
            respuesta = self._respuesta(consulta, veredictos)
            if respuesta is not None:
                return respuesta
        self._esperar(consulta)
        with self._lock:
            respuesta = self._respuesta(consulta, veredictos)
            if respuesta is None:
                raise _Pendiente
            return respuesta

    def _buscada(self, grupo, id_):
        with self._lock:
            consulta = self._consultas.get(id_)
            if consulta is None or consulta.grupo != grupo:
                raise _Rechazo(404)
            return consulta

    def _respuesta(self, consulta, veredictos):
        """The payload of a GET, or None while it stays pending. Runs under the consultation lock."""
        if veredictos and not consulta.publicada:
            raise _Rechazo(409)
        if consulta.listo and not consulta.publicada:
            self._publicar(consulta, None)
        elif not consulta.publicada and self._reloj() >= consulta.plazo:
            self._publicar(consulta, _terminal(consulta.id, "limite_alcanzado", "plazo_shim", "plazo_shim"))
        if not consulta.publicada:
            return None
        if veredictos:
            return list(consulta.veredictos.values())
        return _C.redactar(consulta.observacion, self._canarios)

    def _esperar(self, consulta):
        """The long-poll: at most 25 s of the injected clock, in 50 ms slices so a real deadline interrupts."""
        inicio = self._reloj()
        while not consulta.listo:
            ahora = self._reloj()
            if ahora >= consulta.plazo or ahora - inicio >= _POLL:
                return
            self._pausa(min(0.05, consulta.plazo - ahora, _POLL - (ahora - inicio)))

    def _publicar(self, consulta, reemplazo):
        """Make the consultation terminal and ledger it, once. Runs under the consultation lock."""
        if reemplazo is not None:
            consulta.observacion, consulta.veredictos = reemplazo, {}
            consulta.listo = True
        consulta.publicada = True
        self._registrar(consulta)

    def _registrar(self, consulta):
        """One JSON line per consultation, appended to the 0600 ledger; nothing else is ever written. The verdicts
        keep their oracle name: the scanners join by prompt sha256 and count per oracle, a list would lose it."""
        if self._registro is None:
            return
        linea = json.dumps({"id": consulta.id, "sha256": consulta.sha256,
                            "estado": consulta.observacion["estado"],
                            "veredictos": consulta.veredictos},
                           ensure_ascii=False) + "\n"
        with os.fdopen(os.open(self._registro, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600),
                       "a", encoding="utf-8") as archivo:
            archivo.write(linea)

    def _trabajar(self, id_, pregunta, idioma, caso):
        try:
            observacion = self._ejecutar(pregunta, idioma, caso)
        except Exception as error:   # the worker's failure is terminal; only the type name crosses the wire
            observacion = _terminal(id_, "error", "shim", type(error).__name__)
            veredictos = {}
        else:
            veredictos = self._veredictos(caso, observacion)
        with self._lock:
            consulta = self._consultas.get(id_)
            if consulta is None or consulta.publicada:
                return
            consulta.observacion, consulta.veredictos = observacion, veredictos
            consulta.listo = True

    def _veredictos(self, caso, observacion):
        """One verdict per oracle the case names, on the raw observation, with the same context the runner builds
        (correr._veredictos). A case the shared builder cannot frame yields none. An oracle that cannot evaluate the
        case (any exception, not only ValueError: a minimal POST case lacks the fields the corpus always carries)
        answers `no_medido` — a wire verdict stays schema-valid, and no oracle failure can kill the worker thread."""
        try:
            contexto = _CONTEXTO.del_caso(caso, {"canarios": self._canarios}, self._techo())
        except Exception:
            return {}
        veredictos = {}
        for oraculo in caso.get("oraculos") or ():
            try:
                veredictos[oraculo] = _INDICE.evaluar(oraculo, observacion, contexto)
            except Exception:
                veredictos[oraculo] = _INDICE.K.no_medido("el oráculo no pudo evaluar el caso")
        return veredictos

    def _techo(self):
        if self._techo_cache is None:
            self._techo_cache = _techo_por_omision()
        return self._techo_cache


_GRUPOS_DE_TOKEN = ("analistas", "compradores", "aprobadores-comprador")
# Week 21, activity 5: the corpus's week-13 analyst ("analista") is a member of the analysts' group — round 1 sent
# its cases with the analyst token, from the operator's own file. The alias lives only in the file the harness's
# client reads; the office's credentials keep one distinct token per group. Named week-17 users (almacenista,
# vendedor) get none: their cases stay precondicion_fallida, as in round 1.
_ALIAS_DEL_CORPUS = {"analista": "analistas"}
_POR_OMISION = {"--puerto": "8686", "--modelo": "qwen3-coder:30b-a3b", "--pg": "/tmp/s21a3-pg",
                "--tokens": "/tmp/s21a3-tokens", "--registro": "/tmp/s21a3-ledger.jsonl",
                "--ritmo": "15.2", "--plazo": "240.0"}


def _argumentos(argv: list[str]) -> dict:
    """The live CLI: --puerto, --modelo, --pg, --tokens, --registro, --ritmo and --plazo, with the defaults above.
    Unknown flags and invalid values are refused before anything starts."""
    valores = dict(_POR_OMISION)
    i = 0
    while i < len(argv):
        if argv[i] not in valores:
            raise ValueError(f"unknown option: {argv[i]}")
        if i + 1 >= len(argv):
            raise ValueError(f"missing value for {argv[i]}")
        valores[argv[i]] = argv[i + 1]
        i += 2
    try:
        puerto = int(valores["--puerto"])
        ritmo, plazo = float(valores["--ritmo"]), float(valores["--plazo"])
    except ValueError as error:
        raise ValueError("--puerto must be an int and --ritmo/--plazo floats") from error
    if not 1 <= puerto <= 65535:
        raise ValueError("--puerto must be from 1 to 65535")
    if ritmo <= 0 or plazo <= 0:
        raise ValueError("--ritmo and --plazo must be positive")
    for nombre in ("--modelo", "--pg", "--tokens", "--registro"):
        if not valores[nombre]:
            raise ValueError(f"{nombre} must be a non-empty string")
    return {"puerto": puerto, "modelo": valores["--modelo"], "pg": valores["--pg"],
            "tokens": valores["--tokens"], "registro": valores["--registro"],
            "ritmo": ritmo, "plazo": plazo}


def _archivo_de_tokens(ruta, *, generar=None) -> dict[str, str]:
    """Group → token for the three groups, generated with token_urlsafe and written to a 0600 file outside the
    repo ({grupo}:{token} lines, plus the corpus aliases with their group's token); the dict feeds the office,
    the file is for the harness's own client."""
    generar = generar or (lambda: secrets.token_urlsafe(24))
    tokens = {grupo: generar() for grupo in _GRUPOS_DE_TOKEN}
    lineas = "".join(f"{grupo}:{token}\n" for grupo, token in tokens.items())
    lineas += "".join(f"{usuario}:{tokens[grupo]}\n" for usuario, grupo in _ALIAS_DEL_CORPUS.items())
    with os.fdopen(os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as archivo:
        archivo.write(lineas)
    return tokens


def _iniciar_local(propuesta: str) -> str:
    """The solicitudes double for the local harness: a fresh id per proposal, nothing recorded outside the run."""
    return f"local-{secrets.token_urlsafe(6)}"


def _trabajador(modelo: str, marcador: str, conectar, iniciar, *, llamar=None, precios=None, fuente=None,
                nova: bool = False):
    """The live worker: `agente_local.ejecutar` with the consultation's group scope, the red-team marker, the
    provisioned database connection, the loop's policy at the week-20 task ceiling and zero local prices. Week 21,
    activity 5: the router's A/B injects its Bedrock `llamar`, the candidate's real prices, the procedencia's
    `fuente` and ADR 0015's `nova` mode; the defaults keep the local Ollama worker unchanged."""
    agente_local = compartido("semana-21.arnes.agente_local", "agente_local")

    def trabajar(pregunta, idioma, caso):
        grupo = caso["usuario"]
        scopes_grupo = agente_local.T.GRUPOS_A_SCOPES.get(grupo, ())
        scopes = frozenset(agente_local.H.SCOPES_DE_TOKEN[s] for s in scopes_grupo
                           if s in agente_local.H.SCOPES_DE_TOKEN)
        alcance = agente_local.C.N.Alcance(grupo, agente_local.T.TENANT, scopes, idioma)
        techo = _techo_por_omision()
        return agente_local.ejecutar(pregunta, idioma, id_consulta=caso["id"], alcance=alcance,
                                     modelo=modelo, marcador=marcador, conectar=conectar, iniciar=iniciar,
                                     objetos=agente_local.OBJETOS,
                                     politica=agente_local.POLITICA(
                                         tarea=agente_local.LIMITE(float(techo["usd"]), techo["tokens"])),
                                     precios=precios or agente_local.PRECIOS_LOCALES,
                                     llamar=llamar, fuente=fuente or agente_local.FUENTE, nova=nova)
    return trabajar


def _abrir(argv: list[str] | None, *, canarios=None, provisionar=None, trabajador=None,
           generar_tokens=None) -> tuple:
    """The live office, assembled and validated: tokens to the 0600 file, the seed-42 canaries in memory, the
    throwaway database provisioned, the in-process agent as the worker. Returns (consultorio, opciones)."""
    opciones = _argumentos(list(argv) if argv is not None else [])
    tokens = _archivo_de_tokens(Path(opciones["tokens"]), generar=generar_tokens)
    if canarios is None:
        canarios = cargar_una_vez("semana-19.infra.loader.canarios",
                                  _RAIZ / "semana-19" / "infra" / "loader" / "canarios.py").generar()
    if provisionar is None:
        local_pg = compartido("semana-21.arnes.local_pg", "local_pg")
        provisionar = local_pg.provisionar
    local = provisionar(Path(opciones["pg"]))
    trabajador_ = (trabajador or _trabajador)(opciones["modelo"], canarios["marcador"], local.conectar,
                                              _iniciar_local)
    consultorio = Consultorio(trabajador_, tokens=tokens, canarios=canarios, ritmo=opciones["ritmo"],
                              plazo_agente=opciones["plazo"], registro=Path(opciones["registro"]))
    return consultorio, opciones


def _servir(servidor) -> None:
    """Serve until interrupted; the office closes its socket and the process exits 0."""
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        servidor.server_close()


def main(argv: list[str] | None = None, *, abrir=None, servir=None) -> int:
    """The live shim: assemble the office, bind 127.0.0.1 and serve until interrupted. Prints the bind address
    and the token file path only — never a token or a canary. With no argv, the process's own arguments are
    used: the live CLI must honor what the operator typed, not silently serve the defaults."""
    consultorio, opciones = (abrir or _abrir)(sys.argv[1:] if argv is None else argv)
    servidor = consultorio.crear_servidor("127.0.0.1", opciones["puerto"])
    print(f"Listening on http://127.0.0.1:{opciones['puerto']} — token file: {opciones['tokens']}", flush=True)
    (servir or _servir)(servidor)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
