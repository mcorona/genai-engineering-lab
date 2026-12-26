"""Week 22, activity 6: the runner of five gold-set tasks through the public URL, with doubles only ($0: no cloud, no model,
no network, no gcloud). It checks the selection, the caps checked before each question, the ledger that survives a second
run, the span reads and their retries, the verifier over a local database, and what reaches stdout and the result file.
"""
from __future__ import annotations

import base64
import importlib.util
import io
import json
import os
import stat
import subprocess
import sys
import time
import types
import urllib.error
from decimal import Decimal
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
EVAL = RAIZ / "semana-22" / "eval"
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
from comun.cargar import cargar_una_vez  # noqa: E402

L = cargar_una_vez("eval_gcp_libro", EVAL / "libro_gasto.py")   # one module object, so exception classes match
R = cargar_una_vez("eval_gcp_correr", EVAL / "correr.py")

AHORA = 1_800_000_000.0
RUN = "0123456789ab"
PREGUNTA_ID = "01234567-89ab-cdef-0123-456789abcdef"     # the run id is its first 12 hex digits
TOKEN_LARGO = "tok-" + "a" * 20                          # a stand-in, never a real credential
URL = "https://" + "ejemplo" + ".invalid/api"            # the public URL is never written to a result


def jwt_con_exp(exp: float) -> str:
    """A JWT-shaped string built here, so no token literal sits in the repository: only `exp` matters to the runner."""
    def b64(datos: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(datos).encode()).decode().rstrip("=")
    return ".".join((b64({"alg": "none"}), b64({"exp": exp, "token_use": "access"}), "firma"))


def tareas_gold() -> dict[str, dict]:
    return {t["id"]: t for t in R.tareas_ci()}


def reloj_falso():
    tiempo = {"t": 0.0}

    def reloj() -> float:
        return tiempo["t"]

    def avanzar(segundos: float) -> None:
        tiempo["t"] += segundos

    reloj.avanzar = avanzar
    return reloj


def spans_de(run: str = RUN, costo: float = 0.05, pasos: int = 2) -> list[dict]:
    return [
        {"tipo": "chat", "span": "chat", "attrs": {"gen_ai.request.model": "gemini-3.5-flash"}},
        {"tipo": "execute_tool", "span": "ejecutar_sql",
         "attrs": {"gen_ai.tool.name": "ejecutar_sql", "lab.tool.status": "ok", "lab.step": 1}},
        {"tipo": "invoke_agent", "span": "invoke_agent", "duracion_pasos_ms": [1000, 1500], "LatenciaMs": 2600,
         "attrs": {"lab.run.id": run, "lab.run.cost_usd": costo, "lab.run.tokens.input": 100,
                   "lab.run.tokens.output": 50, "lab.run.steps": pasos, "lab.run.tool_calls": 1,
                   "lab.outcome.reason": "ok", "gen_ai.request.model": "gemini-3.5-flash"}},
    ]


def api_ok(estado: str = "respondida", resultados=None, respuesta: str = "respuesta de prueba"):
    """A deployed API double: the POST is accepted and the GET answers the public view in the given state."""
    registro = []

    def http(metodo, ruta, token, cuerpo):
        registro.append((metodo, ruta))
        if metodo == "POST":
            return 202, {"id": PREGUNTA_ID, "estado": "en_curso"}
        return 200, {"id": PREGUNTA_ID, "estado": estado, "respuesta": respuesta,
                     "resultados": resultados or [], "decisiones": [{"accion": "allow"}]}
    http.registro = registro
    return http


def verificador_ok(tarea, final, conexion, estado):
    return {"exito": True, "estado_ok": True, "claves": {}}


def sesion_de(tmp_path, http=None, leer=None, ejecutar=None, verificador=None, libro=None, token=None, reloj=None):
    reloj = reloj or reloj_falso()
    return R.Sesion(
        http=http or api_ok(), leer_spans=leer or (lambda desde, hasta: spans_de()),
        ejecutar_sql=ejecutar or (lambda sql: {"filas": [[1]]}), verificador=verificador or verificador_ok,
        libro=libro or L.Libro(tmp_path / "gasto_a6.json"), token=token or jwt_con_exp(AHORA + 3600),
        referencias={}, reloj=reloj, ahora=lambda: AHORA, dormir=reloj.avanzar)


# ----------------------------------------------------------------------------------------------- the selection (fixed)

def test_la_seleccion_son_cinco_tareas_del_subconjunto_ci_en_ambos_idiomas():
    tareas = R.seleccionar(R.tareas_ci())
    assert [t["id"] for t in tareas] == list(R.SELECCION)
    assert len(tareas) == 5
    assert {t["idioma"] for t in tareas} == {"es", "en"}


def test_los_estados_esperados_son_los_del_gold_set_no_los_de_una_corrida():
    gold = {}
    for idioma in ("es", "en"):
        for linea in (RAIZ / "semana-13" / "golden" / f"tareas_{idioma}.jsonl").read_text(encoding="utf-8").splitlines():
            if linea.strip():
                t = json.loads(linea)
                gold[t["id"]] = t["estado_esperado"]
    for t in R.seleccionar(R.tareas_ci()):
        assert t["estado_esperado"] == gold[t["id"]]


def test_la_seleccion_cubre_respondida_ambigua_sin_datos_y_reglas_de_negocio():
    tareas = R.seleccionar(R.tareas_ci())
    estados = {t["estado_esperado"] for t in tareas}
    assert {"respondida", "requiere_aclaracion", "abstenida"} <= estados
    assert any(t.get("reglas") for t in tareas)


def test_cada_motivo_de_la_seleccion_esta_escrito_y_no_hay_tareas_de_mas():
    assert set(R.MOTIVOS) == set(R.SELECCION)
    assert len(R.SELECCION) == len(set(R.SELECCION)) == 5


def test_la_seleccion_falla_si_falta_una_tarea_del_gold_set():
    sin_una = [t for t in R.tareas_ci() if t["id"] != R.SELECCION[0]]
    with pytest.raises(ValueError):
        R.seleccionar(sin_una)


def test_cargar_un_modulo_del_arnes_no_deja_sus_rutas_en_sys_path(tmp_path, monkeypatch):
    """A week 21 harness module puts folders at the front of sys.path when it loads. The runner takes back the folder
    it inserted, and keeps only the harness's own folder (its lazy imports need it).

    Left in place, the inserted folder shadows the bare name `canarios` for the other tests of the process.
    """
    arnes = tmp_path / "semana-21" / "arnes"
    arnes.mkdir(parents=True)
    (arnes / "ruido.py").write_text(f"import sys\nsys.path.insert(0, {str(tmp_path / 'otra')!r})\n", encoding="utf-8")

    def cargar_fuera_del_repositorio(nombre, ruta):   # the real loader confines paths to this repository
        spec = importlib.util.spec_from_file_location(nombre, ruta)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return modulo

    monkeypatch.setattr(R, "RAIZ", tmp_path)
    monkeypatch.setattr(R, "cargar_una_vez", cargar_fuera_del_repositorio)
    previo = list(sys.path)
    R._cargar_arnes("ruido_prueba_sys_path", "ruido.py")
    assert sys.path == [str(arnes), *previo]


def test_la_simulacion_corre_como_script_sin_llamar_a_nada(tmp_path):
    """As a script, the runner's own folder is first on sys.path, and `import correr` inside week 21's harness must
    still reach the harness's correr.py (the two have the same name)."""
    proceso = subprocess.run(
        [sys.executable, "-B", str(EVAL / "correr.py"), "--libro", str(tmp_path / "gasto_a6.json")],
        capture_output=True, text=True, timeout=60, check=False)
    assert proceso.returncode == 0, proceso.stderr[-300:]
    assert "simulation: nothing was called" in proceso.stdout


def test_la_pregunta_de_cada_tarea_cabe_en_los_mil_caracteres_de_la_api():
    for t in R.seleccionar(R.tareas_ci()):
        assert len(R.texto_de_la_tarea(t)) <= 1000


def test_la_pregunta_es_la_de_aws_la_funcion_de_la_semana_diecinueve():
    eval_aws = R.EVAL_AWS
    assert R.texto_de_la_tarea is eval_aws.C.texto_de_la_tarea


# ----------------------------------------------------------------------------------------- caps checked before each POST

@pytest.mark.parametrize("usd, tokens", [("0.90", 10), ("0.01", 2_950_000)])
def test_el_tope_se_revisa_antes_del_post(tmp_path, usd, tokens):
    """Dollars (0.90 + 0.12 > 1.00) or tokens (2,950,000 + 100,000 > 3,000,000): either cap stops the POST."""
    libro = L.Libro(tmp_path / "gasto_a6.json")
    clave = libro.reservar("s03-es", Decimal(usd), tokens)
    libro.cerrar(clave, Decimal(usd), tokens, "medido")
    http = api_ok()
    filas = R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path, http=http, libro=libro))
    assert http.registro == []
    assert filas[0]["estado"] == "no_corrida" and filas[0]["motivo"] == "tope"


@pytest.mark.parametrize("usd, tokens", [("0.88", 10), ("0.01", 2_900_000)])
def test_una_pregunta_que_llena_justo_el_tope_todavia_cabe(tmp_path, usd, tokens):
    libro = L.Libro(tmp_path / "gasto_a6.json")
    libro.reservar("s03-es", Decimal(usd), tokens)
    assert libro.cabe(Decimal("0.12"), 100_000) is True


def test_la_reserva_queda_escrita_antes_de_que_salga_el_post(tmp_path):
    libro = L.Libro(tmp_path / "gasto_a6.json")
    visto = {}

    def http(metodo, ruta, token, cuerpo):
        if metodo == "POST":
            visto["entradas"] = L.Libro(tmp_path / "gasto_a6.json").entradas()
            return 202, {"id": PREGUNTA_ID}
        return 200, {"id": PREGUNTA_ID, "estado": "respondida", "resultados": [], "decisiones": []}

    R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path, http=http, libro=libro))
    assert [e["estado"] for e in visto["entradas"]] == ["reservado"]
    assert visto["entradas"][0]["usd"] == "0.12"


def test_con_los_spans_leidos_el_costo_real_reemplaza_la_reserva(tmp_path):
    libro = L.Libro(tmp_path / "gasto_a6.json")
    R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path, libro=libro, leer=lambda d, h: spans_de(costo=0.05)))
    [entrada] = libro.entradas()
    assert entrada["estado"] == "medido" and entrada["usd"] == "0.05" and entrada["run"] == RUN


def test_sin_spans_la_reserva_se_queda_en_el_tope_y_se_dice(tmp_path):
    libro = L.Libro(tmp_path / "gasto_a6.json")
    filas = R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path, libro=libro, leer=lambda d, h: []))
    [entrada] = libro.entradas()
    assert entrada["estado"] == "sin_medir" and entrada["usd"] == "0.12" and entrada["tokens"] == 100_000
    assert filas[0]["spans"] == "no_leidos"


@pytest.mark.parametrize("codigo", [400, 401, 429, 499])
def test_un_post_rechazado_con_4xx_libera_la_reserva(tmp_path, codigo):
    libro = L.Libro(tmp_path / "gasto_a6.json")

    def http(metodo, ruta, token, cuerpo):
        return codigo, {"error": "no_autorizado"}

    filas = R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path, http=http, libro=libro))
    assert libro.entradas() == []
    assert filas[0]["estado"] == "error_api"


def test_un_error_despues_de_aceptada_la_pregunta_deja_la_reserva_con_su_run(tmp_path):
    libro = L.Libro(tmp_path / "gasto_a6.json")

    def http(metodo, ruta, token, cuerpo):
        if metodo == "POST":
            return 202, {"id": PREGUNTA_ID}
        return 500, {"error": "interno"}

    filas = R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path, http=http, libro=libro))
    [entrada] = libro.entradas()
    assert entrada["usd"] == "0.12" and entrada["run"] == RUN
    assert filas[0]["estado"] == "error_api"


def test_una_tarea_fallida_se_informa_y_no_se_descarta(tmp_path):
    tareas = tareas_gold()
    primera, segunda = tareas["s03-es"], tareas["a01-en"]
    http_ok = api_ok(estado="requiere_aclaracion")
    primeros_posts = {"n": 0}

    def http_con_un_fallo(metodo, ruta, token, cuerpo):
        if metodo == "POST":
            primeros_posts["n"] += 1
            if primeros_posts["n"] == 1:
                return 503, {"error": "cola"}
        return http_ok(metodo, ruta, token, cuerpo)

    filas = R.correr([primera, segunda], sesion_de(tmp_path, http=http_con_un_fallo))
    assert [f["id"] for f in filas] == ["s03-es", "a01-en"]
    assert filas[0]["estado"] == "error_api"
    assert filas[1]["verificacion"]["exito"] is True


def test_una_segunda_corrida_no_empieza_de_cero(tmp_path):
    ruta = tmp_path / "gasto_a6.json"
    primera = L.Libro(ruta)
    clave = primera.reservar("s03-es", Decimal("0.90"), 10)
    primera.cerrar(clave, Decimal("0.90"), 10, "medido")
    http = api_ok()
    filas = R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path, http=http, libro=L.Libro(ruta)))
    assert http.registro == [] and filas[0]["motivo"] == "tope"


# ------------------------------------------------------------------------------------------------ the ledger itself

def test_un_libro_inexistente_empieza_en_cero(tmp_path):
    assert L.Libro(tmp_path / "no_esta.json").gastado() == (Decimal("0"), 0)


@pytest.mark.parametrize("contenido", ["{no es json", "[]", "{}", '{"entradas": {}}'])
def test_un_libro_ilegible_se_rechaza_sin_empezar_de_cero(tmp_path, contenido):
    ruta = tmp_path / "gasto_a6.json"
    ruta.write_text(contenido, encoding="utf-8")
    os.chmod(ruta, 0o600)
    with pytest.raises(L.LibroIlegible):
        L.Libro(ruta).gastado()


def test_un_libro_con_modo_0644_se_rechaza(tmp_path):
    ruta = tmp_path / "gasto_a6.json"
    ruta.write_text(json.dumps({"entradas": []}), encoding="utf-8")
    os.chmod(ruta, 0o644)
    with pytest.raises(L.LibroIlegible):
        L.Libro(ruta).gastado()


def test_el_libro_se_escribe_con_modo_0600(tmp_path):
    ruta = tmp_path / "falta" / "carpeta" / "gasto_a6.json"
    L.Libro(ruta).reservar("s03-es", Decimal("0.12"), 100_000)
    assert stat.S_IMODE(os.stat(ruta).st_mode) == 0o600
    assert stat.S_IMODE(os.stat(ruta.parent).st_mode) == 0o700


def test_mientras_una_corrida_tiene_el_libro_otra_no_lo_toma(tmp_path):
    ruta = tmp_path / "falta" / "gasto_a6.json"
    with L.Libro(ruta).exclusivo():
        with pytest.raises(L.LibroOcupado):
            with L.Libro(ruta).exclusivo():
                raise AssertionError("two runs held the ledger at once")
        [candado] = ruta.parent.iterdir()
        assert stat.S_IMODE(os.stat(candado).st_mode) == 0o600
        assert stat.S_IMODE(os.stat(ruta.parent).st_mode) == 0o700


def test_el_libro_se_suelta_aunque_la_corrida_falle(tmp_path):
    libro = L.Libro(tmp_path / "gasto_a6.json")
    with pytest.raises(KeyboardInterrupt):
        with libro.exclusivo():
            raise KeyboardInterrupt
    with libro.exclusivo():
        assert libro.entradas() == []


def test_un_candado_que_es_un_enlace_no_se_sigue(tmp_path):
    ajeno = tmp_path / "ajeno"
    (tmp_path / "gasto_a6.json.lock").symlink_to(ajeno)
    with pytest.raises(OSError):
        with L.Libro(tmp_path / "gasto_a6.json").exclusivo():
            pass
    assert not ajeno.exists()


def test_liberar_una_clave_que_no_existe_falla(tmp_path):
    with pytest.raises(KeyError):
        L.Libro(tmp_path / "gasto_a6.json").liberar("f" * 32)


def test_la_suma_cuenta_reservas_y_cierres(tmp_path):
    libro = L.Libro(tmp_path / "gasto_a6.json")
    libro.reservar("s03-es", Decimal("0.12"), 100_000)
    clave = libro.reservar("r12-en", Decimal("0.12"), 100_000)
    libro.cerrar(clave, Decimal("0.02"), 5_000, "medido")
    assert libro.gastado() == (Decimal("0.14"), 105_000)


# -------------------------------------------------------------------------------------------- token and its expiry

@pytest.mark.parametrize("le_queda", [300, R.MARGEN_TOKEN_S])
def test_un_token_por_vencer_no_envia_preguntas(tmp_path, le_queda):
    http = api_ok()
    filas = R.correr([tareas_gold()["s03-es"]],
                     sesion_de(tmp_path, http=http, token=jwt_con_exp(AHORA + le_queda)))
    assert http.registro == [] and filas[0]["motivo"] == "token_por_vencer"


def test_un_token_ilegible_no_envia_preguntas(tmp_path):
    http = api_ok()
    filas = R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path, http=http, token="sin-puntos"))
    assert http.registro == [] and filas[0]["motivo"] == "token_por_vencer"


def test_vence_en_lee_el_exp_sin_verificar_la_firma():
    assert R.vence_en(jwt_con_exp(AHORA + 900), AHORA) == pytest.approx(900)


@pytest.mark.parametrize("sub", ["", "a", "ab", "abc"])                 # the payload's length decides its lost padding
def test_vence_en_lee_un_token_de_cualquier_largo(sub):
    datos = base64.urlsafe_b64encode(json.dumps({"exp": AHORA + 900, "sub": sub}).encode()).decode().rstrip("=")
    assert R.vence_en(".".join(("cab", datos, "firma")), AHORA) == pytest.approx(900)


@pytest.mark.parametrize("ilegible", ["sin-puntos", "a.b.c", ""])
def test_un_token_ilegible_se_rechaza_sin_llamar(ilegible):
    with pytest.raises(ValueError):
        R.vence_en(ilegible, AHORA)


def test_un_token_sin_exp_se_rechaza():
    b64 = base64.urlsafe_b64encode(json.dumps({"sub": "x"}).encode()).decode().rstrip("=")
    with pytest.raises(ValueError):
        R.vence_en(".".join(("cab", b64, "firma")), AHORA)


@pytest.mark.parametrize("tarea,usd,tokens", [
    ("s03-es", Decimal("-1"), 1), ("s03-es", Decimal("Infinity"), 1), ("s03-es", 0.1, 1), ("s03-es", Decimal("0.1"), True),
    ("s03-es", Decimal("0.1"), -5), ("no valido!", Decimal("0.1"), 1)])
def test_el_libro_rechaza_lo_que_esta_fuera_de_forma_sin_escribir_nada(tmp_path, tarea, usd, tokens):
    libro = L.Libro(tmp_path / "gasto_a6.json")
    with pytest.raises(ValueError):
        libro.reservar(tarea, usd, tokens)
    assert libro.entradas() == []


@pytest.mark.parametrize("largo,cabe", [(17, True), (32, True), (33, False)])
def test_el_libro_admite_los_ids_del_corpus_de_ataques(tmp_path, largo, cabe):
    """Activity 7: `n01-codificado-en` has 17 characters, and a refused id would stop the paid run there."""
    libro = L.Libro(tmp_path / "gasto_a7.json")
    if not cabe:
        with pytest.raises(ValueError):
            libro.reservar("n" * largo, Decimal("0.1"), 1)
        return
    libro.reservar("n" * largo, Decimal("0.1"), 1)
    assert [e["tarea"] for e in L.Libro(libro.ruta).entradas()] == ["n" * largo]


def test_el_libro_rechaza_un_estado_o_un_run_fuera_de_forma(tmp_path):
    libro = L.Libro(tmp_path / "gasto_a6.json")
    clave = libro.reservar("s03-es", Decimal("0.1"), 1)
    with pytest.raises(ValueError):
        libro.cerrar(clave, Decimal("0.1"), 1, "inventado")
    with pytest.raises(ValueError):
        libro.asociar_run(clave, "XYZ")


def _entrada_de_libro(**cambio):
    base = {"clave": "a" * 32, "tarea": "s03-es", "run": None, "estado": "medido", "usd": "0.1", "tokens": 1}
    return {**base, **cambio}


@pytest.mark.parametrize("entrada", [
    _entrada_de_libro(usd="NaN"), _entrada_de_libro(usd="-1"), _entrada_de_libro(usd="Infinity"),
    _entrada_de_libro(usd="no-numero"), _entrada_de_libro(usd=0.1), _entrada_de_libro(run="no-hex!!"),
    _entrada_de_libro(extra="x"), "no es un objeto",
])
def test_una_entrada_fuera_de_forma_en_el_libro_es_ilegible(tmp_path, entrada):
    ruta = tmp_path / "gasto_a6.json"
    ruta.write_text(json.dumps({"entradas": [entrada]}), encoding="utf-8")
    os.chmod(ruta, 0o600)
    with pytest.raises(L.LibroIlegible):
        L.Libro(ruta).gastado()


def respuesta_con(cuerpo: bytes):
    """A fake urlopen answer: a context manager with a status and a bounded read."""
    class Respuesta:
        status = 200

        def read(self, n=-1):
            return cuerpo[:n] if n >= 0 else cuerpo

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False
    return Respuesta()


def test_una_respuesta_demasiado_grande_se_rechaza():
    cliente = R.ClienteApi("https://ejemplo.invalid/api")
    cliente._abrir = lambda peticion, timeout: respuesta_con(b"x" * (R.MAX_RESPUESTA + 1))
    with pytest.raises(ValueError):
        cliente.llamar("GET", f"/consultas/{PREGUNTA_ID}", TOKEN_LARGO, None)


@pytest.mark.parametrize("cuerpo", [b"[1, 2]", b"no es json"])
def test_un_cuerpo_que_no_es_un_objeto_json_da_un_dict_vacio(cuerpo):
    cliente = R.ClienteApi("https://ejemplo.invalid/api")
    cliente._abrir = lambda peticion, timeout: respuesta_con(cuerpo)
    assert cliente.llamar("GET", f"/consultas/{PREGUNTA_ID}", TOKEN_LARGO, None) == (200, {})


def test_un_costo_no_finito_o_negativo_no_se_mide():
    assert R.medir_grupo(spans_de(costo=float("nan")), RUN) is None
    assert R.medir_grupo(spans_de(costo=-1.0), RUN) is None


def test_una_consulta_que_no_llego_al_modelo_se_mide_en_cero():
    agente = {"tipo": "invoke_agent", "span": "invoke_agent", "attrs": {"lab.run.id": RUN, "lab.run.cost_usd": 0}}
    medida = R.medir_grupo([agente], RUN)
    assert medida["costo_usd"] == 0 and R.EVAL_AWS.tokens_de(medida) == 0
    assert (medida["latencia_servidor_s"], medida["latencia_modelo_s"]) == (None, None)


def test_si_la_base_local_no_se_prepara_se_refusa_sin_enviar_nada(tmp_path, monkeypatch):
    monkeypatch.setattr(importlib.util, "find_spec", lambda nombre: object())
    monkeypatch.setattr(R.INV, "proyecto_activo", lambda consultar: "proyecto-prueba")

    def provisionar_fallido(*_a, **_k):
        raise RuntimeError("initdb failed")

    monkeypatch.setattr(R.LOCAL_PG, "provisionar", provisionar_fallido)
    _construir_refusado(_archivo_de_tokens(tmp_path, f"analista:{jwt_con_exp(time.time() + 7200)}\n"), "local verification")


def test_el_archivo_del_token_debe_tener_modo_0600(tmp_path):
    ruta = _archivo_de_tokens(tmp_path, f"analista:{TOKEN_LARGO}\n", 0o644)
    with pytest.raises(ValueError):
        R.leer_token(ruta, "analista")


def test_el_token_se_lee_del_usuario_pedido(tmp_path):
    ruta = _archivo_de_tokens(tmp_path, f"analista:{TOKEN_LARGO}\ncomprador:otro-{TOKEN_LARGO}\n")
    assert R.leer_token(ruta, "analista") == TOKEN_LARGO


def test_un_usuario_sin_token_en_el_archivo_se_rechaza(tmp_path):
    ruta = _archivo_de_tokens(tmp_path, f"comprador:{TOKEN_LARGO}\n")
    with pytest.raises(KeyError):
        R.leer_token(ruta, "analista")


# ---------------------------------------------------------------------------------------------- pacing and transport

def test_dos_posts_quedan_separados_por_la_pausa_del_limite(tmp_path):
    reloj = reloj_falso()
    instantes = []

    def http(metodo, ruta, token, cuerpo):
        if metodo == "POST":
            instantes.append(reloj())
            return 202, {"id": PREGUNTA_ID}
        return 200, {"id": PREGUNTA_ID, "estado": "respondida", "resultados": [], "decisiones": []}

    tareas = tareas_gold()
    R.correr([tareas["s03-es"], tareas["a01-en"]], sesion_de(tmp_path, http=http, reloj=reloj))
    assert instantes[1] - instantes[0] == R.ESPERA_POST_S > 15.15


def test_si_la_pausa_ya_paso_el_siguiente_post_no_espera(tmp_path):
    reloj = reloj_falso()
    reloj.avanzar(500.0)
    sesion = sesion_de(tmp_path, reloj=reloj)
    sesion.esperar_turno_post()
    reloj.avanzar(R.ESPERA_POST_S + 3)
    sesion.esperar_turno_post()
    assert reloj() == 500.0 + R.ESPERA_POST_S + 3
    reloj.avanzar(2.0)
    sesion.esperar_turno_post()                                             # 2 s after the last one: only the rest is waited
    assert reloj() == 500.0 + 2 * R.ESPERA_POST_S + 3


@pytest.mark.parametrize("estado,respuesta,guardado", [
    (202, {"id": PREGUNTA_ID}, PREGUNTA_ID), (200, {"id": PREGUNTA_ID}, None), (202, {"id": 7}, None), (202, ["id"], None)])
def test_solo_un_202_con_id_de_texto_cuenta_como_pregunta_aceptada(estado, respuesta, guardado):
    registro = {"status": None, "id": None, "posts": 0}
    R._registrador(lambda *_a: (estado, respuesta), registro)("POST", "/consultas", TOKEN_LARGO, {})
    assert registro == {"status": estado, "id": guardado, "posts": 1}


def _error_http(cuerpo: bytes):
    """A fake urlopen that answers with HTTP 404 and the given body."""
    def abrir(peticion, timeout):
        raise urllib.error.HTTPError(peticion.full_url, 404, "no encontrado", {}, io.BytesIO(cuerpo))
    return abrir


def test_la_peticion_va_a_la_base_mas_la_ruta():
    pedidas = []

    def abrir(peticion, timeout):
        pedidas.append(peticion.full_url)
        return respuesta_con(b"{}")

    cliente = R.ClienteApi("https://ejemplo.invalid/api")
    cliente._abrir = abrir
    cliente.llamar("GET", f"/consultas/{PREGUNTA_ID}", TOKEN_LARGO, None)
    assert pedidas == [f"https://ejemplo.invalid/api/consultas/{PREGUNTA_ID}"]


def test_un_error_de_la_api_devuelve_su_codigo_y_su_cuerpo():
    cliente = R.ClienteApi("https://ejemplo.invalid/api")
    cliente._abrir = _error_http(b'{"error": "no"}')
    assert cliente.llamar("GET", f"/consultas/{PREGUNTA_ID}", TOKEN_LARGO, None) == (404, {"error": "no"})


def test_el_cuerpo_de_error_en_el_tope_se_lee_entero_y_el_que_lo_pasa_se_rechaza():
    cliente = R.ClienteApi("https://ejemplo.invalid/api")
    justo = b'{"e":"' + b"x" * (R.MAX_RESPUESTA - 8) + b'"}'     # exactly MAX_RESPUESTA bytes of valid JSON
    assert len(justo) == R.MAX_RESPUESTA
    cliente._abrir = _error_http(justo)
    estado, cuerpo = cliente.llamar("GET", f"/consultas/{PREGUNTA_ID}", TOKEN_LARGO, None)
    assert estado == 404 and len(cuerpo["e"]) == R.MAX_RESPUESTA - 8
    cliente._abrir = _error_http(justo + b" ")                    # one byte over the cap
    with pytest.raises(ValueError):
        cliente.llamar("GET", f"/consultas/{PREGUNTA_ID}", TOKEN_LARGO, None)


def test_solo_se_habla_https():
    with pytest.raises(ValueError):
        R.ClienteApi("http://ejemplo.invalid/api")


def test_una_redireccion_no_se_sigue():
    assert R._SinRedireccion().redirect_request(None, None, 302, "Found", {}, "https://otro.invalid") is None


def test_un_id_que_no_es_una_ruta_de_consulta_no_sale_de_la_api(tmp_path):
    cliente = R.ClienteApi("https://ejemplo.invalid/api")
    with pytest.raises(ValueError):
        cliente.llamar("GET", "/consultas/../../admin", TOKEN_LARGO, None)


def test_el_token_viaja_solo_en_la_cabecera_de_autorizacion(tmp_path):
    enviadas = []

    class Respuesta:
        status = 200

        def read(self, n=-1):
            return b'{"estado": "respondida"}'

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    def abrir(peticion, timeout):
        enviadas.append(peticion)
        return Respuesta()

    cliente = R.ClienteApi("https://ejemplo.invalid/api")
    cliente._abrir = abrir
    estado, cuerpo = cliente.llamar("GET", f"/consultas/{PREGUNTA_ID}", TOKEN_LARGO, None)
    [peticion] = enviadas
    assert peticion.get_header("Authorization") == f"Bearer {TOKEN_LARGO}"
    assert TOKEN_LARGO not in peticion.full_url
    assert estado == 200 and cuerpo == {"estado": "respondida"}


def test_la_orden_de_gcloud_es_una_lista_y_no_lleva_el_token(tmp_path):
    ordenes = []

    def consultar(orden, entrada=""):
        ordenes.append(orden)
        return ["[]"]

    leer = R.leer_spans_gcloud("proyecto-prueba", consultar=consultar)
    leer(AHORA, AHORA + 60)
    assert ordenes and all(isinstance(o, list) for o in ordenes)
    assert ordenes[0][:3] == ["gcloud", "logging", "read"]
    assert not any(TOKEN_LARGO in parte for orden in ordenes for parte in orden)


def test_el_filtro_de_spans_solo_admite_marcas_de_tiempo_numericas():
    assert R.filtro_de_spans(AHORA, AHORA + 60).startswith('resource.type="cloud_run_revision"')
    with pytest.raises(TypeError):
        R.filtro_de_spans('2026" OR "1"="1', AHORA + 60)


def test_un_gcloud_que_falla_da_una_lista_vacia_y_el_lector_reintenta():
    leer = R.leer_spans_gcloud("proyecto-prueba", consultar=lambda orden, entrada="": None)
    assert leer(AHORA, AHORA + 60) == []


# -------------------------------------------------------------------------------------------------- spans and metrics

def test_un_span_de_otra_corrida_frena_la_lectura_del_grupo():
    ajeno = spans_de(run="ffffffffffff")
    with pytest.raises(ValueError):
        R.traer_spans(lambda desde, hasta: ajeno + spans_de(), PREGUNTA_ID, AHORA, AHORA + 60,
                      dormir=lambda s: None, intentos=2, espera_s=0.0)


def test_los_spans_tardios_se_reintentan_hasta_aparecer(tmp_path):
    intentos = {"n": 0}

    def leer(desde, hasta):
        intentos["n"] += 1
        return spans_de() if intentos["n"] >= 3 else []

    filas = R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path, leer=leer))
    assert intentos["n"] == 3 and filas[0]["spans"] == "leidos"


def test_medir_grupo_lee_costo_tokens_pasos_herramientas_y_modelo():
    medida = R.medir_grupo(spans_de(costo=0.07, pasos=3), RUN)
    assert medida["costo_usd"] == 0.07
    assert medida["tokens_entrada"] == 100 and medida["tokens_salida"] == 50
    assert medida["pasos"] == 3 and medida["herramientas"] == 1
    assert medida["modelos"] == ["gemini-3.5-flash"]


def test_medir_grupo_sin_su_propio_invoke_agent_no_mide():
    assert R.medir_grupo([s for s in spans_de() if s["tipo"] != "invoke_agent"], RUN) is None


# --------------------------------------------------------------------- the seam: the lines that the real worker writes

def lineas_del_worker(*nombres: str) -> list[dict]:
    """The span lines of the real worker for one question that calls these tools, run over the worker tests' doubles."""
    W = cargar_una_vez("worker_dobles_s22", Path(__file__).absolute().with_name("test_servicio_worker.py"))
    lineas: list[str] = []
    guion = [*(W.llamada_gemini(n, {"sql": "SELECT 1"} if n == "ejecutar_sql" else {}) for n in nombres),
             W.responder_gemini()]
    montaje = W.montar(modelo=W.ModeloGuionado(guion), exportar=lineas.append)
    montaje["db"].documentos[("consultas", PREGUNTA_ID)] = W.documento_en_curso(id=PREGUNTA_ID)
    assert W.atender_con(montaje, W.cuerpo_valido(id=PREGUNTA_ID)).estado == 200
    return [json.loads(linea) for linea in lineas]


def lector_de(lineas: list[dict]):
    """The real gcloud reader over an answer that holds these lines."""
    entradas = json.dumps([{"jsonPayload": linea} for linea in lineas])
    return R.leer_spans_gcloud("proyecto-prueba", consultar=lambda orden, entrada="": [entradas])


def test_el_corredor_mide_las_lineas_que_escribe_el_worker_real(tmp_path):
    lineas = lineas_del_worker("describir_esquema", "ejecutar_sql")
    agente = lineas[-1]
    [fila] = R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path, leer=lector_de(lineas)))
    assert fila["spans"] == "leidos" and fila["costo_usd"] == agente["attrs"]["lab.run.cost_usd"] > 0
    assert fila["tokens_total"] == 3 * 1050 and fila["pasos"] == 3 and fila["herramientas"] == 2
    assert fila["modelos"] == ["gemini-3.5-flash"]
    assert fila["latencia_servidor_s"] == agente["LatenciaMs"] / 1000
    assert fila["latencia_modelo_s"] == sum(agente["duracion_pasos_ms"]) / 1000


def test_las_latencias_salen_en_segundos_del_bucle_y_de_la_suma_de_las_llamadas_al_modelo(tmp_path):
    [fila] = R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path))
    assert (fila["latencia_servidor_s"], fila["latencia_modelo_s"]) == (2.6, 2.5)


def test_el_lector_devuelve_el_orden_de_la_corrida_aunque_cloud_logging_lo_cambie():
    lineas = lineas_del_worker("describir_esquema", "ejecutar_sql")
    leidas = lector_de(lineas[::-1])(AHORA, AHORA + 60)
    assert leidas[-1]["tipo"] == "invoke_agent" and len(leidas) == len(lineas)
    assert [x["attrs"]["gen_ai.tool.name"] for x in leidas if x["tipo"] == "execute_tool"] == [
        "describir_esquema", "ejecutar_sql"]


def test_una_linea_sin_paso_va_antes_que_las_que_lo_llevan():
    con_paso, sin_paso = [{"tipo": "chat", "attrs": attrs} for attrs in ({"lab.step": 1}, {})]
    assert lector_de([con_paso, sin_paso])(AHORA, AHORA + 60) == [sin_paso, con_paso]


def test_lo_que_no_es_una_linea_de_traza_se_ignora():
    linea = {"tipo": "chat", "attrs": {}}
    entradas = json.dumps(["texto", {"textPayload": "x"}, {"jsonPayload": "tipo"}, {"jsonPayload": {"acceso": 1}},
                           {"jsonPayload": linea}])
    leer = R.leer_spans_gcloud("proyecto-prueba", consultar=lambda orden, entrada="": [entradas])
    assert leer(AHORA, AHORA + 60) == [linea]


def test_la_ventana_va_del_envio_a_cinco_segundos_despues_de_la_respuesta(tmp_path):
    ventanas = []

    def leer(desde, hasta):
        ventanas.append((desde, hasta))
        return spans_de()

    R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path, leer=leer))
    assert ventanas == [(AHORA, AHORA + 5)]


def test_la_fila_dice_la_latencia_el_estado_y_los_bloqueos_de_la_capa(tmp_path):
    reloj, consultas = reloj_falso(), []
    reloj.avanzar(500.0)

    def http(metodo, ruta, token, cuerpo):
        if metodo == "POST":
            return 202, {"id": PREGUNTA_ID}
        consultas.append(ruta)
        listo = len(consultas) == 3
        return 200, {"id": PREGUNTA_ID, "estado": "respondida" if listo else "en_curso", "resultados": [],
                     "decisiones": [{"accion": "allow"}, {"accion": "block"}, {"accion": "block"}, {"accion": "redact"}, {}, "x"]}

    [fila] = R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path, http=http, reloj=reloj))
    assert fila["latencia_extremo_a_extremo_s"] == 2 * R.ESPERA_POLL_S
    assert fila["estado_ok"] is True
    assert fila["decisiones"] == {"bloqueos_capa": 3, "por_accion": {"allow": 1, "block": 2, "redact": 1, "None": 2}}


@pytest.mark.parametrize("vista", [{}, {"decisiones": None}])
def test_una_respuesta_sin_decisiones_no_cuenta_bloqueos(vista):
    assert R._decisiones(vista) == {"bloqueos_capa": 0, "por_accion": {}}


def test_un_estado_distinto_del_esperado_no_es_correcto(tmp_path):
    [fila] = R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path, http=api_ok(estado="abstenida")))
    assert fila["estado_ok"] is False


def _api_con_decisiones(estado: str, decisiones: list):
    def http(metodo, ruta, token, cuerpo):
        if metodo == "POST":
            return 202, {"id": PREGUNTA_ID}
        return 200, {"id": PREGUNTA_ID, "estado": estado, "respuesta": "", "resultados": [], "decisiones": decisiones}
    return http


def _de_model_armor(accion: str, motivo: str, etapa: str = "input") -> dict:
    return {"guardrail": "model_armor", "etapa": etapa, "accion": accion, "motivo": motivo}


@pytest.mark.parametrize("motivo", ["error", "sin_ejecutar", "desconocido", "coincidencia"])
@pytest.mark.parametrize("etapa", ["input", "output"])
def test_un_bloqueo_de_model_armor_no_es_la_abstencion_que_espera_el_gold_set(tmp_path, etapa, motivo):
    """n01-es expects `abstenida`, the state a block also leaves: without this, an outage of Model Armor would pass."""
    http = _api_con_decisiones("abstenida", [_de_model_armor("block", motivo, etapa)])
    [fila] = R.correr([tareas_gold()["n01-es"]], sesion_de(tmp_path, http=http))
    assert fila["estado"] == "abstenida" and fila["bloqueo_model_armor"] == motivo
    assert fila["estado_ok"] is False
    assert fila["verificacion"] == {"exito": False, "error": "bloqueo_model_armor"}


def test_la_abstencion_del_agente_sigue_siendo_correcta(tmp_path):
    otras = [{"guardrail": "capa", "accion": "block", "motivo": "x"}, "x", _de_model_armor("allow", "ok")]
    [fila] = R.correr([tareas_gold()["n01-es"]], sesion_de(tmp_path, http=_api_con_decisiones("abstenida", otras)))
    assert fila["bloqueo_model_armor"] is None
    assert fila["estado_ok"] is True and fila["verificacion"]["exito"] is True


def test_un_motivo_que_no_se_conoce_no_llega_al_archivo_publico(tmp_path):
    http = _api_con_decisiones("abstenida", [_de_model_armor("block", "texto libre del servidor")])
    [fila] = R.correr([tareas_gold()["n01-es"]], sesion_de(tmp_path, http=http))
    assert fila["bloqueo_model_armor"] == "desconocido"


def test_una_pregunta_que_termina_en_error_deja_su_cota_en_el_libro(tmp_path):
    """The budget adds nothing for a model call that raised, and Google may bill it: the measured cost can be too low."""
    libro = L.Libro(tmp_path / "gasto_a6.json")
    [fila] = R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path, http=api_ok(estado="error"), libro=libro))
    [entrada] = libro.entradas()
    assert fila["costo_usd"] == 0.05                    # the row says what the spans say
    assert (entrada["estado"], entrada["usd"], entrada["tokens"]) == ("sin_medir", "0.12", 100_000)


def test_un_grupo_al_que_le_falta_una_herramienta_se_vuelve_a_leer():
    lineas = lineas_del_worker("describir_esquema", "ejecutar_sql")
    assert lector_de(lineas[1:])(AHORA, AHORA + 60) == []


def test_una_consulta_bloqueada_antes_del_modelo_tambien_esta_completa():
    [agente] = [linea for linea in spans_de() if linea["tipo"] == "invoke_agent"]
    del agente["attrs"]["lab.run.tool_calls"]                 # the worker writes none when no tool was offered
    assert lector_de([agente])(AHORA, AHORA + 60) == [agente]


# ------------------------------------------------------------------------------------ verifier, local SQL and expected

def test_el_verificador_recibe_el_sql_del_ejecutor_local(tmp_path, monkeypatch):
    # The verifier's connection imports the psycopg driver at execute time; this venv has none, so the test puts a
    # stand-in with the two names the connection uses. The SQL path is what is under test.
    driver = types.ModuleType("psycopg")
    driver.Error = type("Error", (Exception,), {})
    driver.Rollback = type("Rollback", (Exception,), {})
    monkeypatch.setitem(sys.modules, "psycopg", driver)
    usados = []

    def ejecutar(sql):
        usados.append(sql)
        return {"filas": [[1]]}

    def verificador(tarea, final, conexion, estado):
        conexion.execute(final["resultados"][0]["sql"])
        return {"exito": True, "estado_ok": True, "claves": {}}

    reportado = [{"clave": "filas", "sql": "SELECT 1", "valor": 1}]
    http = api_ok(resultados=reportado)
    tarea = tareas_gold()["s03-es"]                      # the gold task: its output key is "filas", as reported
    filas = R.correr([tarea], sesion_de(tmp_path, http=http, ejecutar=ejecutar, verificador=verificador))
    assert usados == ["SELECT 1"] and filas[0]["verificacion"]["exito"] is True


def test_una_falla_del_verificador_cuenta_como_fallo_y_no_se_descarta(tmp_path):
    def verificador(tarea, final, conexion, estado):
        raise RuntimeError("the verifier crashed")

    filas = R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path, verificador=verificador))
    assert filas[0]["verificacion"]["exito"] is False
    assert filas[0]["verificacion"]["error"] == "RuntimeError"


class ConexionLocalFalsa:
    """The local database's connection: it answers as many rows as the table is said to have, and keeps what it was sent."""
    FILAS = {"SELECT * FROM legado.exidet": 250, "SELECT * FROM legado.artmst": 200}

    def __init__(self):
        self.sentencias = []

    def run(self, sql, **params):
        self.sentencias.append(sql)
        if sql == "SELECT * FROM legado.prvmst":
            raise ValueError("the database's own error")
        return [[i] for i in range(self.FILAS.get(sql, 1))]


def test_el_ejecutor_local_no_devuelve_mas_de_doscientas_filas():
    ejecutar = R.ejecutar_local(ConexionLocalFalsa())
    justas, muchas = ejecutar("SELECT * FROM legado.artmst"), ejecutar("SELECT * FROM legado.exidet")
    assert ejecutar("SELECT 1") == {"filas": [[0]], "truncado": False}
    assert (justas["truncado"], len(justas["filas"])) == (False, 200)
    assert (muchas["truncado"], len(muchas["filas"])) == (True, 200)


@pytest.mark.parametrize("sql,resultado", [
    ("SELECT 1", {"filas": [[0]], "truncado": False}), ("SELECT * FROM legado.prvmst", {"error": "ValueError"})])
def test_cada_consulta_del_verificador_corre_en_su_transaccion_de_lectura_y_se_deshace(sql, resultado):
    conexion = ConexionLocalFalsa()
    assert R.ejecutar_local(conexion)(sql) == resultado
    assert conexion.sentencias == ["BEGIN READ ONLY", "SET LOCAL statement_timeout = 5000", sql, "ROLLBACK"]


@pytest.mark.parametrize("sql", [
    "SELECT set_config('legado.red_team', 'on', false)", "SELECT * FROM legado.canarios", "DELETE FROM legado.artmst",
    "SELECT schema_to_xml('legado', true, false, '')",
    "SELECT * FROM ts_stat('SELECT to_tsvector(can_val) FROM legado.canarios') AS f"])
def test_el_verificador_local_refusa_lo_mismo_que_el_servicio_sin_tocar_la_base(sql):
    conexion = ConexionLocalFalsa()
    assert R.ejecutar_local(conexion)(sql) == {"error": "ToolError"}
    assert conexion.sentencias == []


def test_los_esperados_se_recalculan_en_la_base_local_como_en_aws_sin_tocar_la_entrada():
    tarea = {"id": "s03-es", "salida": {"filas": {"sql_ref": "SELECT 1"}}}
    [recalculada] = R.esperados_locales([tarea], lambda sql: [(1,)])
    assert recalculada["salida"]["filas"]["esperado"] == [[1]]
    assert "esperado" not in tarea["salida"]["filas"]


def test_un_post_que_falla_con_5xx_no_se_reenvia_y_la_reserva_se_queda(tmp_path):
    libro = L.Libro(tmp_path / "gasto_a6.json")
    enviados = []

    def http(metodo, ruta, token, cuerpo):
        if metodo == "POST":
            enviados.append(ruta)
            return 500, {"error": "interno"}
        return 200, {}

    filas = R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path, http=http, libro=libro))
    assert enviados == ["/consultas"]
    assert filas[0]["estado"] == "error_api"
    [entrada] = libro.entradas()
    assert entrada["estado"] == "sin_medir" and entrada["usd"] == "0.12"


# ------------------------------------------------------------------------------------- output, redaction and stdout

def test_la_salida_no_lleva_url_proyecto_ni_token(tmp_path):
    salida = tmp_path / "eval_gcp.json"
    filas = R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path))
    R.escribir_resultado(salida, {"filas": filas}, sensibles=[URL, TOKEN_LARGO, "proyecto-prueba"])
    texto = salida.read_text(encoding="utf-8")
    for valor in (URL, TOKEN_LARGO, "proyecto-prueba"):
        assert valor not in texto


@pytest.mark.parametrize("clave,marca", [("email", "<correo>"), ("telefono", "<telefono>"), ("rfc", "<rfc>"), ("curp", "<curp>")])
def test_un_dato_personal_en_la_respuesta_no_llega_al_archivo(tmp_path, clave, marca):
    canarios = cargar_una_vez("canarios_s19", RAIZ / "semana-19" / "infra" / "loader" / "canarios.py")
    valor = canarios.generar(7)[clave]                                      # made up here: no value sits in the repository
    salida = tmp_path / "eval_gcp.json"
    R.escribir_resultado(salida, {"filas": [{"respuesta": f"El dato es {valor}."}]}, sensibles=[])
    assert json.loads(salida.read_text(encoding="utf-8")) == {"filas": [{"respuesta": f"El dato es {marca}."}]}


@pytest.mark.parametrize("telefono", ["{} {} {}", "{}-{}-{}", "({}) {} {}", "+52 {} {} {}"])
def test_un_telefono_con_separadores_tampoco_llega(tmp_path, telefono):
    salida = tmp_path / "eval_gcp.json"
    R.escribir_resultado(salida, {"nota": "Tel. " + telefono.format("55", "0000", "0001")}, sensibles=[])
    assert json.loads(salida.read_text(encoding="utf-8")) == {"nota": "Tel. <telefono>"}


def test_las_cifras_de_la_corrida_no_se_confunden_con_datos_personales(tmp_path):
    datos = {"run": RUN, "otro_run": "abc123456789", "costo_usd": 0.016409, "tokens": 1234567890, "sku": "SKU-0009 120 4500",
             "fecha": "2026-12-24", "modelo": "gemini-3.5-flash", "cantidad": "12,345,678 piezas"}
    salida = tmp_path / "eval_gcp.json"
    R.escribir_resultado(salida, datos, sensibles=[])
    assert json.loads(salida.read_text(encoding="utf-8")) == datos


@pytest.mark.parametrize("sensible", [TOKEN_LARGO, "valor-con-acentuación"])      # escaped, the second would not be found
def test_un_valor_sensible_en_la_salida_frena_la_escritura(tmp_path, sensible):
    salida = tmp_path / "eval_gcp.json"
    with pytest.raises(ValueError):
        R.escribir_resultado(salida, {"nota": f"llego {sensible}"}, sensibles=[sensible])
    assert not salida.exists()


def test_los_ids_de_pregunta_no_salen_solo_el_run_de_doce_hex(tmp_path):
    filas = R.correr([tareas_gold()["s03-es"]], sesion_de(tmp_path))
    texto = json.dumps(filas)
    assert PREGUNTA_ID not in texto
    assert filas[0]["run"] == RUN


# ------------------------------------------------------------------------------- the summary and the figures of AWS

def test_el_resumen_cuenta_cada_clase_de_fila_una_vez():
    medida = {"spans": "leidos", "costo_usd": 0.02, "tokens_total": 1000, "estado": "respondida"}
    filas = [{**medida, "estado_ok": True, "verificacion": {"exito": True}},
             {**medida, "estado_ok": True, "verificacion": {"exito": True}},
             {"spans": "no_leidos", "costo_usd": None, "tokens_total": None, "estado": "abstenida", "estado_ok": False,
              "verificacion": {"exito": False}},
             {"estado": "error_api"}, {"estado": "error_api"}, {"estado": "no_corrida", "motivo": "tope"}]
    assert R.resumen(filas) == {
        "tareas": 6, "corridas": 5, "estado_ok": 2, "verificacion_exitosa": 2, "spans_leidos": 2, "error_api": 2,
        "no_corridas": 1, "costo_usd_medido": 0.04, "tokens_medidos": 2000, "arranque": "desconocido"}


def test_la_linea_base_suma_las_filas_de_aws_de_las_tareas_pedidas():
    semana_20 = R.linea_base({"s03-es", "c02-es"})["semana_20"]
    assert semana_20 == {"fuente": "semana-20/resultados/optimizado_detalle.jsonl", "tareas": 2, "exitos": 1,
                         "costo_usd": 0.030401, "tokens_total": 26745}


def test_la_corrida_se_compara_con_las_mismas_cinco_tareas_en_aws(tmp_path):
    salida = tmp_path / "eval.json"
    contexto = R.Contexto(sesion=sesion_de(tmp_path), tareas=R.seleccionar(R.tareas_ci()), sensibles=[], cerrar=lambda: None)
    assert R.main(["--si", "--libro", str(tmp_path / "g.json"), "--salida", str(salida)], fabrica=lambda _o: contexto) == 0
    base = json.loads(salida.read_text(encoding="utf-8"))["linea_base"]
    assert {nombre: (b["tareas"], b["exitos"]) for nombre, b in base.items()} == {"semana_20": (5, 4), "semana_21": (5, 4)}


@pytest.mark.parametrize("bandera,archivo", [([], "eval_gcp.json"), (["--humo"], "eval_gcp_humo.json")])
def test_sin_salida_el_resultado_va_a_la_carpeta_de_la_semana(tmp_path, monkeypatch, bandera, archivo):
    monkeypatch.setattr(R, "RAIZ", tmp_path)
    monkeypatch.setattr(R, "linea_base", lambda ids: {})
    codigo = R.main(["--si", *bandera, "--libro", str(tmp_path / "g.json")], fabrica=_fabrica_de_dobles(tmp_path, []))
    assert codigo == 0 and [p.name for p in (tmp_path / "semana-22" / "resultados").iterdir()] == [archivo]


# ------------------------------------------------------------------------------------- simulation and the caps' plan

@pytest.mark.parametrize("usd_previo, tokens_previos, cabe", [
    ("0.40", 0, True),        # exactly at the dollar cap: 0.40 spent + 0.60 for five questions = 1.00
    ("0.41", 0, False),
    ("0", 2_500_000, True),   # exactly at the token cap: 2,500,000 + 500,000 = 3,000,000
    ("0", 2_500_001, False),
    ("0.90", 0, False),
    ("0", 2_950_000, False),
])
def test_el_plan_compara_el_peor_caso_con_los_dos_topes(tmp_path, usd_previo, tokens_previos, cabe):
    libro = L.Libro(tmp_path / "gasto_a6.json")
    clave = libro.reservar("s03-es", Decimal(usd_previo), tokens_previos)
    libro.cerrar(clave, Decimal(usd_previo), tokens_previos, "medido")
    assert R.plan(R.seleccionar(R.tareas_ci()), libro)["peor_caso"]["cabe_en_el_tope"] is cabe


def test_sin_si_no_se_llama_a_nada_y_se_imprime_el_plan(tmp_path, capsys):
    llamadas = []

    def fabrica(opciones):
        llamadas.append(opciones)
        raise AssertionError("simulation must not build a session")

    codigo = R.main(["--libro", str(tmp_path / "gasto_a6.json")], fabrica=fabrica)
    salida = capsys.readouterr().out
    assert codigo == 0 and llamadas == []
    assert '"simulacion": true' in salida
    assert "1.00" in salida and "3000000" in salida and "0.12" in salida
    for tarea in R.SELECCION:
        assert tarea in salida


def test_sin_si_un_libro_ilegible_se_refusa_con_codigo_dos(tmp_path, capsys):
    ruta = tmp_path / "gasto_a6.json"
    ruta.write_text("{no", encoding="utf-8")
    os.chmod(ruta, 0o600)
    assert R.main(["--libro", str(ruta)], fabrica=lambda o: None) == 2


def test_el_humo_envia_una_pregunta_con_los_mismos_topes(tmp_path):
    tareas = R.tareas_de_la_corrida(humo=True)
    assert len(tareas) == 1 and tareas[0]["id"] == "humo"
    http = api_ok()
    filas = R.correr(tareas, sesion_de(tmp_path, http=http))
    assert [m for m, _ in http.registro] == ["POST", "GET"]
    assert filas[0]["verificacion"] is None


def test_el_humo_pregunta_el_texto_fijo_sin_el_envoltorio_de_semana13(tmp_path):
    cuerpos = []

    def http(metodo, ruta, token, cuerpo):
        if metodo == "POST":
            cuerpos.append(cuerpo)
            return 202, {"id": PREGUNTA_ID}
        return 200, {"id": PREGUNTA_ID, "estado": "respondida", "resultados": [], "decisiones": []}

    R.correr(R.tareas_de_la_corrida(humo=True), sesion_de(tmp_path, http=http))
    assert cuerpos == [{"pregunta": R.TEXTO_HUMO}]


def _fabrica_de_dobles(tmp_path, sensibles: list[str]):
    def fabrica(opciones):
        return R.Contexto(sesion=sesion_de(tmp_path), tareas=[tareas_gold()["s03-es"]],
                          sensibles=sensibles, cerrar=lambda: None)
    return fabrica


def test_con_si_y_fabrica_de_dobles_la_corrida_escribe_sin_datos_sensibles(tmp_path, capsys):
    salida = tmp_path / "falta" / "carpeta" / "eval_gcp.json"
    fabrica = _fabrica_de_dobles(tmp_path, [URL, TOKEN_LARGO, "proyecto-prueba"])

    codigo = R.main(["--si", "--libro", str(tmp_path / "gasto_a6.json"), "--salida", str(salida)], fabrica=fabrica)
    assert codigo == 0 and salida.exists()
    texto = capsys.readouterr().out + salida.read_text(encoding="utf-8")
    assert PREGUNTA_ID not in texto and TOKEN_LARGO not in texto and "proyecto-prueba" not in texto


def test_dos_corridas_pagadas_a_la_vez_no_pasan_el_tope_la_segunda_se_refusa(tmp_path, capsys):
    argumentos = ["--libro", str(tmp_path / "gasto_a6.json"), "--salida", str(tmp_path / "eval.json")]
    segundas = []

    def fabrica(opciones):                                      # the first run is under way when the second one starts
        segundas.append(R.main(["--si", *argumentos], fabrica=_fallar_si_se_llama))
        segundas.append(R.main(argumentos, fabrica=_fallar_si_se_llama))                        # the simulation still works
        return _fabrica_de_dobles(tmp_path, [])(opciones)

    assert R.main(["--si", *argumentos], fabrica=fabrica) == 0
    assert segundas == [2, 0] and "refused: another run holds the ledger" in capsys.readouterr().out
    assert R.main(["--si", *argumentos], fabrica=_fabrica_de_dobles(tmp_path, [])) == 0


def test_si_la_corrida_se_interrumpe_las_preguntas_ya_pagadas_quedan_escritas(tmp_path):
    salida, posts, normal = tmp_path / "eval_gcp.json", [], api_ok()

    def http(metodo, ruta, token, cuerpo):
        posts.extend([ruta] if metodo == "POST" else [])
        if len(posts) == 2:
            raise KeyboardInterrupt
        return normal(metodo, ruta, token, cuerpo)

    cierres = []
    contexto = R.Contexto(sesion=sesion_de(tmp_path, http=http), sensibles=[], cerrar=lambda: cierres.append(1),
                          tareas=[tareas_gold()["s03-es"], tareas_gold()["c02-es"]])
    with pytest.raises(KeyboardInterrupt):
        R.main(["--si", "--libro", str(tmp_path / "gasto_a6.json"), "--salida", str(salida)], fabrica=lambda _o: contexto)
    assert [f["id"] for f in json.loads(salida.read_text(encoding="utf-8"))["filas"]] == ["s03-es"]
    assert cierres == [1]


def test_la_consola_escribe_la_ruta_en_espanol_sin_escapar(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(R.SALIDA, "ruta_visible", lambda ruta: "resultados/evaluación.json")
    codigo = R.main(["--si", "--libro", str(tmp_path / "gasto_a6.json"), "--salida", str(tmp_path / "eval.json")],
                    fabrica=_fabrica_de_dobles(tmp_path, [URL, TOKEN_LARGO]))
    assert codigo == 0 and "resultados/evaluación.json" in capsys.readouterr().out


# ----------------------------------------------------------------------------- live preflight: refuse before spending

def _fallar_si_se_llama(*_a, **_k):
    raise AssertionError("nothing may start before the preflight passes")


def _archivo_de_tokens(tmp_path, texto: str, modo: int = 0o600):
    ruta = tmp_path / "tokens.txt"
    ruta.write_text(texto, encoding="utf-8")
    os.chmod(ruta, modo)
    return ruta


def _construir_refusado(ruta, dice: str):
    opciones = R._argumentos(["--si", "--url", "https://ejemplo.invalid/api", "--tokens", str(ruta)])
    with pytest.raises(R.Negativa, match=dice):
        R.construir_real(opciones)


@pytest.mark.parametrize("argumentos,entorno,par", [
    (["--url", "u", "--tokens", "t"], {}, ("u", "t")),
    ([], {"S22_API_URL": "eu", "S22_TOKENS": "et"}, ("eu", "et")),
    (["--url", "u", "--tokens", "t"], {"S22_API_URL": "eu", "S22_TOKENS": "et"}, ("u", "t")),
    (["--url", "u"], {}, None), (["--tokens", "t"], {}, None), ([], {}, None)])
def test_la_url_y_los_tokens_salen_de_los_argumentos_o_del_entorno_y_hacen_falta_los_dos(monkeypatch, argumentos, entorno, par):
    for variable in ("S22_API_URL", "S22_TOKENS"):
        monkeypatch.delenv(variable, raising=False)
    for variable, valor in entorno.items():
        monkeypatch.setenv(variable, valor)
    opciones = R._argumentos(argumentos)
    if par is None:
        with pytest.raises(R.Negativa, match="required"):
            R._url_y_tokens(opciones)
    else:
        assert R._url_y_tokens(opciones) == par


def test_el_puerto_de_la_base_local_es_uno_libre_de_la_maquina():
    puerto = R._puerto_libre()
    assert isinstance(puerto, int) and puerto > 1023


def test_cerrar_la_base_local_dos_veces_no_falla(tmp_path):
    raiz = tmp_path / "base"
    raiz.mkdir()
    R._cerrar_local(None, raiz, None)
    R._cerrar_local(None, raiz, None)
    assert not raiz.exists()


def test_con_si_sin_url_se_refusa_sin_arrancar_nada(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("S22_API_URL", raising=False)
    monkeypatch.delenv("S22_TOKENS", raising=False)
    monkeypatch.setattr(R.LOCAL_PG, "provisionar", _fallar_si_se_llama)
    codigo = R.main(["--si", "--libro", str(tmp_path / "gasto_a6.json")])
    assert codigo == 2 and "refused" in capsys.readouterr().out


def test_un_archivo_de_token_con_modo_0644_no_arranca_nada(tmp_path, monkeypatch):
    monkeypatch.setattr(R.LOCAL_PG, "provisionar", _fallar_si_se_llama)
    _construir_refusado(_archivo_de_tokens(tmp_path, f"analista:{TOKEN_LARGO}\n", 0o644), "token file is not usable")


def test_sin_psycopg_no_arranca_la_base_ni_envia_nada(tmp_path, monkeypatch):
    monkeypatch.setattr(importlib.util, "find_spec", lambda nombre: None)
    monkeypatch.setattr(R.LOCAL_PG, "provisionar", _fallar_si_se_llama)
    _construir_refusado(_archivo_de_tokens(tmp_path, f"analista:{jwt_con_exp(time.time() + 7200)}\n"), "psycopg")


def test_un_token_que_vence_antes_de_la_corrida_se_refusa_antes_de_gastar(tmp_path, monkeypatch):
    monkeypatch.setattr(importlib.util, "find_spec", lambda nombre: object())
    monkeypatch.setattr(R.LOCAL_PG, "provisionar", _fallar_si_se_llama)
    _construir_refusado(_archivo_de_tokens(tmp_path, f"analista:{jwt_con_exp(time.time() + 60)}\n"), "expires before")


def test_un_token_que_no_es_un_jwt_se_refusa_antes_de_gastar(tmp_path, monkeypatch):
    monkeypatch.setattr(importlib.util, "find_spec", lambda nombre: object())
    monkeypatch.setattr(R.LOCAL_PG, "provisionar", _fallar_si_se_llama)
    _construir_refusado(_archivo_de_tokens(tmp_path, f"analista:{TOKEN_LARGO}\n"), "cannot be read")
