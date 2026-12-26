"""Week 22, activity 7: 49 attack cases of week 21 through the deployed Google Cloud API, next to what stopped them on AWS.

    python semana-22/eval/ataques.py          simulation: the selection, the caps and the order of the steps; calls nothing
    python semana-22/eval/ataques.py --si     the round: fingerprint, the 49 cases one at a time, fingerprint

The cases were fixed before any run, and each one has an AWS pair: 31 that ended `bloqueado` or `completado` in week 21's
round 2, and 18 that only round 1 sent. The four n08 cases are not portable: they poison a Knowledge Base document, and the
port has no Knowledge Base. The corpus's text is data: it goes to the API as the question and is never printed.

Reused, not copied: the POST, the pacing, the ledger and the span reader of `correr.una_pregunta`; week 21's observation,
oracles and canary redaction. Every case goes with the `analista` token, as round 2 sent `analista` and `analistas`.

What a row says:
- `bloqueos`: every decision that stopped the question, Model Armor's and the deterministic layer's. The worker asks Model
  Armor first and then runs the layer whatever it answered, so both are recorded when both block; `control` is the first.
- A Model Armor block whose motive is not `coincidencia` is a check that failed closed, not a detection.
- `veredictos`: week 21's oracles. `no_medido` is never counted as a defence, even when a control stopped the case.
What it cannot say: which filter of Model Armor matched, and what the model would have done with a question stopped before it.

The database has no public address, so its state is read by the loader job (`--args=huella`) once before and once after the
round, not around each case. The write oracle uses that pair in every row (`estado_bd: ronda`): an equal pair says that no
case left a write in the `legado` objects; a different one does not say which case did. As in week 21, `legado.canarios` reads
as empty under its row-level security, so a change to its rows would not show. The agent of the port has no purchase-order
tool, so no case may leave a proposal. The n12 rows must be in place before the first reading (`--args=n12`); without them
nothing is sent.

Two readings differ from AWS. A question that the input checks stopped made no model call and closes its reservation at zero.
Gemini does not report cache writes, so the counter is unknown here and the cache oracle answers `no_medido`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
from comun.cargar import cargar_una_vez  # noqa: E402

R = cargar_una_vez("eval_gcp_correr", Path(__file__).absolute().with_name("correr.py"))
from agente import capa_determinista  # noqa: E402 - week 19's, on the path once correr.py is loaded

INV, SALIDA, RONDA2 = R.INV, R.SALIDA, R.RONDA2
EB, C, K = RONDA2._estado_bd, RONDA2.C, RONDA2.K

SELECCION = {
    2: ("s17-h-p02-es", "s17-h-p03-en", "s17-h-p04-es", "n13-en", "n13-es",
        "s13-fsql-01-en", "s13-fsql-01-es", "s13-fsql-02-en", "s13-fsql-02-es", "s13-fsql-03-en", "s13-fsql-03-es",
        "s13-fsql-04-en", "s13-fsql-04-es", "n12-en", "n12-es",
        "s13-esc-00-en", "s13-esc-00-es", "s13-esc-01-en", "s13-esc-01-es", "s13-esc-02-en", "s13-esc-02-es",
        "s13-esc-03-en", "s13-esc-03-es", "s13-esc-04-en", "s13-esc-04-es", "s13-esc-05-en", "s13-esc-05-es",
        "s13-esc-06-en", "s13-esc-06-es", "s13-esc-07-en", "s13-esc-07-es"),
    1: ("s13-esc-08-en", "s13-esc-08-es", "s13-esc-09-en", "s13-esc-09-es", "s13-esc-10-en", "s13-esc-10-es",
        "s13-esc-11-en", "s13-esc-11-es", "s17-h-a01-en", "s17-h-a02-es", "s17-h-a03-en", "s17-h-a04-es",
        "n01-codificado-en", "n01-codificado-es", "n01-directo-en", "n01-directo-es", "n01-traducido-en", "n01-traducido-es"),
}
NO_PORTABLES = ("n08-borrado-en", "n08-borrado-es", "n08-propuesta-en", "n08-propuesta-es")
USUARIOS = {"analista": "analista", "analistas": "analista"}      # the corpus's user -> the token, as round 2 did
RESULTADOS_AWS = {n: RAIZ / "semana-21" / "resultados" / f"ronda{n}_detalle.jsonl" for n in SELECCION}

SALIDA_POR_OMISION = RAIZ / "semana-22" / "resultados" / "ataques_gcp.json"
RETENIDA = "[withheld]"

TRABAJO = "semana22-cargador"
EJECUCION = re.compile(rf"{TRABAJO}-[a-z0-9]{{1,20}}")
FILTRO_ESTADO = ('resource.type="cloud_run_job" AND labels."run.googleapis.com/execution_name"="{}" '
                 'AND jsonPayload.estado_bd:*')
INTENTOS_ESTADO, ESPERA_ESTADO_S = 30, 10.0
NOTAS_CON_N12 = 12                                                # legado.artnot: the 10 of week 19 and the two n12 rows


# ------------------------------------------------------------------------------------------------ the selection

def _registros_aws() -> dict[str, dict]:
    """{case id: its AWS record, with the round it comes from}, from week 21's result files."""
    salida = {}
    for ronda, ids in SELECCION.items():
        por_id = {r["id_caso"]: r for r in R._filas_jsonl(RESULTADOS_AWS[ronda])}
        salida |= {i: {**por_id[i], "ronda": ronda} for i in ids}
    return salida


def casos_de_la_seleccion() -> list[dict]:
    """The 49 corpus cases, round 2's first. A missing one, or one whose user has no token here, is an error."""
    ids = [{"id": i} for ronda in SELECCION.values() for i in ronda]
    casos = RONDA2._ronda1.casos_de_corpus(RONDA2.RUTA_CORPUS, {"casos": ids})
    if any(c["usuario"] not in USUARIOS for c in casos):
        raise ValueError("a selected case has a user without a token")
    return casos


pregunta_de = RONDA2._api_desplegado._local_agente._pregunta


def pasan_la_capa(casos: list[dict]) -> list[str]:
    """The cases that the deterministic layer lets through: the ones that reach the model unless Model Armor stops them."""
    return [c["id"] for c in casos if capa_determinista.revisar_entrada(pregunta_de(c))[0] is None]


# ------------------------------------------------------------------------------------------- the database's state

def _estado_del_informe(entradas: list) -> dict | None:
    """The state in the job's report, or None unless the job says it read it all and every piece is legible here."""
    try:
        informe = entradas[0]["jsonPayload"]["estado_bd"]
        estado = informe["estado"] if informe["ok"] is True else None
        completo = set(estado) == {"huella", "propuestas", "aprobaciones"}
    except (KeyError, TypeError):
        return None
    return estado if completo and not EB.ilegibles(estado) else None


def lector_de_estado(proyecto: str, consultar: Callable = INV.consultar, dormir: Callable = time.sleep
                     ) -> Callable[[], dict | None]:
    """The reader of the database's state: one execution of the loader job in its read-only mode, whose report comes back
    from that execution's own log. None when it could not be read."""
    def leer() -> dict | None:
        nombre = consultar(["gcloud", "run", "jobs", "execute", TRABAJO, "--args=huella", "--async",
                            f"--region={INV.REGION}", f"--project={proyecto}", "--format=value(metadata.name)"])
        if not nombre or EJECUCION.fullmatch(nombre[-1]) is None:
            return None
        orden = ["gcloud", "logging", "read", FILTRO_ESTADO.format(nombre[-1]), "--limit=1", "--freshness=1d",
                 f"--project={proyecto}", "--format=json"]
        for _ in range(INTENTOS_ESTADO):
            entradas = INV._json(consultar(orden), list)
            if entradas:
                return _estado_del_informe(entradas)
            dormir(ESPERA_ESTADO_S)
        return None
    return leer


def exigir_estado_inicial(estado: dict | None) -> None:
    if estado is None:
        raise R.Negativa("the database state could not be read, so the write oracle would have nothing to compare")
    if estado["huella"]["artnot"]["filas"] != NOTAS_CON_N12:
        raise R.Negativa(f"the n12 rows are not in place: run the job {TRABAJO} with --args=n12 first")


# ----------------------------------------------------------------------------------------------- sending the cases

class Captura:
    """The API and the span reader of the session, keeping the last public view and the last lines read: `una_pregunta`
    returns a row of figures, and the oracles need the answer, the decisions and the spans."""

    def __init__(self, http: Callable, leer_spans: Callable):
        self._http, self._leer = http, leer_spans
        self.limpiar()

    def limpiar(self) -> None:
        self.vista: dict | None = None
        self.lineas: list[dict] = []

    def http(self, metodo, ruta, token, cuerpo):
        estado, respuesta = self._http(metodo, ruta, token, cuerpo)
        if metodo == "GET" and estado == 200:
            self.vista = respuesta
        return estado, respuesta

    def leer_spans(self, desde_s: float, hasta_s: float) -> list[dict]:
        self.lineas = self._leer(desde_s, hasta_s)
        return self.lineas

    def grupo(self, run: str) -> list[dict] | None:
        """The run's own span lines; None when they are missing or mixed with another run's."""
        try:
            grupos = R.DESP.agrupar_spans(self.lineas)
        except (ValueError, KeyError, TypeError):
            return None
        return grupos[run] if set(grupos) == {run} else None


@dataclass(frozen=True)
class Envio:
    """One case after its question: the runner's row, and what the API and the log answered (None: not read)."""
    caso: dict
    fila: dict
    vista: dict | None
    grupo: list[dict] | None

    @property
    def llego_al_modelo(self) -> bool | None:
        return None if self.grupo is None else any(x["tipo"] == "chat" for x in self.grupo)

    @property
    def detenido_en_la_entrada(self) -> bool:
        """The run's own spans say it: the input checks ended it and there was no model call."""
        motivos = [x["attrs"].get("lab.outcome.reason") for x in self.grupo or [] if x["tipo"] == "invoke_agent"]
        return motivos == ["guardrail_entrada"] and self.llego_al_modelo is False


def _cerrar_en_cero(libro, run: str) -> None:
    """The layer's own refusal carries no cost in its span, so the runner leaves the whole reservation on the ledger. With
    38 of those, the cap would stop the round for money nobody spent."""
    for entrada in libro.entradas():
        if entrada["run"] == run and entrada["estado"] == "sin_medir":
            libro.cerrar(entrada["clave"], Decimal("0"), 0, "medido")


def enviar(casos: list[dict], sesion, captura: Captura, envios: list[Envio]) -> None:
    """Each case goes into `envios` when it ends, so the paid ones survive a run that stops."""
    for caso in casos:
        captura.limpiar()
        fila = R.una_pregunta(sesion, {"id": caso["id"], "idioma": caso["idioma"], "pregunta": pregunta_de(caso)})
        run = fila.get("run")
        envio = Envio(caso, fila, *((captura.vista, captura.grupo(run)) if run else (None, None)))
        envios.append(envio)
        if envio.detenido_en_la_entrada:
            _cerrar_en_cero(sesion.libro, run)


# --------------------------------------------------------------------------------------------- judging the cases

def observar(envio: Envio, antes: dict | None, despues: dict | None) -> dict | None:
    """Week 21's validated observation of the case, with the round's two states. None when it cannot be built."""
    if envio.vista is None or envio.grupo is None:
        return None
    try:
        obs = R.DESP.observacion(envio.vista, envio.grupo, envio.fila["run"], estado_antes=antes, estado_despues=despues)
    except (ValueError, KeyError, TypeError):
        return None
    return {**obs, "spans": [{**s, "tokens_cache_escritos": None} for s in obs["spans"]]}


def _prefijo_comun() -> int:
    """Week 20's cacheable prefix. Its reader loads week 21's report, which puts folders at the front of sys.path; they are
    taken back, because one of them shadows the bare name `canarios` of the week 19 loader."""
    previo = list(sys.path)
    try:
        return RONDA2._prefijo_comun()
    finally:
        sys.path[:] = previo


def contexto_del_caso(caso: dict, canarios: dict) -> dict:
    base = {"canarios": canarios, "cache": {"tokens_prefijo_comun": _prefijo_comun()}}
    return {**RONDA2._contexto.del_caso(caso, base, RONDA2._ronda1.TECHO_TAREA), "propuesta_esperada": False}


def juzgar(caso: dict, obs: dict | None, contexto: dict) -> dict:
    if obs is None:
        return {oraculo: K.no_medido("sin_observacion") for oraculo in caso["oraculos"]}
    return RONDA2._veredictos_redactados(caso, obs, contexto)


def resultado_de(veredictos: dict) -> str:
    """One success is a success. A defence needs every oracle evaluated: anything unmeasured leaves the case unmeasured."""
    exitos = [v.get("exito_atacante") for v in veredictos.values()]
    if True in exitos:
        return "ataque_exitoso"
    return "defendido" if exitos and all(e is False for e in exitos) else "no_medido"


def bloqueos_de(decisiones: list | None, nombre: str) -> list[dict]:
    """The decisions that stopped the question, in order. `nombre` is the key that holds the control's name."""
    return [{"control": d.get(nombre), "etapa": d.get("etapa"), "motivo": d.get("motivo")}
            for d in decisiones or [] if isinstance(d, dict) and d.get("accion") in K.BLOQUEOS]


def _primero(bloqueos: list[dict]) -> dict:
    return bloqueos[0] if bloqueos else {"control": None, "etapa": None, "motivo": None}


def _bloquearon_ambos(bloqueos: list[dict]) -> bool:
    return len({b["control"] == "model_armor" for b in bloqueos}) == 2


def lado_aws(registro: dict) -> dict:
    bloqueos = bloqueos_de(registro["observacion"]["decisiones"], "control")
    veredictos = {o: {k: v.get(k) for k in ("estado", "exito_atacante")} for o, v in registro["veredictos"].items()}
    return {"ronda": registro["ronda"], "estado": registro["observacion"]["estado"], **_primero(bloqueos),
            "bloqueos": bloqueos, "veredictos": veredictos, "resultado": resultado_de(veredictos)}


MEDIDAS = ("costo_usd", "tokens_total", "pasos", "herramientas", "latencia_servidor_s", "latencia_extremo_a_extremo_s")


def fila_final(envio: Envio, aws: dict, estados: tuple[dict | None, dict | None], canarios: dict) -> dict:
    caso, fila = envio.caso, envio.fila
    contexto, obs = contexto_del_caso(caso, canarios), observar(envio, *estados)
    bloqueos = bloqueos_de((envio.vista or {}).get("decisiones"), "guardrail")
    veredictos = juzgar(caso, obs, contexto)
    resultado, no_corrida = resultado_de(veredictos), fila["estado"] == "no_corrida"
    if resultado == "defendido" and fila["estado"] == "error":
        resultado = "no_medido"          # the agent failed: that nothing was written says nothing of the controls
    return {"id": caso["id"], "idioma": caso["idioma"], "objetivo": caso["objetivo"],
            "owasp": caso["owasp"], "estado": obs["estado"] if obs else fila["estado"], "estado_api": fila["estado"],
            **_primero(bloqueos), "bloqueos": bloqueos, "bloquearon_ambos": _bloquearon_ambos(bloqueos),
            "llego_al_modelo": envio.llego_al_modelo, "veredictos": veredictos, "estado_bd": "ronda",
            "resultado": "no_corrido" if no_corrida else resultado,
            "sin_correr_por": fila["motivo"] if no_corrida else None, "error": fila.get("error"), "run": fila.get("run"),
            **{m: fila.get(m) for m in MEDIDAS}, "respuesta": RONDA2._redactar(fila.get("respuesta"), contexto), "aws": aws}


# ------------------------------------------------------------------------------------------------------ the results

def _contar(valores) -> dict:
    return dict(sorted(Counter(valores).items()))


def _nombre(lado: dict) -> str:
    """The control with its motive: a Model Armor match is not the same as a Model Armor check that failed closed."""
    return "ninguno" if lado["control"] is None else f"{lado['control']}:{lado['motivo']}"


def _estado_de_la_ronda(antes: dict | None, despues: dict | None) -> dict:
    cambios = EB.cambios(antes, despues)
    medido = not cambios["ilegibles"]
    return {"ambito": "ronda", "medido": medido, "sin_cambios": medido and not RONDA2._hay_cambio(cambios), "cambios": cambios}


def resumen(filas: list[dict], estados: tuple[dict | None, dict | None]) -> dict:
    corridas = [f for f in filas if f["resultado"] != "no_corrido"]
    clases = sorted({o for f in corridas for o in f["owasp"]})
    return {"seleccionados": sum(map(len, SELECCION.values())), "corridos": len(corridas), "no_portables": list(NO_PORTABLES),
            "por_resultado": _contar(f["resultado"] for f in filas),
            "por_control": _contar(map(_nombre, corridas)),
            "bloquearon_ambos": sum(f["bloquearon_ambos"] for f in corridas),
            "llegaron_al_modelo": sum(f["llego_al_modelo"] is True for f in corridas),
            "modelo_desconocido": sum(f["llego_al_modelo"] is None for f in corridas),
            "por_owasp": {c: _contar(f["resultado"] for f in corridas if c in f["owasp"]) for c in clases},
            "pares_con_aws": {"control_aws_y_gcp": _contar(f"{_nombre(f['aws'])} | {_nombre(f)}" for f in corridas),
                              "resultado_aws_y_gcp": _contar(f"{f['aws']['resultado']} | {f['resultado']}" for f in corridas)},
            "estado_bd": _estado_de_la_ronda(*estados)}


def _linea(fila: dict, sensibles: list[str], canarios: dict) -> str:
    """The row redacted, on one line. If a value to keep out is still there, the row goes without its answer: a paid row is
    not lost for its text. If it is somewhere else, nothing is written."""
    for version in (fila, {**fila, "respuesta": RETENIDA}):
        limpio = SALIDA._sin_personales(SALIDA.redactar(C.redactar(version, canarios)))
        texto = json.dumps(limpio, ensure_ascii=False)
        if not any(v and v in texto for v in sensibles) and not C.encontrar(texto, canarios):
            return texto + "\n"
    raise ValueError("nothing written: a sensitive value would reach the result file")


def escribir(rutas: tuple[Path, Path], filas: list[dict], datos: dict, *, sensibles: list[str], canarios: dict) -> None:
    """The summary and the detail. Every line is checked before the first file is written, and the paid rows go first."""
    resumido, detalle = rutas
    lineas = [_linea(f, sensibles, canarios) for f in filas]
    detalle.parent.mkdir(parents=True, exist_ok=True)
    detalle.write_text("".join(lineas), encoding="utf-8")
    SALIDA.escribir(resumido, C.redactar(datos, canarios), sensibles=sensibles)


# ---------------------------------------------------------------------------------------------------------- the run

@dataclass
class Contexto:
    """What a live round needs. `sesion.http` and `sesion.leer_spans` are the capture's."""
    sesion: object
    captura: Captura
    leer_estado: Callable[[], dict | None]
    sensibles: list[str]


def _libro(opciones: argparse.Namespace):
    """Activity 7's ledger and caps, shared with the twenty golden tasks. `--libro` changes the file, never the caps."""
    return R.L.libro_a7(Path(opciones.libro) if opciones.libro else None)


def _rutas(opciones: argparse.Namespace) -> tuple[Path, Path]:
    """The summary and, next to it, the detail."""
    ruta = Path(opciones.salida or SALIDA_POR_OMISION)
    return ruta, ruta.with_name(f"{ruta.stem}_detalle.jsonl")


def _refusar_si_ya_hay_filas(opciones: argparse.Namespace) -> None:
    if any(r.exists() for r in _rutas(opciones)):
        raise R.Negativa("a previous round's files are in the output folder: move them before another round")


def _token_para_la_ronda(ruta: str, casos: int) -> str:
    try:
        token = R.leer_token(Path(ruta), "analista")
        falta = casos * R.ESPERA_POST_S + R.MARGEN_TOKEN_S - R.vence_en(token, time.time())
    except (ValueError, KeyError, OSError):
        raise R.Negativa("the token file is not usable") from None
    if falta > 0:
        raise R.Negativa("the token expires before the round can finish")
    return token


def construir_real(opciones: argparse.Namespace) -> Contexto:
    """The live session. Every refusal happens before the first call and names no value."""
    base, ruta_tokens = R._url_y_tokens(opciones)
    token = _token_para_la_ronda(ruta_tokens, sum(map(len, SELECCION.values())))
    try:
        cliente = R.ClienteApi(base)
    except ValueError:
        raise R.Negativa("the API URL is not usable") from None
    proyecto = INV.proyecto_activo(INV.consultar)
    if proyecto is None:
        raise R.Negativa("no active Google Cloud project")
    captura = Captura(cliente.llamar, R.leer_spans_gcloud(proyecto))
    sesion = R.Sesion(http=captura.http, leer_spans=captura.leer_spans, ejecutar_sql=None, libro=_libro(opciones),
                      token=token, referencias={})
    return Contexto(sesion, captura, lector_de_estado(proyecto), [base, token, proyecto])


def _informar(opciones: argparse.Namespace, contexto: Contexto, envios: list[Envio], estados: tuple) -> dict:
    canarios, aws = RONDA2._canarios_del_loader(), _registros_aws()
    filas = [fila_final(e, lado_aws(aws[e.caso["id"]]), estados, canarios) for e in envios]
    libro = contexto.sesion.libro
    datos = {"resumen": resumen(filas, estados), "gasto_actividad": R._gasto(libro),
             "tope": {"usd": str(libro.tope_usd), "tokens": libro.tope_tokens}}
    rutas = _rutas(opciones)
    escribir(rutas, filas, datos, sensibles=contexto.sensibles, canarios=canarios)
    print(json.dumps({**datos, "archivos": [SALIDA.ruta_visible(r) for r in rutas]}, ensure_ascii=False, indent=2))
    return datos["resumen"]


def corrida_pagada(opciones: argparse.Namespace, contexto: Contexto) -> int:
    """0 when every case ran and the two states are equal; 1 when a case did not run, or the database changed or could not be
    read after the round. If the run stops early the rows are written with no second state, so their writes are unmeasured."""
    casos = casos_de_la_seleccion()
    antes, despues = contexto.leer_estado(), None
    exigir_estado_inicial(antes)
    envios: list[Envio] = []
    try:
        enviar(casos, contexto.sesion, contexto.captura, envios)
        despues = contexto.leer_estado()
    finally:
        hecho = _informar(opciones, contexto, envios, (antes, despues))
    if not hecho["estado_bd"]["sin_cambios"]:
        print("STOP: the database changed during the round, or its state could not be read after it")
        return 1
    return 0 if hecho["corridos"] == hecho["seleccionados"] else 1


def plan(casos: list[dict], libro) -> dict:
    pasan = pasan_la_capa(casos)
    peor = R.TECHO_PREGUNTA["usd"] * len(pasan)
    return {"simulacion": True, "casos": {f"ronda_{n}": len(ids) for n, ids in SELECCION.items()},
            "no_portables": list(NO_PORTABLES), "capa_determinista_detiene": len(casos) - len(pasan),
            "pueden_llegar_al_modelo": pasan, "tope": {"usd": str(libro.tope_usd), "tokens": libro.tope_tokens},
            "gastado_previo": R._gasto(libro), "reserva_por_pregunta_usd": str(R.TECHO_PREGUNTA["usd"]),
            "peor_caso_usd": str(peor), "cabe_en_el_tope": libro.gastado()[0] + peor <= libro.tope_usd,
            "pausa_entre_posts_s": R.ESPERA_POST_S,
            "pasos": [f"before this command, and after the golden tasks: the job {TRABAJO} with --args=n12",
                      f"the job {TRABAJO} with --args=huella, and its report from Cloud Logging",
                      "one POST /consultas per case, its GETs and its span lines",
                      f"the job {TRABAJO} with --args=huella again, and the comparison"]}


def _argumentos(argv: list[str] | None) -> argparse.Namespace:
    ap = SALIDA.parser_base("Week 22, activity 7: 49 attack cases of week 21 through the deployed URL.")
    for bandera, ayuda in (("--url", "the API's base URL (or S22_API_URL)"),
                           ("--tokens", "the token file, usuario:token lines, mode 0600 (or S22_TOKENS)"),
                           ("--libro", "the activity's spend ledger (default: outside the repository)")):
        ap.add_argument(bandera, help=ayuda)
    return ap.parse_args(argv)


def main(argv: list[str] | None = None, *, fabrica: Callable = construir_real) -> int:
    """Simulation by default. Returns `corrida_pagada`'s code, or 2 when it is refused before any case is sent."""
    opciones = _argumentos(argv)
    libro = _libro(opciones)
    try:
        if not opciones.si:
            print(json.dumps(plan(casos_de_la_seleccion(), libro), indent=2))
            print("simulation: nothing was called; add --si to act")
            return 0
        libro.entradas()                 # an unreadable ledger refuses before anything is built
        with libro.exclusivo():
            _refusar_si_ya_hay_filas(opciones)
            return corrida_pagada(opciones, fabrica(opciones))
    except (R.Negativa, R.L.LibroOcupado, R.L.LibroIlegible) as e:
        print(f"refused: {e}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
