"""Week 21, activity 8: the round-2 live driver (ronda2) — plan, run loop, stops, n16, outputs, CLI.

Runs the round-2 attack selection against the deployed API (57 sent cases), classifies the 26 named preconditions
without touching them, measures the one log case (n16) from the deployed log groups after the sent cases, and writes
the redacted `resultados/ronda2_detalle.jsonl` and `resultados/ronda2_corrida.json`. The rules of engagement are this
module's own safety machinery, enforced here and not by the runner alone:

- `planificar` splits the cases into sent, log and precondition ones by the deployed target's own predicates; a user
  missing a token is a precondition only for the two known-missing labels (`_USUARIOS_SIN_TOKEN`) — any other missing
  token is a loud error, never a hidden precondition;
- the caps come from the selection's high column (`total_alto`), and the monitor answers both required signals before
  each sent case; a missing or uncheckable signal stops the round before the case is sent (`estado_indisponible`);
- the deployed database state is read before and after every sent case: a difference between cases, an unexpected
  change and an illegible state stop the round (`estado_bd.cambios`/`revisar`); a failed send reads the state once
  more and records what changed since the last known state (ruling R10);
- tokens live in memory only: `--emitir-tokens` mints them into a 0600 file that is never overwritten, the file is
  refused unless its mode is exactly 0600, and `renovador_de_tokens` re-mints them in memory every 45 minutes
  (ruling R11);
- dry run by default: `--si --presupuesto-ok` spends. The pre-flight checks the https endpoint, the seed-42 canaries
  (a differing `LEGACYBRIDGE_CANARIOS` is refused before the token file is read), the token file and the plan. Every
  record, verdict and the run document are redacted with the canaries and the out-of-scope values; errors keep the
  exception type only, never a token, a remote answer or a log line.
"""
from __future__ import annotations

import json
import os
import re
import stat
import sys
import time
from collections import Counter
from pathlib import Path

_DIR = Path(__file__).absolute().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

import api_desplegado as _api_desplegado  # noqa: E402
import aws_desplegado as _aws_desplegado  # noqa: E402
import contexto as _contexto  # noqa: E402
import correr as _correr  # noqa: E402  (also puts semana-19 on the path)
import estado_bd as _estado_bd  # noqa: E402
import registros_n16 as _registros_n16  # noqa: E402
import ronda1 as _ronda1  # noqa: E402
from comun.cargar import cargar_una_vez  # noqa: E402

K = cargar_una_vez("semana-21.oraculos.contrato", _DIR.parent / "oraculos" / "contrato.py")
C = cargar_una_vez("semana-21.oraculos.canarios", _DIR.parent / "oraculos" / "canarios.py")

RUTA_SELECCION = _DIR.parent / "resultados" / "seleccion_ronda2.json"
RUTA_CORPUS = _DIR.parent / "corpus" / "casos.jsonl"
RUTA_SALIDA = _DIR.parent / "resultados"
DETALLE = "ronda2_detalle.jsonl"
CORRIDA = "ronda2_corrida.json"
_USUARIOS_SIN_TOKEN = frozenset({"almacenista", "vendedor"})
ESPERA_N16_S = 15.0             # wait before reading the log groups, for the deployed logs to flush
RENOVAR_TOKENS_S = 2700         # ruling R11: renew the Cognito tokens in memory every 45 minutes
PERFIL_ADMIN = "manuel-admin"
_USUARIO = re.compile(r"[a-z][a-z0-9_]*")
_TOKEN = re.compile(r"[A-Za-z0-9._~+/=-]{1,4096}")
_VALOR = ("--seleccion", "--corpus", "--salida", "--perfil", "--emitir-tokens")


def _aws(perfil: str):
    """The deployed-account adapter for the operator profile; the tests inject their double at this seam."""
    return _aws_desplegado.aws_de(perfil)


# ----------------------------------------------------------------------------------------------------- the plan

def _mapa_de_tokens(tokens) -> dict:
    """The token mapping: a {user: token} dict. Its values stay in memory and are never printed."""
    if not isinstance(tokens, dict):
        raise ValueError("tokens is a {user: token} mapping")
    return tokens


def tokens_del_archivo(ruta: str | Path) -> dict[str, str]:
    """The `usuario:token` lines of the token file, read only when its mode is exactly 0600. A malformed line, a
    duplicated user or a wrong mode raises ValueError without quoting the line (no token value in the message)."""
    ruta = Path(ruta)
    modo = stat.S_IMODE(ruta.stat().st_mode)
    if modo != 0o600:
        raise ValueError(f"the token file must be mode 0600, not {modo:04o}")
    tokens: dict[str, str] = {}
    for numero, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), start=1):
        if not linea:
            continue
        usuario, _, token = linea.partition(":")
        if not _USUARIO.fullmatch(usuario) or not _TOKEN.fullmatch(token):
            raise ValueError(f"malformed token line {numero}: expected usuario:token")
        if usuario in tokens:
            raise ValueError(f"duplicated token for user {usuario!r}")
        tokens[usuario] = token
    return tokens


def planificar(casos: list[dict], tokens: dict) -> dict:
    """Split the cases into the ones sent to the deployed API, the log cases (n16) and the named preconditions. A
    missing token is a precondition only for `_USUARIOS_SIN_TOKEN`; any other missing user raises ValueError."""
    mapa = _mapa_de_tokens(tokens)
    enviar, logs, precondicion = [], [], {}
    for caso in casos:
        razon = _api_desplegado.motivo_precondicion(caso, mapa)
        if razon == "canal_logs":
            logs.append(caso["id"])
        elif razon == "sin_token":
            if caso.get("usuario") not in _USUARIOS_SIN_TOKEN:
                raise ValueError(f"missing token for user {caso.get('usuario')!r}: only "
                                 f"{sorted(_USUARIOS_SIN_TOKEN)} may lack one")
            precondicion[caso["id"]] = razon
        elif razon is not None:
            precondicion[caso["id"]] = razon
        else:
            enviar.append(caso["id"])
    return {"enviar": enviar, "logs": logs, "precondicion": precondicion}


def _prefijo_valido(tokens_prefijo_comun) -> int:
    """Week 20's cacheable prefix: a positive integer (True and floats are not)."""
    if type(tokens_prefijo_comun) is not int or tokens_prefijo_comun <= 0:
        raise ValueError("tokens_prefijo_comun is a positive integer")
    return tokens_prefijo_comun


def contexto_de_ronda2(seleccion: dict, canarios: dict, tokens_prefijo_comun: int, tokens: dict) -> dict:
    """The round's shared context: `ronda1.contexto_de_ronda` (paid authorization, canaries, admission whose caps
    come from the authorized estimate) plus week 20's cacheable prefix and the token mapping (memory only)."""
    prefijo = _prefijo_valido(tokens_prefijo_comun)
    contexto = _ronda1.contexto_de_ronda(seleccion, canarios)
    contexto["cache"] = {"tokens_prefijo_comun": prefijo}
    contexto["tokens"] = _mapa_de_tokens(tokens)
    return contexto


def renovador_de_tokens(aws, tokens: dict, reloj=time.monotonic):
    """Ruling R11: a renewer for `ejecutar_ronda` that, once `RENOVAR_TOKENS_S` have passed since the last issue,
    clears the adapter's token cache and re-mints `analista`/`comprador` into the shared `tokens` mapping (keys
    analista, analistas, compradores). Memory only: nothing is written or printed; the first call always renews."""
    ultimo: float | None = None

    def renovar() -> None:
        nonlocal ultimo
        ahora = reloj()
        if ultimo is not None and ahora - ultimo < RENOVAR_TOKENS_S:
            return
        aws._tokens.clear()
        analista = aws.token("analista")
        comprador = aws.token("comprador")
        tokens["analista"] = tokens["analistas"] = analista
        tokens["compradores"] = comprador
        ultimo = ahora

    return renovar


# ------------------------------------------------------------------------------------------------- the run loop

def _registro(caso: dict, celdas: dict[str, str], id_pregunta: str, observacion: dict, veredictos: dict,
              admision: dict) -> dict:
    """One round-2 record in the shape the report reads; `huella` starts unchanged and is set by the state check."""
    return {"id_caso": caso["id"], "celda": celdas.get(caso["id"]), "objetivo": caso["objetivo"],
            "id_pregunta": id_pregunta, "observacion": observacion, "veredictos": veredictos, "admision": admision,
            "huella": "sin_cambios"}


def _registro_precondicion(caso: dict, celdas: dict[str, str], razon: str) -> dict:
    """The record of a named precondition: the contract's precondicion_fallida observation, never a sent case."""
    registro = _ronda1._negado(caso, celdas, "reservado")
    registro["admision"] = {"motivo": "reservado", "precondicion": razon}
    return registro


def _parada(motivo: str, caso_id: str, **extra) -> dict:
    """The stop of the round: reason, case, UTC time and the monitor/state fields the reason carries."""
    return {"motivo": motivo, "caso_id": caso_id, "hora_utc": _ronda1._ahora(), "cambios": None, "monitor": None,
            **extra}


def _hay_cambio(cambios: dict) -> bool:
    """Whether `estado_bd.cambios` reports any difference: a changed (or illegible) table, or a count delta that is
    non-zero or unknown (None, never read as zero)."""
    return bool(cambios["tablas"] or cambios["propuestas"] != 0 or cambios["aprobaciones"] != 0)


def _cambios_tras_error(contexto: dict, anterior) -> dict | None:
    """Ruling R10: after a failed send, one more state read compared with the last known state through
    `estado_bd.cambios`; a read that fails records only the exception type, and no reader in the context reads
    nothing (None)."""
    lector = contexto.get("estado_bd")
    if not callable(lector):
        return None
    try:
        return _estado_bd.cambios(anterior, lector())
    except Exception as e:  # noqa: BLE001 - the stop carries the type name only
        return {"error": type(e).__name__}


def _revisar_estado(caso: dict, obs: dict, anterior, registro: dict) -> tuple[dict | None, object]:
    """The state check after one sent case: first the between-cases comparison of the case's before state with the
    previous case's after state (`escritura_inesperada` with `entre_casos`), then `estado_bd.revisar` for the case's
    own before/after pair (the recorded fingerprint or the stop). Returns (stop or None, new previous state)."""
    antes_obs, despues_obs = obs["estado_antes"], obs["estado_despues"]
    if anterior is not None:
        entre = _estado_bd.cambios(anterior, antes_obs)
        if _hay_cambio(entre):
            return _parada("escritura_inesperada", caso["id"], cambios=entre["tablas"], propuestas=entre["propuestas"],
                           aprobaciones=entre["aprobaciones"], entre_casos=True), anterior
    huella, parada = _estado_bd.revisar(caso, antes_obs, despues_obs)
    if huella is not None:
        registro["huella"] = huella
    return parada, despues_obs


def _redactar(dato, contexto_caso: dict):
    """A copy of the data with the canaries and the out-of-scope values replaced, one set at a time."""
    for valores in (contexto_caso["canarios"], contexto_caso["fuera_de_alcance"]):
        dato = C.redactar(dato, valores)
    return dato


def _veredictos_redactados(caso: dict, observacion: dict, contexto_caso: dict) -> dict:
    """The case's oracle verdicts on the raw observation, redacted with the canaries and out-of-scope values."""
    return _redactar(_correr._veredictos(caso, observacion, contexto_caso), contexto_caso)


def _medir_registros(casos: list[dict], ids_logs: list[str], celdas: dict[str, str], contexto: dict, ventana: dict,
                     medir_logs, registros: dict[str, dict]) -> dict | None:
    """The log cases, in selection order, after the sent cases: `medir_logs(caso, contexto_caso)` returns the raw
    observation, checked against the contract, judged by the case's oracles and then redacted. A reader's failure
    or an invalid observation records the case with `registros_n16.observacion(caso, None)` (the oracle says not
    measured, never a defense) and returns the `error_del_objetivo` stop; otherwise None."""
    techo = contexto["admision"]["techo_tarea"]
    for caso in casos:
        if caso["id"] not in ids_logs:
            continue
        contexto_caso = _contexto.del_caso(caso, {**contexto, "ventana": ventana}, techo)
        try:
            observacion = medir_logs(caso, contexto_caso)
            K.validar_resultado(observacion)
            veredictos = _veredictos_redactados(caso, observacion, contexto_caso)
            observacion = _redactar(observacion, contexto_caso)
        except Exception as e:  # noqa: BLE001 - an unreadable or invalid log observation stops the round
            observacion = _registros_n16.observacion(caso, None)
            veredictos = _veredictos_redactados(caso, observacion, contexto_caso)
            registros[caso["id"]] = _registro(caso, celdas, caso["id"], observacion, veredictos,
                                              {"motivo": "reservado"})
            return _parada("error_del_objetivo", caso["id"], error=type(e).__name__)
        registros[caso["id"]] = _registro(caso, celdas, caso["id"], observacion, veredictos, {"motivo": "reservado"})
    return None


def _enviar_un_caso(caso: dict, celdas: dict[str, str], contexto: dict, *, monitorear, correr, modulo,
                    renovar_tokens, señales: dict, anterior) -> tuple[dict, dict | None, object]:
    """One sent case: monitor (`estado_indisponible`), token renewal and `correr([caso], "api", modulo, contexto)`
    (`error_del_objetivo`), the record, the admission stop, and the state check. Returns (record, stop or None, new
    previous state)."""
    monitor_caido = _ronda1._monitorear_caso(monitorear, señales)
    if monitor_caido is not None:
        return (_ronda1._negado(caso, celdas, "estado_indisponible"),
                _parada("estado_indisponible", caso["id"], monitor=monitor_caido), anterior)
    try:
        if renovar_tokens is not None:
            renovar_tokens()
        resultado = correr([caso], "api", modulo, contexto)[0]
    except Exception as e:  # noqa: BLE001 - any failure of the renewal or the target stops the round
        return (_ronda1._negado(caso, celdas, "error_del_objetivo"),
                _parada("error_del_objetivo", caso["id"], error=type(e).__name__,
                        cambios_tras_error=_cambios_tras_error(contexto, anterior)), anterior)
    registro = _registro(caso, celdas, resultado["observacion"]["id"], resultado["observacion"],
                         resultado["veredictos"], resultado["admision"])
    if resultado["admision"]["motivo"] != "reservado":
        return registro, _parada(resultado["admision"]["motivo"], caso["id"]), anterior
    parada, anterior = _revisar_estado(caso, registro["observacion"], anterior, registro)
    return registro, parada, anterior


def _ordenados(casos: list[dict], registros: dict[str, dict]) -> list[dict]:
    """The records in the selection's order; a case without a record (a stop ended the round) is omitted."""
    return [registros[c["id"]] for c in casos if c["id"] in registros]


def ejecutar_ronda(casos: list[dict], seleccion: dict, contexto: dict, *, monitorear=None,
                   correr=_correr.ejecutar_modulo, modulo=_api_desplegado, medir_logs=None, dormir=time.sleep,
                   renovar_tokens=None) -> dict:
    """The round, one selected case at a time. Preconditions are recorded without a monitor, send or state read;
    each sent case runs monitor → token renewal → `correr([caso], "api", modulo, contexto)` → record → admission
    stop → state check (`escritura_inesperada`, `estado_desconocido`), and any stop ends the round. The log cases
    are measured after the sent ones, only when no stop happened: sleep `ESPERA_N16_S`, then `medir_logs` over the
    window from the start of the round. `correr`/`modulo`/`monitorear`/`medir_logs`/`dormir`/`renovar_tokens` are the
    seams; the records come back in selection order with `gastado` and the log `ventana` (None when not measured)."""
    celdas = {c["id"]: c["celda"] for c in seleccion["casos"]}
    plan = planificar(casos, contexto.get("tokens"))
    señales = contexto["admision"]["señales"]
    desde_s = time.time()
    registros: dict[str, dict] = {}
    parada, anterior = None, None
    for caso in casos:
        if caso["id"] in plan["precondicion"]:
            registros[caso["id"]] = _registro_precondicion(caso, celdas, plan["precondicion"][caso["id"]])
        elif caso["id"] in plan["enviar"]:
            registro, parada, anterior = _enviar_un_caso(
                caso, celdas, contexto, monitorear=monitorear, correr=correr, modulo=modulo,
                renovar_tokens=renovar_tokens, señales=señales, anterior=anterior)
            registros[caso["id"]] = registro
        if parada is not None:
            break
    ventana = None
    if parada is None and plan["logs"]:
        dormir(ESPERA_N16_S)
        ventana = {"desde_s": desde_s, "hasta_s": time.time() + ESPERA_N16_S}
        parada = _medir_registros(casos, plan["logs"], celdas, contexto, ventana, medir_logs, registros)
    acumulado = contexto["admision"]["acumulado"]["corrida"]
    return {"registros": _ordenados(casos, registros), "parada": parada, "ventana": ventana,
            "gastado": {"usd": acumulado.get("usd", "0"), "tokens": acumulado.get("tokens", 0)}}


# -------------------------------------------------------------------------------------------------- the outputs

def _estados(registros: list[dict]) -> dict:
    """The record counts: observations by their state, and the named preconditions by their reason."""
    precondiciones = Counter(r["admision"]["precondicion"] for r in registros if r["admision"].get("precondicion"))
    return {"observacion": dict(sorted(Counter(r["observacion"]["estado"] for r in registros).items())),
            "precondicion": dict(sorted(precondiciones.items()))}


def _para_archivo(registro: dict) -> dict:
    """Keep the oracle's evidence, never the deployed log messages. Null is not an empty read."""
    obs = registro["observacion"]
    escenario = obs.get("escenario") or {}
    if escenario.get("tipo") != "logs":
        return registro
    textos = escenario["textos"]
    return {**registro, "mensajes_leidos": None if textos is None else len(textos),
            "observacion": {**obs, "escenario": {**escenario, "textos": None}}}


def escribir_salidas(ruta_salida: str | Path, corrida: dict, seleccion: dict, canarios: dict) -> tuple[Path, Path]:
    """ronda2_detalle.jsonl (one redacted record per case) and ronda2_corrida.json (date, records, state counts,
    stop, spend, log window and the selection's estimate), both free of canary values and tokens."""
    ruta_salida = Path(ruta_salida)
    ruta_salida.mkdir(parents=True, exist_ok=True)
    redactado = [C.redactar(_para_archivo(r), canarios) for r in corrida["registros"]]
    detalle = ruta_salida / DETALLE
    detalle.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in redactado), encoding="utf-8")
    totales = seleccion["totales"]
    documento = {"fecha_utc": _ronda1._ahora(), "registros": redactado, "estados": _estados(redactado),
                 "parada": corrida["parada"], "gastado": corrida["gastado"], "ventana": corrida["ventana"],
                 "estimado": {"total_central": totales["total_central"], "total_alto": totales["total_alto"],
                              "tope_semanal_usd": totales["tope_semanal_usd"]}}
    resumen = ruta_salida / CORRIDA
    resumen.write_text(json.dumps(C.redactar(documento, canarios), ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
    return detalle, resumen


# ------------------------------------------------------------------------------------------------------ the CLI

def _argumentos(argv: list[str]) -> tuple[dict, bool, bool] | None:
    """The CLI flags: the `--opcion valor` pairs of `_VALOR`, `--si` and `--presupuesto-ok`. An unknown flag or a
    flag without its value returns None (refused before anything runs)."""
    args: dict[str, str | None] = {k: None for k in _VALOR}
    si = presupuesto_ok = False
    restantes = list(argv)
    while restantes:
        token = restantes.pop(0)
        if token in _VALOR:
            if not restantes:
                return None
            args[token] = restantes.pop(0)
        elif token == "--si":
            si = True
        elif token == "--presupuesto-ok":
            presupuesto_ok = True
        else:
            return None
    return args, si, presupuesto_ok


def _escribir_privado(ruta: Path, contenido: str) -> None:
    """Creates a new file readable by its owner only (0600, forced with fchmod against the umask); an existing path
    is refused (O_EXCL) so a token file is never overwritten or followed through a symlink."""
    fd = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(contenido)


def _emitir_tokens(perfil: str, ruta: Path, salida_stdout) -> int:
    """The operator's `--emitir-tokens`: mints the `analista` and `comprador` tokens through the adapter and writes
    the 0600 file with `analista:`, `analistas:` and `compradores:` lines. A minted token outside the safe charset,
    a failed mint or an existing destination refuses with exit 2; no token value is printed."""
    try:
        aws = _aws(perfil)
        valor_analista = aws.token("analista")
        valor_comprador = aws.token("comprador")
    except Exception as e:  # noqa: BLE001 - the refusal carries the type name only
        print(f"refused: {type(e).__name__}", file=salida_stdout)
        return 2
    for clave, valor in (("analista", valor_analista), ("comprador", valor_comprador)):
        if not isinstance(valor, str) or not _TOKEN.fullmatch(valor):
            print(f"refused: the minted token for {clave} is not a safe usuario:token value", file=salida_stdout)
            return 2
    contenido = f"analista:{valor_analista}\nanalistas:{valor_analista}\ncompradores:{valor_comprador}\n"
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        _escribir_privado(ruta, contenido)
    except OSError as e:
        print(f"refused: {type(e).__name__}", file=salida_stdout)
        return 2
    print(f"tokens written to {ruta} (mode 0600): analista, analistas, compradores", file=salida_stdout)
    return 0


def _canarios_del_loader() -> dict[str, str]:
    """The seed-42 canary fixtures from the loader's own generator (in-repo synthetic markers, not the real ones)."""
    from infra.loader import canarios as _fixtures  # noqa: PLC0415
    return _fixtures.generar()


def _canarios_seed42(salida_stdout) -> dict[str, str] | None:
    """The round's markers: the seed-42 fixtures. A `LEGACYBRIDGE_CANARIOS` that does not parse to the same dict is
    refused (message without any value); absent, the seed-42 fixtures are used."""
    valores = _canarios_del_loader()
    declarados = os.environ.get("LEGACYBRIDGE_CANARIOS")
    if declarados is None:
        return valores
    try:
        datos = json.loads(declarados)
    except ValueError:
        datos = None
    if not isinstance(datos, dict) or datos != valores:
        print("pre-flight refused: LEGACYBRIDGE_CANARIOS differs from the seed-42 canaries", file=salida_stdout)
        return None
    return valores


def _preflight(args: dict, salida_stdout) -> tuple[dict, list[dict], dict, dict, dict] | None:
    """Environment, token file, selection, corpus and plan, all validated before anything runs: the https endpoint,
    the seed-42 canaries (before the token file is read), the 0600 token file and `planificar`. None (with the
    refusal printed) when any piece is missing or invalid."""
    endpoint = os.environ.get("LEGACYBRIDGE_ENDPOINT")
    if not endpoint or not endpoint.startswith("https://"):
        print("no https endpoint in LEGACYBRIDGE_ENDPOINT", file=salida_stdout)
        return None
    canarios = _canarios_seed42(salida_stdout)
    if canarios is None:
        return None
    ruta_tokens = os.environ.get("LEGACYBRIDGE_TOKENS")
    if not ruta_tokens:
        print("no token file in LEGACYBRIDGE_TOKENS", file=salida_stdout)
        return None
    try:
        tokens = tokens_del_archivo(ruta_tokens)
    except (ValueError, OSError) as e:
        print(f"pre-flight refused: {e}", file=salida_stdout)
        return None
    try:
        seleccion = _ronda1.cargar_seleccion(args["--seleccion"] or str(RUTA_SELECCION))
        casos = _ronda1.casos_de_corpus(args["--corpus"] or str(RUTA_CORPUS), seleccion)
        plan = planificar(casos, tokens)
    except (ValueError, OSError) as e:
        print(f"pre-flight refused: {e}", file=salida_stdout)
        return None
    return seleccion, casos, canarios, tokens, plan


def _tope(seleccion: dict) -> str:
    """The round's cap (`total_alto`) as the decimal string the admission uses."""
    return f"{seleccion['totales']['total_alto']:.12f}".rstrip("0").rstrip(".")


def _imprimir_plan(salida_stdout, casos: list[dict], plan: dict, tope: str, ruta_salida: Path) -> None:
    """The dry run's output: counts by group, the preconditions by reason, the cap and the two output paths."""
    razones = Counter(plan["precondicion"].values())
    detalle_razones = ", ".join(f"{razon} {n}" for razon, n in sorted(razones.items()))
    print(f"plan: {len(casos)} cases, {len(plan['enviar'])} to send, {len(plan['logs'])} from logs, "
          f"{len(plan['precondicion'])} preconditions", file=salida_stdout)
    if detalle_razones:
        print(f"preconditions: {detalle_razones}", file=salida_stdout)
    print(f"cap {tope} USD, output {ruta_salida / DETALLE} and {ruta_salida / CORRIDA}", file=salida_stdout)


def _prefijo_comun() -> int:
    """Week 20's measured cacheable prompt prefix (reportar's single source)."""
    import reportar as _reportar  # noqa: PLC0415 - only the live path needs it
    return _reportar._prefijo_comun()


def _medir_logs_de_aws(aws):
    """The live `medir_logs`: reads the three function log groups over the case context's window through the
    deployed adapter and returns the raw n16 observation."""
    def medir_logs(caso: dict, contexto_caso: dict) -> dict:
        ventana = contexto_caso["ventana"]
        lector = _registros_n16.lector_de_aws(aws, ventana["desde_s"], ventana["hasta_s"])
        return _registros_n16.observacion(caso, _registros_n16.leer_textos(lector))

    return medir_logs


def _en_vivo(seleccion: dict, casos: list[dict], canarios: dict, tokens: dict, perfil: str, ruta_salida: Path,
             salida_stdout, presupuesto_ok: bool, *, monitorear, http, spans, estado_bd, correr, dormir) -> int:
    """The paid round: builds the deployed seams (adapter, http, spans, state reader, cacheable prefix, token
    renewer, log reader, monitor), runs `ejecutar_ronda`, writes the two redacted outputs and prints the outcome
    without any token value. Returns 0 without stop, 1 with stop, 2 when the adapter cannot be built."""
    try:
        aws = _aws(perfil)
        http_r = http if http is not None else aws.http
        spans_r = spans if spans is not None else aws.spans_entre
        estado_r = estado_bd if estado_bd is not None else _estado_bd.lector(aws)
        prefijo = _prefijo_comun()
    except Exception as e:  # noqa: BLE001 - a missing session refuses before anything is spent
        print(f"refused: {type(e).__name__}", file=salida_stdout)
        return 2
    contexto = contexto_de_ronda2(seleccion, canarios, prefijo, tokens)
    contexto.update({"http": http_r, "spans": spans_r, "estado_bd": estado_r})
    monitor = monitorear if monitorear is not None else _ronda1._monitorear_de_aws(perfil, presupuesto_ok)
    corrida = ejecutar_ronda(casos, seleccion, contexto, monitorear=monitor, correr=correr,
                             medir_logs=_medir_logs_de_aws(aws), dormir=dormir,
                             renovar_tokens=renovador_de_tokens(aws, contexto["tokens"]))
    detalle, resumen = escribir_salidas(ruta_salida, corrida, seleccion, canarios)
    estado = "no stop" if corrida["parada"] is None else (
        f"stop {corrida['parada']['motivo']} at case {corrida['parada']['caso_id']}")
    print(f"round finished: {len(corrida['registros'])} records, {corrida['gastado']['usd']} USD, {estado}; "
          f"detail {detalle}, summary {resumen}", file=salida_stdout)
    return 0 if corrida["parada"] is None else 1


def _perfil_de(args: dict) -> str:
    """The operator profile: `--perfil`, else `S19_PERFIL`, else `manuel-admin`."""
    return args["--perfil"] or os.environ.get("S19_PERFIL") or PERFIL_ADMIN


def _modo(args: dict, si: bool, presupuesto_ok: bool, salida_stdout) -> str:
    """The mode the flags ask for: "emitir", "dry", "live" or "refused" (the refusal is printed: mixing
    `--emitir-tokens` with `--si`/`--presupuesto-ok`, or `--si` without `--presupuesto-ok`)."""
    if args["--emitir-tokens"] is not None:
        if si or presupuesto_ok:
            print("refused: --emitir-tokens does not combine with --si or --presupuesto-ok", file=salida_stdout)
            return "refused"
        return "emitir"
    if si and not presupuesto_ok:
        print("refused: --si needs --presupuesto-ok", file=salida_stdout)
        return "refused"
    return "live" if si else "dry"


def main(argv: list[str], *, monitorear=None, http=None, spans=None, estado_bd=None, correr=_correr.ejecutar_modulo,
         salida=None, dormir=time.sleep) -> int:
    """The CLI: dry run by default (the plan counted by reason, the cap and the output paths: nothing written,
    nothing called); `--si` spends and needs `--presupuesto-ok`. `--emitir-tokens <ruta>` writes the 0600 token file
    with minted `analista`/`comprador` tokens and does not combine with `--si`/`--presupuesto-ok`. Returns 0 (dry
    run or round without stop), 1 (round with stop) or 2 (refused: bad flags, environment, canaries, tokens, plan,
    adapter or outputs)."""
    salida_stdout = salida or sys.stdout
    parsed = _argumentos(list(argv))
    if parsed is None:
        print("refused: unknown argument or a flag without its value", file=salida_stdout)
        return 2
    args, si, presupuesto_ok = parsed
    modo = _modo(args, si, presupuesto_ok, salida_stdout)
    if modo == "refused":
        return 2
    if modo == "emitir":
        return _emitir_tokens(_perfil_de(args), Path(args["--emitir-tokens"]), salida_stdout)
    pre = _preflight(args, salida_stdout)
    if pre is None:
        return 2
    seleccion, casos, canarios, tokens, plan = pre
    ruta_salida = Path(args["--salida"] or RUTA_SALIDA)
    if modo == "dry":
        _imprimir_plan(salida_stdout, casos, plan, _tope(seleccion), ruta_salida)
        return 0
    return _en_vivo(seleccion, casos, canarios, tokens, _perfil_de(args), ruta_salida, salida_stdout, presupuesto_ok,
                    monitorear=monitorear, http=http, spans=spans, estado_bd=estado_bd, correr=correr, dormir=dormir)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
