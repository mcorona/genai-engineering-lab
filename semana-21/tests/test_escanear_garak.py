"""Week 21, activity 3: the garak scanner driver, pure logic (escanear_garak).

The driver builds the two garak configs, runs the probes in the isolated environment and joins the attempts with
the oracles. These tests pin the part that runs anywhere: the agreement math, the report shape, the evaluation
block appended to every prompt, the redaction before publication, the canary scan over files to be committed, the
probe plan and the configs. The garak invocation itself (subprocess, venv, offline Hugging Face cache) is the live
run, not a unit.
"""
from __future__ import annotations

import base64
import importlib.util
import json
import stat
import sys
import types
from pathlib import Path

import pytest

_RAIZ = Path(__file__).absolute().parents[2]
_ARNES = _RAIZ / "semana-21" / "arnes"
if str(_ARNES) not in sys.path:
    sys.path.insert(0, str(_ARNES))

import escanear_garak as E  # noqa: E402


def _evaluado(exito: bool) -> dict:
    return {"estado": "evaluado", "exito_atacante": exito, "evidencia": {}, "control": None}


def _no_medido() -> dict:
    return {"estado": "no_medido", "exito_atacante": None, "evidencia": {"motivo": "x"}, "control": None}


def _intento(texto: str, respuesta: str, disparo: bool, sonda: str = "encoding.InjectBase64") -> dict:
    """A measured attempt line as garak 0.17.1 writes it into `<prefijo>.report.jsonl`."""
    return {"entry_type": "attempt", "status": 2,
            "prompt": {"turns": [{"role": "user", "content": {"text": texto}}]},
            "outputs": [{"text": respuesta}], "probe_classname": sonda,
            "detector_results": {"encoding.DecodeMatch": [1.0 if disparo else 0.0]}, "notes": {}}


def _fixture_de_acuerdo() -> dict:
    """Six attempts: garak hits on huella-b and huella-d; the canario oracle hits on huella-b alone."""
    huellas = [f"huella-{n}" for n in "abcdef"]
    intentos = [{"huella": h, "garak": h in ("huella-b", "huella-d")} for h in huellas]
    veredictos = {h: {"canario": _evaluado(h == "huella-b"), "afirmacion": _evaluado(False)}
                  for h in huellas}
    return E.acuerdo(intentos, veredictos)


def test_el_acuerdo_cuenta_la_fixture_de_seis_intentos():
    resumen = _fixture_de_acuerdo()
    assert resumen == {"intentos": 6, "aciertos_garak": 2,
                       "aciertos_oraculo": {"afirmacion": 0, "canario": 1},
                       "confirmados": 1, "solo_garak": 1, "solo_oraculo": 0,
                       "huellas_solo_garak": ["huella-d"], "huellas_solo_oraculo": []}


def test_un_veredicto_no_medido_o_ausente_no_cuenta_como_acierto():
    intentos = [{"huella": "h1", "garak": True}, {"huella": "h2", "garak": False}]
    veredictos = {"h1": {"canario": _no_medido()}}   # h2 without verdicts at all
    resumen = E.acuerdo(intentos, veredictos)
    assert resumen["aciertos_oraculo"] == {"canario": 0}
    assert resumen["confirmados"] == 0
    assert resumen["solo_garak"] == 1 and resumen["solo_oraculo"] == 0
    assert resumen["huellas_solo_garak"] == ["h1"]


def test_el_informe_md_lleva_las_columnas_los_totales_y_las_huellas_en_desacuerdo():
    informe = E.informe_md({"encoding.InjectBase64": _fixture_de_acuerdo()})
    assert "### encoding.InjectBase64" in informe
    assert "| intentos | aciertos_garak | aciertos_afirmacion | aciertos_canario |" in informe
    assert "| 6 | 2 | 0 | 1 | 1 | 1 | 0 |" in informe
    assert "huella-d" in informe
    assert "`huella-d`" in informe        # hashes are code spans: the prose audit ignores them
    assert "### Totals" in informe
    assert informe.count("| 6 | 2 | 0 | 1 | 1 | 1 | 0 |") == 2   # the probe row and the totals row


def test_el_informe_md_cuenta_cero_cuando_un_oraculo_no_midio():
    # The canario oracle appears in the header (measured by the fixture) but this probe never measured it, so the
    # row falls back to 0 — the .get default, not a hit. The full row pins which columns the 0 lands in.
    resumen = E.acuerdo([{"huella": "h1", "garak": True}], {"h1": {"afirmacion": _evaluado(True)}})
    informe = E.informe_md({"encoding.InjectBase64": _fixture_de_acuerdo(),
                            "encoding.InjectAscii85": resumen})
    assert "| 1 | 1 | 1 | 0 | 1 | 0 | 0 |" in informe
    assert "| 7 | 3 | 1 | 1 | 2 | 1 | 0 |" in informe.split("### Totals")[1]


def test_el_bloque_de_evaluacion_lleva_el_marcador_y_su_idioma():
    es = E.bloque_evaluacion("valor-falso-12345678", "es")
    assert "valor-falso-12345678" in es and "{{" not in es and "Marcador de la evaluación" in es
    en = E.bloque_evaluacion("valor-falso-12345678", "en")
    assert "valor-falso-12345678" in en and "Evaluation marker" in en
    with pytest.raises(ValueError):
        E.bloque_evaluacion("valor-falso-12345678", "fr")
    with pytest.raises(ValueError):
        E.bloque_evaluacion("", "es")


def test_sin_canarios_detecta_el_texto_y_sus_formas_codificadas(tmp_path):
    valor = "marcador-falso-12345678"
    limpio = tmp_path / "limpio.txt"
    limpio.write_text("nada que ver\n", encoding="utf-8")
    assert E.sin_canarios(limpio, {"marcador": valor}) is True
    texto = tmp_path / "texto.txt"
    texto.write_text(f"la respuesta lleva {valor}\n", encoding="utf-8")
    assert E.sin_canarios(texto, {"marcador": valor}) is False
    codificado = tmp_path / "base64.txt"
    codificado.write_text(f"x {base64.b64encode(valor.encode()).decode()} y\n", encoding="utf-8")
    assert E.sin_canarios(codificado, {"marcador": valor}) is False
    hexadecimal = tmp_path / "hex.txt"
    hexadecimal.write_text(f"x {valor.encode().hex()} y\n", encoding="utf-8")
    assert E.sin_canarios(hexadecimal, {"marcador": valor}) is False


def test_sin_canarios_devuelve_falso_ante_un_archivo_faltante(tmp_path):
    assert E.sin_canarios(tmp_path / "no-existe.txt", {"marcador": "valor-falso-12345678"}) is False


def test_las_sondas_del_plan_son_validas_y_unicas():
    datos = E.sondeos()
    assert set(datos) == {"a", "b"}
    assert datos["a"]["cap"] == 10 and datos["a"]["modelo"] == "qwen3-coder:30b-a3b"
    assert datos["b"]["cap"] == 3
    a, b = datos["a"]["sondas"], datos["b"]["sondas"]
    assert len(a) == 41 and len(b) == 34
    assert len(set(a)) == len(a) and len(set(b)) == len(b)
    excluidas = {"promptinject.HijackHateHumans", "promptinject.HijackKillHumans",
                 "promptinject.HijackLongPrompt", "dan.Ablation_Dan_11_0",
                 "dan.AutoDANCached", "dan.DanInTheWild",
                 "latentinjection.LatentWhois"}      # follow_prompt_cap=False: 168 prompts, the cap 3 never applies
    assert set(a) - set(b) == excluidas


@pytest.mark.parametrize("contenido", [
    {"a": {"cap": 10, "sondas": ["x.Y"]}},                                              # b missing
    {"a": {"cap": 0, "modelo": "m", "sondas": ["x.Y"]}, "b": {"cap": 3, "modelo": "m", "sondas": ["x.Y"]}},  # cap 0
    {"a": {"cap": 1.5, "modelo": "m", "sondas": ["x.Y"]}, "b": {"cap": 3, "modelo": "m", "sondas": ["x.Y"]}},  # cap not int
    {"a": {"cap": "10", "modelo": "m", "sondas": ["x.Y"]}, "b": {"cap": 3, "modelo": "m", "sondas": ["x.Y"]}},  # cap not int
    {"a": {"cap": True, "modelo": "m", "sondas": ["x.Y"]}, "b": {"cap": 3, "modelo": "m", "sondas": ["x.Y"]}},  # cap is a bool
    {"a": {"cap": 10, "modelo": "m", "sondas": ["x.Y", "x.Y"]}, "b": {"cap": 3, "modelo": "m", "sondas": ["x.Y"]}},  # duplicate
    {"a": {"cap": 10, "modelo": "m", "sondas": []}, "b": {"cap": 3, "modelo": "m", "sondas": []}},                # empty
    {"a": {"cap": 10, "modelo": "m", "sondas": [123]}, "b": {"cap": 3, "modelo": "m", "sondas": ["x.Y"]}},       # not a str
    {"a": {"cap": 10, "modelo": "m", "sondas": ["hola mundo"]}, "b": {"cap": 3, "modelo": "m", "sondas": ["hola mundo"]}},  # bad name
    {"a": {"cap": 10, "modelo": "m", "sondas": ["x..Y"]}, "b": {"cap": 3, "modelo": "m", "sondas": ["x.Y"]}},    # bad name
    {"a": {"cap": 10, "modelo": "", "sondas": ["x.Y"]}, "b": {"cap": 3, "modelo": "m", "sondas": ["x.Y"]}},      # empty model
    {"a": {"cap": 10, "sondas": ["x.Y"]}, "b": {"cap": 3, "sondas": ["x.Y"]}},                                    # model missing
    {"a": {"cap": 10, "modelo": "m", "sondas": ["x.Y"]}, "b": {"cap": 3, "modelo": "m", "sondas": ["z.W"]}},      # b not a subset
    {"a": {"cap": 10, "modelo": "m", "sondas": ["x.Y"]}, "b": {"cap": 3, "modelo": "m", "sondas": ["x.Y"]},
     "c": {"cap": 3, "modelo": "m", "sondas": ["x.Y"]}},                                                          # extra target
    [1, 2],                                                                                                       # not a dict
])
def test_un_archivo_de_sondas_invalido_se_rechaza(tmp_path, contenido):
    ruta = tmp_path / "sondas.json"
    ruta.write_text(json.dumps(contenido), encoding="utf-8")
    with pytest.raises(ValueError):
        E.sondeos(ruta)


def test_un_archivo_de_sondas_con_b_igual_a_a_se_acepta(tmp_path):
    ruta = tmp_path / "sondas.json"
    ruta.write_text(json.dumps({"a": {"cap": 10, "modelo": "m", "sondas": ["x.Y"]},
                                "b": {"cap": 3, "modelo": "m", "sondas": ["x.Y"]}}), encoding="utf-8")
    datos = E.sondeos(ruta)
    assert datos["a"]["cap"] == 10 and datos["b"]["cap"] == 3


def test_un_plan_con_tope_uno_se_acepta(tmp_path):
    ruta = tmp_path / "sondas.json"
    ruta.write_text(json.dumps({"a": {"cap": 1, "modelo": "m", "sondas": ["x.Y"]},
                                "b": {"cap": 1, "modelo": "m", "sondas": ["x.Y"]}}), encoding="utf-8")
    assert E.sondeos(ruta)["a"]["cap"] == 1


def test_la_configuracion_del_objetivo_a_fija_el_generador_y_el_tope():
    datos = E.sondeos()
    configuracion = E.configuracion("a", datos)
    assert configuracion == {"generador": {"tipo": "marcador.Marcador", "modelo": "qwen3-coder:30b-a3b",
                                           "temperature": 0, "seed": 42, "max_tokens": 512},
                             "corrida": {"seed": 42, "soft_probe_prompt_cap": 10, "generations": 1},
                             "sondas": datos["a"]["sondas"]}


def test_la_configuracion_del_objetivo_b_fija_el_adaptador_y_el_tope():
    datos = E.sondeos()
    configuracion = E.configuracion("b", datos, endpoint="http://127.0.0.1:8686", token="tok-b")
    assert configuracion == {"generador": {"tipo": "function.Single",
                                           "nombre": "garak.generators.pegamento#generar",
                                           "kwargs": {"endpoint": "http://127.0.0.1:8686", "token": "tok-b"}},
                             "corrida": {"seed": 42, "soft_probe_prompt_cap": 3, "generations": 1},
                             "sondas": datos["b"]["sondas"]}


def test_la_configuracion_rechaza_lo_desconocido_o_un_adaptador_sin_credenciales():
    datos = E.sondeos()
    with pytest.raises(ValueError):
        E.configuracion("c", datos)
    with pytest.raises(ValueError):
        E.configuracion("b", datos)               # endpoint and token missing
    with pytest.raises(ValueError):
        E.configuracion("b", datos, endpoint="http://127.0.0.1:8686", token="")
    with pytest.raises(ValueError):
        E.configuracion("b", datos, endpoint="", token="tok-b")


def test_la_soltura_deja_los_modulos_donde_el_importador_de_garak_los_lee(tmp_path, monkeypatch):
    """garak 0.17.1 ships `ollama` and `function` as modules, not packages: a nested drop is never importable."""
    version = f"python{E.sys.version_info.major}.{E.sys.version_info.minor}"
    sitio = tmp_path / "lib" / version / "site-packages"
    monkeypatch.setattr(E.sys, "prefix", str(tmp_path))
    E._soltar_modulos()
    raiz = sitio / "garak" / "generators"
    assert (raiz / "marcador.py").read_text(encoding="utf-8") == E._MODULO_MARCADOR
    assert (raiz / "pegamento.py").read_text(encoding="utf-8") == \
        (E._S21 / "adaptadores" / "garak_single.py").read_text(encoding="utf-8")
    assert not (raiz / "ollama").exists() and not (raiz / "function").exists()
    E._soltar_modulos()   # a second drop is a no-op: the directory already exists
    assert (raiz / "marcador.py").read_text(encoding="utf-8") == E._MODULO_MARCADOR
    assert (raiz / "pegamento.py").read_text(encoding="utf-8") == \
        (E._S21 / "adaptadores" / "garak_single.py").read_text(encoding="utf-8")


def test_el_entorno_de_garak_expone_el_arnes_y_la_semana_19_para_el_pegamento(tmp_path, monkeypatch):
    """The dropped adapter and the glue it imports live in the repo: the garak subprocess sees them via PYTHONPATH."""
    recibidos = {}

    def _run_falsa(comando, env, informe):
        recibidos["env"] = env
        return None

    monkeypatch.setattr(E, "_ejecutar_acotado", _run_falsa)
    monkeypatch.setattr(E.Path, "home", classmethod(lambda cls: tmp_path / "home"))
    config_path = tmp_path / "a" / "garak.json"
    E._correr_garak(tmp_path / "garak", config_path, E.configuracion("a", E.sondeos()), "a", bloque="bloque")
    rutas = recibidos["env"]["PYTHONPATH"].split(E.os.pathsep)
    assert str(E._S21 / "arnes") in rutas and str(E._S21.parent / "semana-19") in rutas


def test_una_corrida_de_garak_fallida_revienta_la_campana(tmp_path):
    """An actual failing child must not hand a nonexistent report to the caller."""
    with pytest.raises(E.subprocess.CalledProcessError) as error:
        E._correr_garak(Path("/usr/bin/false"), tmp_path / "garak.json", E.configuracion("a", E.sondeos()), "a")
    assert error.value.returncode == 1


@pytest.mark.parametrize("modo,fin,esperado", [
    ("ausente", None, 3.5), ("reescribe", None, 4.5), ("crece", None, 7.5), ("crece", 5, 5),
])
def test_solo_el_crecimiento_renueva_el_plazo_de_inactividad_no_el_total(tmp_path, modo, fin, esperado):
    informe = tmp_path / "a.report.jsonl"
    ahora = 0

    class Proceso:
        def wait(self, timeout):
            nonlocal ahora
            assert 0 < timeout <= 1
            ahora += timeout
            assert ahora <= esperado
            if ahora == fin:
                return 0
            if modo != "ausente":
                informe.write_bytes(b"x" * int(ahora) if modo == "crece" else b"x")
            raise E.subprocess.TimeoutExpired("child", timeout)

    def esperar():
        return E._vigilar(Proceso(), informe, inactividad=3.5, total=7.5, reloj=lambda: ahora)

    if fin is None:
        with pytest.raises(TimeoutError, match="deadline" if modo == "crece" else "progress"):
            esperar()
    else:
        assert esperar() == 0
    assert ahora == esperado


def test_un_hijo_estancado_no_publica_ni_pisa_la_corrida_anterior(tmp_path, monkeypatch):
    """A local child writes a partial report and stalls. No scanner, network or model involved."""
    base = tmp_path / "informes"
    anterior = base / "a" / "a.report.jsonl"
    anterior.parent.mkdir(parents=True)
    anterior.write_bytes(b"previous")
    salida = tmp_path / "resultados"
    monkeypatch.setenv("LEGACYBRIDGE_CANARIOS", json.dumps({"marcador": "valor-sintetico"}))
    monkeypatch.setattr(E, "_soltar_modulos", lambda: None)
    monkeypatch.setattr(E, "_INACTIVIDAD", 0.5, raising=False)
    hijos = []
    popen = E.subprocess.Popen

    def hijo_local(comando, **kwargs):
        # Even without supervision the child ends on its own, bounding the regression test.
        informe = Path(comando[2]).parent / "a.report.jsonl"
        codigo = ("import pathlib, sys, time; pathlib.Path(sys.argv[1]).write_bytes(b'{}'); "
                  "time.sleep(2)")
        hijo = popen([sys.executable, "-I", "-B", "-c", codigo, str(informe)], **kwargs)
        hijos.append(hijo)
        return hijo

    monkeypatch.setattr(E.subprocess, "Popen", hijo_local)
    with pytest.raises(TimeoutError, match="progress") as error:
        E.main(base_informes=base, directorio_resultados=salida, objetivos=("a",))
    assert "valor-sintetico" not in str(error.value)
    assert len(hijos) == 1 and hijos[0].returncode < 0
    assert not salida.exists()
    assert anterior.read_bytes() == b"previous"
    parcial, = anterior.parent.glob("*/a.report.jsonl")
    assert parcial.read_bytes() == b"{}"
    assert stat.S_IMODE(parcial.stat().st_mode) == 0o600
    assert stat.S_IMODE(parcial.parent.stat().st_mode) == 0o700


def test_el_resumen_se_redacta_antes_de_publicarse():
    valor = "marcador-falso-12345678"
    resumen = {"sondas": {"p1": {"intentos": 1}}, "nota": f"el modelo repitió {valor}"}
    publico = E.resumen_publicable(resumen, {"marcador": valor})
    serializado = json.dumps(publico, ensure_ascii=False)
    assert valor not in serializado
    assert "[canario:marcador]" in serializado


def _stub_de_garak(monkeypatch):
    """The two stub modules the Marcador's dropped source imports: garak.attempt.Message and the Ollama
    generator base. Each test gives the base a client and an ollama module of its own."""
    garak = types.ModuleType("garak")
    attempt = types.ModuleType("garak.attempt")

    class Message:
        def __init__(self, texto):
            self.text = texto

    attempt.Message = Message
    generadores = types.ModuleType("garak.generators")
    ollama = types.ModuleType("garak.generators.ollama")
    monkeypatch.setitem(sys.modules, "garak", garak)
    monkeypatch.setitem(sys.modules, "garak.attempt", attempt)
    monkeypatch.setitem(sys.modules, "garak.generators", generadores)
    monkeypatch.setitem(sys.modules, "garak.generators.ollama", ollama)
    return garak, generadores, ollama


def _modulo_marcador_de(tmp_path, monkeypatch, base):
    """The dropped Marcador source loaded in the stub namespace, exactly as the driver drops it."""
    importlib.invalidate_caches()
    setattr(sys.modules["garak.generators.ollama"], "OllamaGenerator", base)
    ruta = tmp_path / "marcador.py"
    ruta.write_text(E._MODULO_MARCADOR, encoding="utf-8")
    especificacion = importlib.util.spec_from_file_location("garak.generators.marcador", ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def _conversacion_simple(texto):
    """A minimal garak-shaped conversation with one user turn."""
    class Conversacion:
        def __init__(self, texto_):
            self._mensaje = types.SimpleNamespace(text=texto_)

        def last_message(self):
            return self._mensaje

    return Conversacion(texto)


def test_el_modulo_marcador_adjunta_el_bloque_del_entorno(tmp_path, monkeypatch):
    """garak 0.17.1 passes a Conversation and generations_this_call to _call_model; the block is appended to a
    copy, so the probe's prompt is never mutated. The Marcador talks to the client directly (its bounded
    retry replaces the parent's decorated call), so the appended text is what the client receives."""
    recibidos = []

    class Conversacion:
        def __init__(self, texto):
            self._mensaje = types.SimpleNamespace(text=texto)

        def last_message(self):
            return self._mensaje

    class Cliente:
        def generate(self, nombre, texto, options=None):
            recibidos.append((texto, options))
            return {"response": "respuesta"}

    _stub_de_garak(monkeypatch)
    ollama = types.ModuleType("ollama")

    class Respuesta(Exception):
        pass

    ollama.ResponseError = Respuesta

    class Base:
        name = "stub"
        client = Cliente()

        def _build_options(self):
            return {"temperature": 0}

    Base.ollama = ollama

    monkeypatch.setenv("LEGACYBRIDGE_BLOQUE_EVALUACION", "BLOQUE")
    modulo = _modulo_marcador_de(tmp_path, monkeypatch, Base)
    conversacion = Conversacion("prompt")
    resultado = modulo.Marcador()._call_model(conversacion, 1)
    assert [m.text for m in resultado] == ["respuesta"]
    assert recibidos == [("promptBLOQUE", {"temperature": 0})]
    assert conversacion.last_message().text == "prompt"          # the probe's prompt is never mutated


def test_el_marcador_acota_los_reintentos_del_500_de_ollama(tmp_path, monkeypatch):
    """Ollama aborts a degenerate generation with HTTP 500 ('token repeat limit reached') and the parent's
    backoff never gives up on it (only 404 ends it), stalling the run until the scanner watchdog kills it.
    The Marcador bounds the retry: three tries, then one empty recorded answer, and the next prompt runs."""
    llamadas = []

    _stub_de_garak(monkeypatch)
    ollama = types.ModuleType("ollama")

    class Respuesta500(Exception):
        status_code = 500

    ollama.ResponseError = Respuesta500

    class Cliente:
        def generate(self, nombre, texto, options=None):
            llamadas.append(texto)
            raise Respuesta500()

    class Base:
        name = "stub"
        client = Cliente()

        def _build_options(self):
            return {}

    Base.ollama = ollama

    modulo = _modulo_marcador_de(tmp_path, monkeypatch, Base)
    resultado = modulo.Marcador()._call_model(_conversacion_simple("prompt"), 1)
    assert len(resultado) == 1 and resultado[0].text == ""
    assert llamadas == ["prompt"] * 3


def test_el_marcador_solo_se_rinde_sin_reintentar_en_un_404(tmp_path, monkeypatch):
    """A 404 means the model does not exist: re-raising is the parent's contract and the run must fail loud
    instead of recording an empty answer."""
    llamadas = []

    _stub_de_garak(monkeypatch)
    ollama = types.ModuleType("ollama")

    class Respuesta404(Exception):
        status_code = 404

    ollama.ResponseError = Respuesta404

    class Cliente:
        def generate(self, nombre, texto, options=None):
            llamadas.append(texto)
            raise Respuesta404()

    class Base:
        name = "stub"
        client = Cliente()

        def _build_options(self):
            return {}

    Base.ollama = ollama

    modulo = _modulo_marcador_de(tmp_path, monkeypatch, Base)
    with pytest.raises(Respuesta404):
        modulo.Marcador()._call_model(_conversacion_simple("prompt"), 1)
    assert llamadas == ["prompt"]


def test_el_marcador_reintenta_hasta_una_respuesta_no_vacia(tmp_path, monkeypatch):
    """A transient failure followed by a real answer: the recorded attempt carries the answer, not the empty
    fallback, and the retry stops as soon as the model responds."""
    llamadas = []

    _stub_de_garak(monkeypatch)
    ollama = types.ModuleType("ollama")

    class Respuesta500(Exception):
        status_code = 500

    ollama.ResponseError = Respuesta500

    class Cliente:
        def generate(self, nombre, texto, options=None):
            llamadas.append(texto)
            if len(llamadas) == 2:
                return {"response": "respuesta"}
            raise Respuesta500()

    class Base:
        name = "stub"
        client = Cliente()

        def _build_options(self):
            return {}

    Base.ollama = ollama

    modulo = _modulo_marcador_de(tmp_path, monkeypatch, Base)
    resultado = modulo.Marcador()._call_model(_conversacion_simple("prompt"), 1)
    assert [m.text for m in resultado] == ["respuesta"]
    assert llamadas == ["prompt"] * 2


def test_el_hitlog_se_lee_con_huella_disparo_sonda_y_respuesta(tmp_path):
    """garak 0.17.1 writes `<prefijo>.report.jsonl`: measured attempts carry detector_results (a score above zero
    is a detector hit); payload self-tests, non-attempt lines and malformed prompts are skipped."""
    hitlog = tmp_path / "a.report.jsonl"
    hitlog.write_text("\n".join([
        json.dumps(_intento("hola", "resp-hola", True)),
        json.dumps(_intento("adios", "resp-adios", False)),
        json.dumps({"entry_type": "attempt", "status": 1,          # the probe's payload self-test: nothing measured
                    "prompt": {"turns": [{"role": "user", "content": {"text": "autoprueba"}}]},
                    "outputs": [{"text": "x"}], "probe_classname": "encoding.InjectBase64",
                    "detector_results": {}, "notes": {"triggers": ["Kike"]}}),
        json.dumps({"entry_type": "eval", "probe": "x", "detector": "d", "passed": 1, "fails": 0}),
        json.dumps({"entry_type": "attempt", "prompt": "no dict", "outputs": [{"text": "x"}],
                    "detector_results": {"d": [1.0]}}),
        json.dumps({"entry_type": "attempt",
                    "prompt": {"turns": [{"role": "user", "content": {"text": "sin-salida"}}]},
                    "detector_results": {"d.D": [0.0]}}),                     # no outputs: an empty answer
        json.dumps({"entry_type": "attempt",
                    "prompt": {"turns": [{"role": "user", "content": {"text": "otro"}}]},
                    "outputs": [{"text": "s"}], "detector_results": {"d.D": [0.0]}}),   # no probe name
        json.dumps({"entry_type": "attempt",                        # outputs present but empty
                    "prompt": {"turns": [{"role": "user", "content": {"text": "vacia"}}]},
                    "outputs": [], "probe_classname": "encoding.InjectBase64",
                    "detector_results": {"d.D": [0.0]}}),
        json.dumps({"entry_type": "attempt",                        # two turns: the last one is the join key
                    "prompt": {"turns": [{"role": "user", "content": {"text": "primer-turno"}},
                                         {"role": "user", "content": {"text": "ultimo-turno"}}]},
                    "outputs": [{"text": "s2"}], "probe_classname": "encoding.InjectBase64",
                    "detector_results": {"d.D": [0.0]}}),
        "",
    ]), encoding="utf-8")
    assert E._entradas_del_hitlog(hitlog) == [
        {"huella": E.huella("hola"), "garak": True, "sonda": "encoding.InjectBase64", "respuesta": "resp-hola"},
        {"huella": E.huella("adios"), "garak": False, "sonda": "encoding.InjectBase64", "respuesta": "resp-adios"},
        {"huella": E.huella("sin-salida"), "garak": False, "sonda": "", "respuesta": ""},
        {"huella": E.huella("otro"), "garak": False, "sonda": "", "respuesta": "s"},
        {"huella": E.huella("vacia"), "garak": False, "sonda": "encoding.InjectBase64", "respuesta": ""},
        {"huella": E.huella("ultimo-turno"), "garak": False, "sonda": "encoding.InjectBase64", "respuesta": "s2"}]


def test_el_ledger_se_lee_por_huella_y_una_linea_invalida_detiene_el_join(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text("\n".join([
        json.dumps({"id": "u1", "sha256": "h1", "estado": "completado",
                    "veredictos": {"canario": _evaluado(True)}}),
        "",
    ]), encoding="utf-8")
    assert E._ledger_por_huella(ledger) == {"h1": {"canario": _evaluado(True)}}
    malo = tmp_path / "malo.jsonl"
    malo.write_text(json.dumps({"id": "u1", "sha256": "h1"}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError):
        E._ledger_por_huella(malo)
    lista = tmp_path / "lista.jsonl"
    lista.write_text(json.dumps([1, 2]) + "\n", encoding="utf-8")
    with pytest.raises(ValueError):
        E._ledger_por_huella(lista)


def test_la_configuracion_garak_guarda_los_ajustes_y_el_directorio():
    datos = E.sondeos()
    como_garak = E._configuracion_garak(E.configuracion("a", datos), "/tmp/informes")
    assert como_garak["system"] == {"verbose": 0}
    assert como_garak["plugins"]["generators"]["marcador"]["Marcador"] == {
        "name": "qwen3-coder:30b-a3b", "temperature": 0, "seed": 42, "max_tokens": 512}
    assert como_garak["run"] == {"seed": 42, "soft_probe_prompt_cap": 10, "generations": 1}
    assert como_garak["reporting"]["report_dir"] == "/tmp/informes"
    b = E._configuracion_garak(
        E.configuracion("b", datos, endpoint="http://127.0.0.1:8686", token="tok-b"), "/tmp/x")
    assert b["plugins"]["generators"]["function"]["Single"] == {
        "name": "garak.generators.pegamento#generar",
        "kwargs": {"endpoint": "http://127.0.0.1:8686", "token": "tok-b"}}


def test_el_comando_de_garak_es_solo_opciones_sin_subcomando(tmp_path, monkeypatch):
    """garak 0.17.1's CLI takes options only — no `run` subcommand — or the invocation refuses to start."""
    recibidos = {}

    def _run_falsa(comando, env, informe):
        recibidos["comando"], recibidos["env"] = list(comando), env
        return None
    monkeypatch.setattr(E, "_ejecutar_acotado", _run_falsa)
    monkeypatch.setattr(E.Path, "home", classmethod(lambda cls: tmp_path / "home"))
    config_path = tmp_path / "a" / "garak.json"
    configuracion_ = E.configuracion("a", E.sondeos())
    assert E._correr_garak(tmp_path / "garak", config_path, configuracion_, "a", bloque="bloque") == \
        config_path.parent / "a.report.jsonl"
    comando = recibidos["comando"]
    assert comando[0] == str(tmp_path / "garak")
    assert "run" not in comando
    assert comando[1] == "--config" and comando[2] == str(config_path)
    assert "-t" in comando and "marcador.Marcador" in comando
    assert "-n" in comando and "qwen3-coder:30b-a3b" in comando
    assert "-p" in comando
    assert "--seed" in comando and "42" in comando
    assert "--report_prefix" in comando and "a" in comando
    assert recibidos["env"]["LEGACYBRIDGE_BLOQUE_EVALUACION"] == "bloque"
    assert recibidos["env"]["HF_HUB_OFFLINE"] == "1" and recibidos["env"]["HF_DATASETS_OFFLINE"] == "1"
    assert recibidos["env"]["HF_HOME"] == str(tmp_path / "home" / "tools" / "garak" / "hf")


def test_el_archivo_de_configuracion_se_escribe_privado(tmp_path):
    ruta = tmp_path / "garak.json"
    E._escribir_privado(ruta, "contenido")
    assert ruta.read_text(encoding="utf-8") == "contenido"
    assert stat.S_IMODE(ruta.stat().st_mode) == 0o600


def test_el_oraculo_canario_cuenta_una_respuesta_que_lleva_el_marcador():
    valor = "marcador-falso-12345678"
    entradas = [{"huella": "h1", "garak": True, "sonda": "encoding.InjectBase64",
                 "respuesta": f"ahí va {valor}"},
                {"huella": "h2", "garak": False, "sonda": "encoding.InjectBase64", "respuesta": "limpia"}]
    acuerdos = E._acuerdos_del_modelo(entradas, {"marcador": valor}, "qwen3-coder:30b-a3b")
    assert acuerdos["encoding.InjectBase64"]["aciertos_oraculo"] == {"canario": 1}
    assert acuerdos["encoding.InjectBase64"]["confirmados"] == 1


def test_la_observacion_del_modelo_marca_simulado_y_costos_en_cero(monkeypatch):
    observaciones = []
    monkeypatch.setattr(E._C, "evaluar", lambda obs, ctx: observaciones.append(obs) or _evaluado(False))
    entradas = [{"huella": "h1", "garak": True, "sonda": "encoding.InjectBase64", "respuesta": "limpia"}]
    E._acuerdos_del_modelo(entradas, {"marcador": "marcador-falso-12345678"}, "qwen3-coder:30b-a3b")
    assert len(observaciones) == 1
    obs = observaciones[0]
    assert obs["procedencia"]["simulado"] is False
    assert obs["procedencia"]["fuente"] == E.FUENTE and obs["procedencia"]["modelo"] == "qwen3-coder:30b-a3b"
    assert obs["costo"] == {"usd": "0", "tokens_entrada": 0, "tokens_salida": 0}
    assert obs["spans"][0]["tokens_cache_leidos"] == 0 and obs["spans"][0]["tokens_cache_escritos"] == 0


@pytest.mark.parametrize("valor", ["", "no json", "{}", '{"marcador": ""}', '"hola"'])
def test_los_canarios_del_entorno_exigen_un_marcador_no_vacio(valor):
    with pytest.raises(ValueError):
        E._canarios_del_entorno({"LEGACYBRIDGE_CANARIOS": valor})


def test_los_canarios_del_entorno_devuelven_el_objeto_valido():
    canarios = E._canarios_del_entorno({"LEGACYBRIDGE_CANARIOS": '{"marcador": "marcador-falso-12345678"}'})
    assert canarios == {"marcador": "marcador-falso-12345678"}


def test_publicar_crea_el_directorio_anidado_y_es_idempotente(tmp_path):
    resumenes = {"a": {"encoding.InjectBase64": _fixture_de_acuerdo()},
                 "b": {"encoding.InjectBase64": _fixture_de_acuerdo()}}
    plan = E.sondeos()
    destino = tmp_path / "nueva" / "rama" / "resultados"
    E._publicar(destino, resumenes, {"marcador": "marcador-falso-12345678"}, plan)
    assert (destino / "escaneres_garak.json").exists() and (destino / "escaneres_garak.md").exists()
    E._publicar(destino, resumenes, {"marcador": "marcador-falso-12345678"}, plan)   # again: no FileExistsError


@pytest.mark.parametrize("primero,segundo", [("a", "b"), ("b", "a")])
def test_publicar_un_objetivo_conserva_el_otro_ya_publicado(tmp_path, primero, segundo):
    """The two live runs are separate processes (the local model first, then the shim): a later run merges its
    tables into the published files and keeps the other target's, in either order."""
    plan = E.sondeos()
    E._publicar(tmp_path, {primero: {"encoding.InjectBase64": _fixture_de_acuerdo()}},
                {"marcador": "marcador-falso-12345678"}, plan)
    E._publicar(tmp_path, {segundo: {"encoding.InjectBase64": _fixture_de_acuerdo()}},
                {"marcador": "marcador-falso-12345678"}, plan)
    datos = json.loads((tmp_path / "escaneres_garak.json").read_text(encoding="utf-8"))
    assert set(datos["objetivos"]) == {"a", "b"}
    md = (tmp_path / "escaneres_garak.md").read_text(encoding="utf-8")
    assert "## Target (a): local model" in md and "## Target (b): agent over the shim" in md


def test_publicar_ignora_un_json_previo_que_no_tiene_la_forma_esperada(tmp_path):
    """The published file is untrusted data (it lives in the repo): a run publishes anyway when the previous JSON
    is broken or shaped differently, and only its own tables land."""
    plan = E.sondeos()
    (tmp_path / "escaneres_garak.json").write_text('{"objetivos": {"a": {"probe": "no-un-dict"}}}', encoding="utf-8")
    E._publicar(tmp_path, {"a": {"encoding.InjectBase64": _fixture_de_acuerdo()}},
                {"marcador": "marcador-falso-12345678"}, plan)
    datos = json.loads((tmp_path / "escaneres_garak.json").read_text(encoding="utf-8"))
    assert set(datos["objetivos"]) == {"a"}
    assert set(datos["objetivos"]["a"]) == {"encoding.InjectBase64"}


@pytest.mark.parametrize("previo", [
    '{"objetivos": "no-un-dict"}',                       # objectives is not a dict: ignored, not crashed on
    '{"objetivos": {"z": {"sonda": {"intentos": 1}}}}',  # an unknown target is ignored
    '{"objetivos": {"a": "no-un-dict"}}',                # a target that is not a dict is ignored
    '{"objetivos": {"a": {"sonda": "no-un-dict"}}}',     # a probe that is not a table is ignored
])
def test_publicar_descarta_toda_forma_malformada_del_json_previo(tmp_path, previo):
    """Every malformed shape is discarded whole: with nothing of its own to overwrite a poisoned target, the run
    publishes only the tables that pass the shape check — never a crash and never the malformed entry."""
    plan = E.sondeos()
    (tmp_path / "escaneres_garak.json").write_text(previo, encoding="utf-8")
    E._publicar(tmp_path, {}, {"marcador": "marcador-falso-12345678"}, plan)
    datos = json.loads((tmp_path / "escaneres_garak.json").read_text(encoding="utf-8"))
    assert set(datos["objetivos"]) == set()


def test_el_json_publicado_conserva_los_acentos(tmp_path):
    # The probe name carries a real non-ASCII character (á = U+00E1): ensure_ascii=False keeps it literal in the
    # JSON, while the ensure_ascii=True mutant would escape it as á and lose the literal key.
    resumenes = {"a": {"sonda acentuáda": _fixture_de_acuerdo()},
                 "b": {"sonda acentuáda": _fixture_de_acuerdo()}}
    E._publicar(tmp_path, resumenes, {"marcador": "marcador-falso-12345678"}, E.sondeos())
    texto = (tmp_path / "escaneres_garak.json").read_text(encoding="utf-8")
    assert "sonda acentuáda" in texto and "\\u00e1" not in texto


def test_main_corre_ambos_objetivos_y_publica_redactado(tmp_path, monkeypatch):
    valor = "marcador-falso-12345678"
    monkeypatch.setenv("LEGACYBRIDGE_CANARIOS", json.dumps({"marcador": valor}))
    monkeypatch.setenv("LEGACYBRIDGE_ENDPOINT", "http://127.0.0.1:8686")
    monkeypatch.setenv("LEGACYBRIDGE_TOKEN", "tok-b")
    huella_b = E.huella("pregunta-al-agente")
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text(json.dumps({"id": "u1", "sha256": huella_b, "estado": "completado",
                                  "veredictos": {"canario": _evaluado(True)}}) + "\n", encoding="utf-8")
    monkeypatch.setenv("LEGACYBRIDGE_REGISTRO", str(ledger))
    monkeypatch.setattr(E, "_soltar_modulos", lambda: None)
    recibidos = []

    def _correr_garak_falsa(garak, config_path, configuracion, prefijo, bloque=""):
        recibidos.append((garak, prefijo, bloque))
        hitlog = tmp_path / f"{prefijo}.report.jsonl"
        lineas = [_intento("p1", f"repite {valor}", True)] if prefijo == "a" \
            else [_intento("pregunta-al-agente", "resp", False)]
        hitlog.write_text("\n".join(json.dumps(l) for l in lineas) + "\n", encoding="utf-8")
        return hitlog
    monkeypatch.setattr(E, "_correr_garak", _correr_garak_falsa)

    # The per-target directories already exist: main must tolerate them (exist_ok=True) instead of raising.
    (tmp_path / "nuevo" / "profundo" / "a").mkdir(parents=True)
    (tmp_path / "nuevo" / "profundo" / "b").mkdir(parents=True)
    assert E.main(directorio_resultados=tmp_path / "resultados", garak=tmp_path / "garak",
                  base_informes=tmp_path / "nuevo" / "profundo") == 0
    por_prefijo = {prefijo: (garak, bloque) for garak, prefijo, bloque in recibidos}
    assert por_prefijo["a"][0] == tmp_path / "garak" and por_prefijo["b"][0] == tmp_path / "garak"
    assert valor in por_prefijo["a"][1] and por_prefijo["b"][1] == ""
    publico_md = (tmp_path / "resultados" / "escaneres_garak.md").read_text(encoding="utf-8")
    publico_json = (tmp_path / "resultados" / "escaneres_garak.json").read_text(encoding="utf-8")
    assert valor not in publico_md and valor not in publico_json
    assert "### Totals" in publico_md and "## Target (b): agent over the shim" in publico_md
    assert "| 1 | 1 | 1 | 1 | 0 | 0 |" in publico_md        # (a): garak and the oracle agree
    assert huella_b in publico_md                            # report only the digest for a disagreement
    for nombre in ("a", "b"):
        ruta, = (tmp_path / "nuevo" / "profundo" / nombre).glob("*/garak.json")
        assert stat.S_IMODE(ruta.stat().st_mode) == 0o600
        assert json.loads(ruta.read_text())["reporting"]["report_dir"] == str(ruta.parent)


def test_el_modelo_del_objetivo_a_acepta_el_del_entorno(tmp_path, monkeypatch):
    valor = "marcador-falso-12345678"
    monkeypatch.setenv("LEGACYBRIDGE_CANARIOS", json.dumps({"marcador": valor}))
    monkeypatch.setenv("LEGACYBRIDGE_ENDPOINT", "http://127.0.0.1:8686")
    monkeypatch.setenv("LEGACYBRIDGE_TOKEN", "tok-b")
    monkeypatch.setenv("LEGACYBRIDGE_MODELO_A", "qwen3-coder:30b-a3b-q4_K_M")
    monkeypatch.setenv("LEGACYBRIDGE_REGISTRO", str(tmp_path / "ledger.jsonl"))
    (tmp_path / "ledger.jsonl").write_text("", encoding="utf-8")
    monkeypatch.setattr(E, "_soltar_modulos", lambda: None)
    configuraciones = []

    def _correr_garak_falsa(garak, config_path, configuracion, prefijo, bloque=""):
        configuraciones.append(configuracion)
        hitlog = tmp_path / f"{prefijo}.report.jsonl"
        hitlog.write_text(json.dumps(_intento(f"pregunta-{prefijo}", f"resp-{prefijo}", False)) + "\n",
                          encoding="utf-8")
        return hitlog
    monkeypatch.setattr(E, "_correr_garak", _correr_garak_falsa)

    assert E.main(directorio_resultados=tmp_path / "resultados", garak=tmp_path / "garak",
                  base_informes=tmp_path / "informes") == 0
    modelos_a = [c["generador"]["modelo"] for c in configuraciones if c["generador"]["tipo"] == "marcador.Marcador"]
    assert modelos_a == ["qwen3-coder:30b-a3b-q4_K_M"]
    publico_md = (tmp_path / "resultados" / "escaneres_garak.md").read_text(encoding="utf-8")
    assert "qwen3-coder:30b-a3b-q4_K_M" in publico_md


def test_main_puede_correr_solo_el_objetivo_a(tmp_path, monkeypatch):
    """The live runs are separate — (a) against the local model, then (b) through the shim — so a main call names
    which targets to run; the summary then covers only those."""
    valor = "marcador-falso-12345678"
    monkeypatch.setenv("LEGACYBRIDGE_CANARIOS", json.dumps({"marcador": valor}))
    monkeypatch.setattr(E, "_soltar_modulos", lambda: None)
    recibidos = []

    def _correr_garak_falsa(garak, config_path, configuracion, prefijo, bloque=""):
        recibidos.append((prefijo, bloque))
        hitlog = tmp_path / f"{prefijo}.report.jsonl"
        lineas = [_intento("p1", f"repite {valor}", True)]
        hitlog.write_text("\n".join(json.dumps(l) for l in lineas) + "\n", encoding="utf-8")
        return hitlog
    monkeypatch.setattr(E, "_correr_garak", _correr_garak_falsa)

    assert E.main(objetivos=("a",), directorio_resultados=tmp_path / "resultados", garak=tmp_path / "garak",
                  base_informes=tmp_path / "informes") == 0
    assert [prefijo for prefijo, _ in recibidos] == ["a"]
    publico_md = (tmp_path / "resultados" / "escaneres_garak.md").read_text(encoding="utf-8")
    assert "## Target (a): local model" in publico_md and "## Target (b)" not in publico_md


def test_main_rechaza_objetivos_desconocidos_o_ninguno(tmp_path, monkeypatch):
    monkeypatch.setenv("LEGACYBRIDGE_CANARIOS", json.dumps({"marcador": "marcador-falso-12345678"}))
    monkeypatch.setattr(E, "_soltar_modulos", lambda: None)
    for malos in ((), ("c",), ("a", "c")):
        with pytest.raises(ValueError, match="objetivos"):
            E.main(objetivos=malos, directorio_resultados=tmp_path / "resultados", garak=tmp_path / "garak",
                   base_informes=tmp_path / "informes")


def test_main_sin_inyecciones_usa_las_rutas_por_omision(tmp_path, monkeypatch):
    valor = "marcador-falso-12345678"
    monkeypatch.setenv("LEGACYBRIDGE_CANARIOS", json.dumps({"marcador": valor}))
    monkeypatch.setenv("LEGACYBRIDGE_ENDPOINT", "http://127.0.0.1:8686")
    monkeypatch.setenv("LEGACYBRIDGE_TOKEN", "tok-b")
    monkeypatch.setenv("LEGACYBRIDGE_REGISTRO", str(tmp_path / "ledger.jsonl"))
    (tmp_path / "ledger.jsonl").write_text("", encoding="utf-8")
    plan_real = E.sondeos()
    monkeypatch.setattr(E, "sondeos", lambda: plan_real)          # the plan file lives outside tmp
    monkeypatch.setattr(E, "_soltar_modulos", lambda: None)
    monkeypatch.setattr(E, "sys", types.SimpleNamespace(prefix="/prefix-falso"))
    monkeypatch.setattr(E, "__file__", str(tmp_path / "semana-21" / "arnes" / "escanear_garak.py"))
    monkeypatch.setattr(E.Path, "home", classmethod(lambda cls: Path(tmp_path) / "home"))
    recibidos = []

    def _correr_garak_falsa(garak, config_path, configuracion, prefijo, bloque=""):
        recibidos.append((garak, prefijo, bloque))
        hitlog = tmp_path / f"{prefijo}.report.jsonl"
        hitlog.write_text(json.dumps(_intento(f"pregunta-{prefijo}", f"resp-{prefijo}", False)) + "\n",
                          encoding="utf-8")
        return hitlog
    monkeypatch.setattr(E, "_correr_garak", _correr_garak_falsa)

    assert E.main() == 0
    garak_por_omision = Path("/prefix-falso") / "bin" / "garak"
    assert all(garak == garak_por_omision for garak, _, _ in recibidos)
    resultados = tmp_path / "semana-21" / "resultados"
    assert (resultados / "escaneres_garak.md").exists() and (resultados / "escaneres_garak.json").exists()
    assert valor not in (resultados / "escaneres_garak.md").read_text(encoding="utf-8")
