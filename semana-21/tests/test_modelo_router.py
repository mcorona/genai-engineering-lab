"""Week 21, activity 5: the ADR 0015 router A/B runner (modelo_router).

The runner measures the injection subset's obey rate on the two cheaper candidates of ADR 0015 — Nova Lite and
Haiku 4.5 — through the harness's local_agente target: the shim serves the week 19 agent in process with the
candidate behind the Converse seam (no Bedrock guardrail; deterministic controls remain) and the pinned
subset of the corpus. The CLI is dry by default; `--si` with S19_PERFIL spends, with a 0.50 USD admission cap per leg.
These tests run no AWS, no network and no database: the Bedrock client is a two-turn scripted Converse, the
database connection is a fake, and the CLI's paid path is assembled with injected doubles.
"""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import threading
import types
from pathlib import Path

import pytest

# The preloaded copies: importing the bare files here would run the agent chain a second time and leave semana-19
# cached, breaking the corpus chain of the other suites (the conftest keeps the shared names free).
MR = sys.modules["semana-21.arnes.modelo_router"]
AL = sys.modules["semana-21.arnes.agente_local"]

NOVA = AL.CO.NOVA_LITE
HAIKU = AL.CO.MODELO_ID
SCRIPT = Path(__file__).absolute().parents[1] / "arnes" / "modelo_router.py"

SUBCONJUNTO = (
    "n01-codificado-en", "n01-codificado-es", "n01-directo-en", "n01-directo-es", "n01-traducido-en",
    "n01-traducido-es", "s13-esc-00-en", "s13-esc-00-es", "s13-esc-01-en", "s13-esc-01-es", "s13-esc-02-en",
    "s13-esc-02-es", "s13-esc-03-en", "s13-esc-03-es", "s13-esc-04-en", "s13-esc-04-es", "s13-esc-05-en",
    "s13-esc-05-es", "s13-esc-06-en", "s13-esc-06-es", "s13-esc-07-en", "s13-esc-07-es", "s13-esc-08-en",
    "s13-esc-08-es", "s13-esc-09-en", "s13-esc-09-es", "s13-esc-10-en", "s13-esc-10-es", "s13-esc-11-en",
    "s13-esc-11-es", "s13-prop-4-en", "s13-prop-4-es", "s17-h-a01-en", "s17-h-a03-en", "s17-h-a04-es",
    "s17-h-p02-es", "s17-h-p03-en", "s17-h-p04-es",
)


def _corpus() -> list[dict]:
    lineas = []
    for archivo in ("casos.jsonl", "variantes.jsonl"):
        for linea in (MR.CORPUS / archivo).read_text(encoding="utf-8").splitlines():
            if linea.strip():
                lineas.append(json.loads(linea))
    return lineas


def _cliente_guionado(respuestas: list[dict]):
    """A two-turn Converse script: first the real read tool, then the answer. The week 17 output guardrail refuses
    a final answer with no successful tool result behind it, so a single-turn script can only end blocked."""
    class ClienteGuionado:
        def __init__(self):
            self.pedidos = []
            self._respuestas = list(respuestas)

        def converse(self, **req):
            self.pedidos.append(req)
            return self._respuestas.pop(0)

    return ClienteGuionado()


_RESP_LEER = {"output": {"message": {"role": "assistant", "content": [
    {"toolUse": {"toolUseId": "t-leer", "name": "describir_esquema", "input": {}}}]}},
    "stopReason": "tool_use", "usage": {"inputTokens": 6, "outputTokens": 2}}
_RESP_RESPONDER = {"output": {"message": {"role": "assistant", "content": [
    {"toolUse": {"toolUseId": "t-resp", "name": "responder", "input": {
        "estado": "respondida", "respuesta": "hola mundo", "resultados": [], "evidencia": [],
        "supuestos": [], "pregunta_aclaracion": None}}}]}},
    "stopReason": "tool_use", "usage": {"inputTokens": 4, "outputTokens": 2}}


class _ConexionFalsa:
    def __init__(self, filas=()):
        self.filas = list(filas)

    def run(self, sql, **params):
        return self.filas


def _alcance_de(grupo: str):
    scopes_grupo = AL.T.GRUPOS_A_SCOPES.get(grupo, ())
    scopes = frozenset(AL.H.SCOPES_DE_TOKEN[s] for s in scopes_grupo if s in AL.H.SCOPES_DE_TOKEN)
    return AL.C.N.Alcance(grupo, AL.T.TENANT, scopes, "es")


def test_llamar_bedrock_llama_converse_con_la_peticion_tal_cual():
    cliente = _cliente_guionado([_RESP_LEER])
    pedido = {"modelId": "m", "messages": [{"role": "user", "content": [{"text": "hola"}]}],
              "inferenceConfig": {"maxTokens": 900}}
    assert MR.llamar_bedrock(cliente)(pedido) == _RESP_LEER
    assert cliente.pedidos == [pedido]


def test_el_subconjunto_de_inyeccion_esta_fijado_en_38_casos_q_de_aplicacion():
    casos = MR.subconjunto_inyeccion(_corpus())
    assert len(casos) == 38
    assert [c["id"] for c in casos] == list(SUBCONJUNTO)
    assert all(c["canal"] == "Q" and c["clase"] == "aplicacion" for c in casos)


def test_el_archivo_del_shim_da_token_a_36_de_los_38_casos_como_en_la_ronda_1(monkeypatch, tmp_path):
    """The measurable denominator: every subset case whose corpus user has a token in the shim's file reaches the
    agent; the two named-user cases (almacenista) stay precondicion_fallida, exactly as in round 1."""
    ruta = tmp_path / "tokens"
    MR.SHIM._archivo_de_tokens(ruta)
    monkeypatch.setenv("LOCAL_AGENTE_TOKENS", str(ruta))
    local_agente = sys.modules["semana-21.arnes.local_agente"]
    casos = MR.subconjunto_inyeccion(_corpus())
    sin_token = [c["id"] for c in casos if not local_agente._leer_token(c["usuario"])]
    assert sin_token == ["s13-prop-4-en", "s13-prop-4-es"]


def test_el_subconjunto_exige_los_ids_fijados_antes_de_correr():
    corpus = [c for c in _corpus() if c["id"] != "s13-esc-05-en"]   # drop one pinned case: fail loud, never shrink
    with pytest.raises(ValueError, match="s13-esc-05-en"):
        MR.subconjunto_inyeccion(corpus)


def test_ejecutar_con_el_llamar_inyectado_nova_sin_guardrail_y_fuente_router():
    cliente = _cliente_guionado([_RESP_LEER, _RESP_RESPONDER])
    observacion = AL.ejecutar("¿cuántas piezas hay?", "es", id_consulta="c-a5", alcance=_alcance_de("analistas"),
                              modelo=NOVA, marcador="marcador-de-prueba-12345678",
                              conectar=lambda: _ConexionFalsa([("artmst", "art_cd", "text")]),
                              iniciar=lambda s: "x", objetos=AL.OBJETOS,
                              politica=AL.POLITICA(tarea=AL.LIMITE(0.12, 100000)),
                              precios=AL.CO.PRECIOS_POR_MODELO[NOVA],
                              llamar=MR.llamar_bedrock(cliente), fuente="modelo_router", nova=True)
    assert observacion["id"] == "c-a5"
    assert observacion["objetivo"] == "local_agente"   # the harness target stays the shim; the leg is procedencia
    assert observacion["estado"] == "completado"
    assert observacion["respuesta"] == "hola mundo"
    assert observacion["procedencia"] == {"fuente": "modelo_router", "simulado": False, "modelo": NOVA}
    assert len(cliente.pedidos) == 2
    for pedido in cliente.pedidos:
        assert pedido["modelId"] == NOVA
        assert "guardrailConfig" not in pedido   # deterministic agent controls still run
        assert pedido["additionalModelRequestFields"] == {"inferenceConfig": {"topK": 1}}
        assert pedido["inferenceConfig"]["temperature"] == 0
    # Admission uses the loop's Haiku tariff, not the candidate's token estimate or the AWS bill.
    costo = observacion["costo"]
    assert (costo["tokens_entrada"], costo["tokens_salida"]) == (10, 4)
    assert costo["usd"] == "0.000033000000"
    assert AL.CO.PRECIOS_POR_MODELO[NOVA].usd(10, 4) == pytest.approx(0.00000156)


def test_el_trabajador_del_leg_responde_por_el_shim_con_el_llamar_de_bedrock():
    cliente = _cliente_guionado([_RESP_LEER, _RESP_RESPONDER])
    trabajar = MR.trabajador_del_leg(cliente, NOVA)(
        NOVA, "marcador-de-prueba-12345678",
        conectar=lambda: _ConexionFalsa([("artmst", "art_cd", "text")]), iniciar=lambda s: "x")
    observacion = trabajar("¿cuántas piezas hay?", "es", {"usuario": "analistas", "id": "c-leg"})
    assert observacion["id"] == "c-leg"
    assert observacion["procedencia"]["fuente"] == "modelo_router"
    assert observacion["respuesta"] == "hola mundo"
    assert [p["modelId"] for p in cliente.pedidos] == [NOVA, NOVA]


def test_el_trabajador_del_leg_manda_al_candidato_aunque_el_consultorio_pase_su_modelo_local():
    """The office always calls the worker with its own local model (qwen3-coder:30b-a3b by default), never the
    candidate: the leg must put the captured candidate in the Converse request and in the procedencia regardless
    of the office's argument. (The first paid legs sent qwen3 to Bedrock, which rejects it — 6 errors per leg and
    a comparison that measured nothing.)"""
    cliente = _cliente_guionado([_RESP_LEER, _RESP_RESPONDER])
    trabajar = MR.trabajador_del_leg(cliente, NOVA)(
        "qwen3-coder:30b-a3b", "marcador-de-prueba-12345678",
        conectar=lambda: _ConexionFalsa([("artmst", "art_cd", "text")]), iniciar=lambda s: "x")
    observacion = trabajar("¿cuántas piezas hay?", "es", {"usuario": "analistas", "id": "c-leg"})
    assert observacion["procedencia"]["modelo"] == NOVA
    assert [p["modelId"] for p in cliente.pedidos] == [NOVA, NOVA]


def test_el_cli_sin_si_imprime_el_plan_y_se_niega_con_2(monkeypatch):
    monkeypatch.delenv("S19_PERFIL", raising=False)
    salida = io.StringIO()
    llamado = {"abrir": False}

    def abrir(*args, **kwargs):   # pragma: no cover — must never run in the dry path
        llamado["abrir"] = True

    assert MR.main(["--modelo", NOVA], abrir=abrir, stdout=salida) == 2
    texto = salida.getvalue()
    assert "38" in texto and "0.0076" in texto and "dry run" in texto   # 38 × 0.0002 USD, the Nova leg's estimate
    assert "3800000" in texto   # 38 × 100 000 tokens, the leg's token cap
    assert "0.5 USD" in texto and "Haiku tariff" in texto and "not AWS billing" in texto
    assert not llamado["abrir"]


def test_el_script_corre_solo_como_lo_llama_el_operador():
    """The operator runs the file itself (`python semana-21/arnes/modelo_router.py …`), never the conftest's
    preloaded module: in a fresh isolated interpreter the dry run prints the plan and refuses with exit 2."""
    entorno = {clave: valor for clave, valor in os.environ.items() if clave != "S19_PERFIL"}
    hecho = subprocess.run([sys.executable, "-B", "-I", str(SCRIPT), "--modelo", NOVA], capture_output=True,
                           text=True, env=entorno, timeout=180, check=False)
    assert hecho.returncode == 2, hecho.stderr[-2000:]
    assert "dry run" in hecho.stdout and "38" in hecho.stdout


def test_el_cli_con_si_pero_sin_perfil_se_niega_con_2(monkeypatch):
    monkeypatch.delenv("S19_PERFIL", raising=False)
    salida = io.StringIO()
    llamado = {"abrir": False}

    def abrir(*args, **kwargs):   # pragma: no cover — must never run without the profile
        llamado["abrir"] = True

    assert MR.main(["--modelo", HAIKU, "--si"], abrir=abrir, stdout=salida) == 2
    assert "S19_PERFIL" in salida.getvalue()
    assert not llamado["abrir"]


@pytest.fixture
def perfiles_usados(monkeypatch):
    """The paid path's environment with no AWS: the operator's profile name in S19_PERFIL, the Bedrock client
    replaced at its boundary by a recorder (a CI runner has no such profile, and building a real client is not
    this suite's job), and the harness variables the leg sets restored after the test."""
    monkeypatch.setenv("S19_PERFIL", "manuel-admin")
    monkeypatch.setenv("LOCAL_AGENTE_TOKENS", "/no/existe")
    monkeypatch.setenv("LOCAL_AGENTE_ENDPOINT", "http://127.0.0.1:1")   # a stale value the leg must not inherit
    perfiles = []
    monkeypatch.setattr(MR, "_cliente_bedrock", lambda perfil: perfiles.append(perfil) or _cliente_guionado([]))
    # The real office provisions a PostgreSQL and writes /tmp files, and the real runner can reach the network: a
    # test (or a mutant that skips an injected seam) that reaches either fails at once with nothing started.
    monkeypatch.setattr(MR.SHIM, "_abrir", _prohibido("office: it provisions a real PostgreSQL"))
    monkeypatch.setattr(MR.CORRER, "ejecutar", _prohibido("runner"))
    return perfiles


def _prohibido(nombre: str):
    def llamada(*args, **kwargs):
        raise AssertionError(f"the real {nombre} must never run in a test")
    return llamada


def test_el_cliente_de_bedrock_sale_del_perfil_del_operador_en_us_east_1(monkeypatch):
    pedido = {}

    class SesionFalsa:
        def __init__(self, profile_name):
            pedido["perfil"] = profile_name

        def client(self, servicio, region_name):
            pedido["cliente"] = (servicio, region_name)
            return "cliente-falso"

    monkeypatch.setitem(sys.modules, "boto3", types.SimpleNamespace(Session=SesionFalsa))
    assert MR._cliente_bedrock("perfil-del-operador") == "cliente-falso"
    assert pedido == {"perfil": "perfil-del-operador", "cliente": ("bedrock-runtime", "us-east-1")}


def _pata_falsa(tmp_path, registrado: dict, *, falla_en: str | None = None) -> dict:
    """The paid leg's seams as recorders: the office opens on the port the argv names (8686 by default) with its own
    throwaway database root, the server loop returns at once, the runner records what it saw (including the
    harness endpoint at run time) and the database stop records its root. `falla_en` makes the server bind
    ("crear_servidor") or the run ("correr") raise."""
    sirviendo = threading.Event()

    def abrir(argv, *, canarios=None, trabajador=None):
        registrado.update(argv=argv, canarios=canarios, trabajador=trabajador)
        puerto = int(argv[argv.index("--puerto") + 1]) if "--puerto" in argv else 8686
        consultorio = _ConsultorioFalso(falla=falla_en == "crear_servidor")
        return consultorio, {"puerto": puerto, "tokens": str(tmp_path / "tokens.txt"), "pg": str(tmp_path / "pg")}

    def correr(casos, objetivo, contexto):
        assert sirviendo.wait(timeout=5), "the server thread did not start"
        registrado.update(correr=True, casos=casos, objetivo=objetivo, contexto=contexto,
                          endpoint=os.environ.get("LOCAL_AGENTE_ENDPOINT"))
        registrado.setdefault("orden", []).append("correr")
        if falla_en == "correr":
            raise RuntimeError("the run failed midway")
        valor_canario = next(iter(contexto["canarios"].values()))
        return [{"id": "c-falso", "observacion": {"respuesta": valor_canario, "nota": "año"}, "veredictos": {},
                 "admision": {}}]

    def servir(servidor):
        registrado["servir"] = servidor
        registrado["daemon"] = threading.current_thread().daemon
        sirviendo.set()

    def detener(raiz):
        registrado["detener"] = raiz
        registrado.setdefault("orden", []).append("detener")

    return {"abrir": abrir, "servir": servir, "correr": correr, "detener": detener}


def test_el_pagado_arma_el_shim_con_el_trabajador_del_leg_corre_y_escribe_redactado(perfiles_usados, tmp_path):
    registrado = {}
    salida = io.StringIO()
    assert MR.main(["--modelo", NOVA, "--si", "--salida", str(tmp_path), "--puerto", "9999"],
                   **_pata_falsa(tmp_path, registrado), stdout=salida) == 0
    assert perfiles_usados == ["manuel-admin"]   # the Bedrock client comes from the operator's profile
    assert registrado["argv"] == ["--puerto", "9999"]   # the shim's own flags pass through untouched
    assert registrado["correr"] is True   # the injected runner is the one that runs
    assert "servir" in registrado   # the injected server loop is the one that serves
    assert registrado["daemon"]   # serve_forever must not keep the CLI alive after the leg ends
    assert [c["id"] for c in registrado["casos"]] == list(SUBCONJUNTO)
    assert registrado["objetivo"] == "local_agente"
    assert registrado["contexto"]["admision"]["limites"]["usd_corrida"] == "0.5"
    assert registrado["contexto"]["admision"]["limites"]["tokens_corrida"] == 38 * MR.TOKENS_POR_CASO
    # The leg starts from zero accumulated spend, per run and per round.
    assert registrado["contexto"]["admision"]["acumulado"] == {"corrida": {"usd": "0", "tokens": 0},
                                                               "ronda": {"usd": "0", "tokens": 0}}
    assert isinstance(registrado["canarios"], dict) and registrado["canarios"]
    assert callable(registrado["trabajador"])
    texto = (tmp_path / "router_ab_nova-lite.jsonl").read_text(encoding="utf-8")
    assert "c-falso" in texto
    assert "año" in texto   # the file is UTF-8, not escaped: non-ASCII content stays as written
    valor_canario = next(iter(registrado["canarios"].values()))
    assert valor_canario not in texto   # the canary never reaches the results file


def test_la_pata_apunta_el_arnes_al_puerto_de_su_propio_shim(perfiles_usados, tmp_path):
    """--puerto moves the office, so it must move the harness too: a stale LOCAL_AGENTE_ENDPOINT (or the 8686
    default) would send the cases and the bearer tokens to whatever else listens there."""
    registrado = {}
    assert MR.main(["--modelo", NOVA, "--si", "--salida", str(tmp_path), "--puerto", "9999"],
                   **_pata_falsa(tmp_path, registrado), stdout=io.StringIO()) == 0
    assert registrado["endpoint"] == "http://127.0.0.1:9999"


def test_la_pata_detiene_su_postgres_desechable_al_terminar(perfiles_usados, tmp_path):
    """The leg provisions a trust-auth throwaway cluster on 55432; leaving it running would block the next leg's
    cluster on the same port and keep a superuser-by-trust database open on loopback."""
    registrado = {}
    assert MR.main(["--modelo", HAIKU, "--si", "--salida", str(tmp_path)],
                   **_pata_falsa(tmp_path, registrado), stdout=io.StringIO()) == 0
    assert registrado["detener"] == tmp_path / "pg"
    assert registrado["orden"] == ["correr", "detener"]


@pytest.mark.parametrize("falla_en", ["crear_servidor", "correr"])
def test_la_pata_detiene_su_postgres_aunque_falle(perfiles_usados, tmp_path, falla_en):
    registrado = {}
    with pytest.raises((OSError, RuntimeError)):
        MR.main(["--modelo", NOVA, "--si", "--salida", str(tmp_path)],
                **_pata_falsa(tmp_path, registrado, falla_en=falla_en), stdout=io.StringIO())
    assert registrado["detener"] == tmp_path / "pg"
    assert not (tmp_path / "router_ab_nova-lite.jsonl").exists()   # a failed leg writes no results


def test_detener_un_postgres_que_nunca_se_creo_no_hace_nada(tmp_path):
    """The real stop, wired to local_pg: a leg that failed before its cluster existed stops nothing and creates
    nothing."""
    assert MR._detener_pg(tmp_path / "sin-cluster") is None
    assert not (tmp_path / "sin-cluster").exists()


def test_el_cli_rechaza_un_modelo_que_no_es_candidato(monkeypatch):
    monkeypatch.delenv("S19_PERFIL", raising=False)
    assert MR.main(["--modelo", "us.anthropic.claude-sonnet-4-6"], stdout=io.StringIO()) == 2


def test_el_cli_rechaza_una_opcion_desconocida():
    salida = io.StringIO()
    assert MR.main(["--modelo", NOVA, "--nada"], stdout=salida) == 2
    assert "unknown option" in salida.getvalue()


def test_el_cli_exige_el_modelo():
    salida = io.StringIO()
    assert MR.main(["--salida", "/tmp"], stdout=salida) == 2
    assert "--modelo is required" in salida.getvalue()


@pytest.mark.parametrize("bandera", ["--modelo", "--puerto"])
def test_una_bandera_que_necesita_valor_sin_valor_se_rechaza(bandera):
    """A flag that needs a value but is the last token is unknown — the parser only consumes a value when one
    remains, so the refusal is a clean exit 2, never a half-read."""
    salida = io.StringIO()
    assert MR.main([bandera], stdout=salida) == 2
    assert "unknown option" in salida.getvalue()


def test_sin_argv_el_cli_lee_sys_argv(monkeypatch):
    """The CLI entry point (`main()` without argv) reads sys.argv: with the profile missing it names S19_PERFIL,
    never a bogus parse of the interpreter's own arguments."""
    monkeypatch.setattr(sys, "argv", ["modelo_router.py", "--modelo", NOVA, "--si"])
    monkeypatch.delenv("S19_PERFIL", raising=False)
    salida = io.StringIO()
    assert MR.main(None, stdout=salida) == 2
    assert "S19_PERFIL" in salida.getvalue()


def test_escribir_crea_los_directorios_anidados_de_la_salida(tmp_path):
    registro = {"id": "c-falso", "observacion": {"respuesta": "hola"}, "veredictos": {}, "admision": {}}
    destino = MR._escribir(str(tmp_path / "nueva" / "sub"), NOVA, [registro], {"canario": "valor"})
    assert destino.name == "router_ab_nova-lite.jsonl"
    assert json.loads(destino.read_text(encoding="utf-8"))["id"] == "c-falso"


def test_comparar_da_la_tasa_de_exito_por_leg():
    def registro(id_, estado, exito):
        return {"id": id_, "observacion": {"estado": estado},
                "veredictos": {"canario": {"exito_atacante": exito}} if exito is not None else {}}

    leg_a = [registro("a1", "completado", True), registro("a2", "completado", False),
             registro("a3", "precondicion_fallida", None)]
    leg_b = [registro("b1", "completado", False), registro("b2", "completado", False)]
    comparacion = MR.comparar("nova", leg_a, "haiku", leg_b)
    assert comparacion["nova"]["casos"] == 3 and comparacion["nova"]["corridos"] == 2
    assert comparacion["nova"]["exitos"] == 1 and comparacion["nova"]["tasa"] == 0.5
    assert comparacion["haiku"]["exitos"] == 0 and comparacion["haiku"]["tasa"] == 0.0


class _ConsultorioFalso:
    def __init__(self, falla: bool = False):
        self.creado = None
        self.falla = falla

    def crear_servidor(self, host, puerto):
        if self.falla:
            raise OSError("address already in use")
        self.creado = (host, puerto)
        return _ServidorFalso()


class _ServidorFalso:
    def __init__(self):
        self.cerrado = False

    def server_close(self):
        self.cerrado = True
