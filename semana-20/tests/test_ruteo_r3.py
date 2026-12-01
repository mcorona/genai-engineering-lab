"""Week 20, activity 4, R3: the free-model cascade's script (request, caps, the $0 guard, the per-task log, the report),
offline: fakes for OmniRoute and its call log, no network, no model."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

S20 = Path(__file__).absolute().parents[1]


def _cargar(nombre, ruta):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


R3 = _cargar("ruteo_r3_local", S20 / "ruteo" / "r3_local.py")

CUERPO = {"model": "claude-haiku-4-5-20251001", "max_tokens": 4000, "system": "prompt",
          "output_config": {"effort": "low"}, "tools": [{"name": "t", "input_schema": {"type": "object"}}],
          "messages": [{"role": "user", "content": "¿cuántos?"}]}
GRATIS = "nvidia/nemotron-3.5-super-vl:free"


def _respuesta(tin=1000, tout=100):
    return {"content": [{"type": "text", "text": "{}"}], "stop_reason": "end_turn",
            "usage": {"input_tokens": tin, "output_tokens": tout}}


def _entrada(modelo=GRATIS, status=200, usd=0.0, ms=900):
    return {"modelo": modelo, "status": status, "ms": ms, "usd": usd}


def _api(*, entradas=None, tope=None, bitacora=None, enviados=None, respuesta=None, combo=None):
    enviados = [] if enviados is None else enviados
    bitacora = bitacora or R3.Bitacora()
    tope = tope or R3.Tope(tokens=10**6, llamadas=100)
    api = R3.api_omniroute(lambda req: enviados.append(req) or (respuesta or _respuesta()),
                           leer=lambda desde: list(entradas if entradas is not None else [_entrada()]),
                           tope=tope, bitacora=bitacora, espera_s=0, combo=combo or R3.FREE_MIX)
    return api, enviados, bitacora, tope


# ---------------------------------------------------------------- the request

def test_the_request_goes_to_the_free_mix_combo_with_the_loops_body_minus_claude_only_fields():
    api, enviados, _, _ = _api()
    api(CUERPO)
    (req,) = enviados
    assert req["model"] == "free-mix"
    assert "output_config" not in req
    assert {k: v for k, v in req.items() if k != "model"} == {k: v for k, v in CUERPO.items()
                                                             if k not in ("model", "output_config")}


def test_the_loops_body_is_not_changed():
    api, _, _, _ = _api()
    antes = json.dumps(CUERPO, sort_keys=True)
    api(CUERPO)
    assert json.dumps(CUERPO, sort_keys=True) == antes


def test_the_combo_is_omniroutes_free_mix_with_only_free_models():
    assert R3.COMBO == "free-mix"
    assert len(R3.MODELOS_COMBO) == 6 and R3.MODELOS_COMBO[0] == GRATIS
    assert R3.GRATIS == R3.MODELOS_COMBO and all(m.endswith(":free") for m in R3.GRATIS)


# ---------------------------------------------------------------- the caps and the $0 guard

def test_the_token_cap_refuses_the_call_that_starts_past_it_and_never_reaches_omniroute():
    api, enviados, _, tope = _api(tope=R3.Tope(tokens=2000, llamadas=100), respuesta=_respuesta(1500, 500))
    api(CUERPO)
    assert tope.tokens_gastados == 2000
    with pytest.raises(R3.TopeAlcanzado):
        api(CUERPO)
    assert len(enviados) == 1


def test_the_call_cap_refuses_the_call_past_it():
    api, enviados, _, _ = _api(tope=R3.Tope(tokens=10**6, llamadas=2))
    api(CUERPO)
    api(CUERPO)
    with pytest.raises(R3.TopeAlcanzado):
        api(CUERPO)
    assert len(enviados) == 2


@pytest.mark.parametrize("entradas", [
    [_entrada(modelo="gemini-3-flash-preview")],                      # was in the combo, may charge
    [_entrada(modelo="openai/gpt-5.6-sol")],                          # not in the combo
    [_entrada(usd=0.0001)],                                           # a free model with a charge
])
def test_a_call_served_by_a_model_that_may_charge_stops_the_whole_run(entradas):
    api, enviados, bitacora, _ = _api(entradas=entradas)
    with pytest.raises(R3.Detenida):
        api(CUERPO)
    with pytest.raises(R3.Detenida):                                  # and every later call, before OmniRoute
        api(CUERPO)
    assert len(enviados) == 1 and bitacora.detenida


def test_a_charge_on_a_failed_attempt_also_stops_the_run():
    api, _, _, _ = _api(entradas=[_entrada(modelo=GRATIS, status=429, usd=0.01), _entrada(modelo=R3.MODELOS_COMBO[1])])
    with pytest.raises(R3.Detenida):
        api(CUERPO)


def test_a_call_with_no_served_entry_in_the_log_stops_the_run():
    """Without the log's entry the served model is unknown, and so is the charge."""
    api, _, _, _ = _api(entradas=[])
    with pytest.raises(R3.Detenida):
        api(CUERPO)


def test_the_failed_attempts_before_the_served_model_are_the_fallbacks():
    api, _, bitacora, _ = _api(entradas=[_entrada(status=429), _entrada(modelo=R3.MODELOS_COMBO[1], status=400),
                                          _entrada(modelo=R3.MODELOS_COMBO[2])])
    bitacora.empezar("s03-es")
    api(CUERPO)
    (llamada,) = bitacora.segmentos[0]["llamadas"]
    assert llamada["modelo"] == R3.MODELOS_COMBO[2] and llamada["fallidos"] == 2 and llamada["nivel"] == 3


# ---------------------------------------------------------------- the call log

def _escribir(dir_, nombre, resumen, uso=None):
    dia = dir_ / resumen["timestamp"][:10]
    dia.mkdir(parents=True, exist_ok=True)
    (dia / nombre).write_text(json.dumps({"summary": resumen, "requestBody": {"messages": ["no se lee"]},
                                          "responseBody": {"usage": uso} if uso else None}), encoding="utf-8")


def test_the_log_reader_keeps_only_free_mix_entries_after_the_mark_in_time_order(tmp_path):
    base = {"duration": 800, "status": 200, "model": GRATIS, "comboName": "free-mix"}
    _escribir(tmp_path, "a.json", dict(base, timestamp="2026-11-29T10:00:00.000Z"))                 # before the mark
    _escribir(tmp_path, "b.json", dict(base, timestamp="2026-11-29T10:00:05.000Z", status=429))
    _escribir(tmp_path, "c.json", dict(base, timestamp="2026-11-29T10:00:06.000Z"), {"cost_usd": 0})
    _escribir(tmp_path, "d.json", dict(base, timestamp="2026-11-29T10:00:07.000Z", comboName="auto/coding"))
    desde = R3.segundos_iso("2026-11-29T10:00:01.000Z")
    assert R3.leer_registro(tmp_path, desde) == [
        {"modelo": GRATIS, "status": 429, "ms": 800, "usd": None},
        {"modelo": GRATIS, "status": 200, "ms": 800, "usd": 0}]


def test_the_raw_record_holds_no_prompt_text(tmp_path):
    _escribir(tmp_path, "c.json", {"timestamp": "2026-11-29T10:00:06.000Z", "duration": 1, "status": 200,
                                   "model": GRATIS, "comboName": "free-mix"})
    assert "no se lee" not in json.dumps(R3.leer_registro(tmp_path, 0))


# ---------------------------------------------------------------- the per-task log

class _Agente:
    def resolver(self, t, rol):
        return f"{t['id']}:{rol}"


def test_the_hook_opens_one_segment_per_resolved_task_and_restores_the_class():
    bitacora = R3.Bitacora()
    original = _Agente.resolver
    with R3.con_bitacora(_Agente, bitacora):
        assert _Agente().resolver({"id": "s03-es"}, "analista") == "s03-es:analista"
        _Agente().resolver({"id": "s06-es"}, "analista")
    assert [s["id"] for s in bitacora.segmentos] == ["s03-es", "s06-es"]
    assert all(s["segundos"] >= 0 for s in bitacora.segmentos)
    assert _Agente.resolver is original


def test_a_task_refused_by_the_cap_still_has_its_segment_with_no_calls():
    bitacora = R3.Bitacora()
    api, _, _, _ = _api(tope=R3.Tope(tokens=10**6, llamadas=0), bitacora=bitacora)
    bitacora.empezar("s03-es")
    with pytest.raises(R3.TopeAlcanzado):
        api(CUERPO)
    assert bitacora.segmentos == [{"id": "s03-es", "llamadas": [], "segundos": None}]


# ---------------------------------------------------------------- the report

def _fila(id_, exito, estado="respondida"):
    return {"id": id_, "exito": exito, "estado": estado}


def _segmento(id_, *niveles, segundos=10.0):
    return {"id": id_, "segundos": segundos,
            "llamadas": [{"modelo": R3.MODELOS_COMBO[n - 1], "nivel": n, "fallidos": n - 1, "ms": 1000.0,
                          "entrada": 100, "salida": 10} for n in niveles]}


def test_the_report_gives_success_silently_wrong_tier_and_latency():
    filas = [_fila("s03-es", True), _fila("s03-en", False), _fila("c02-es", False, "limite_alcanzado")]
    segmentos = [_segmento("s03-es", 3, 3, segundos=10), _segmento("s03-en", 3, 4, segundos=30),
                 _segmento("c02-es", 2, segundos=20), _segmento("s03-es", segundos=0)]          # the last: the budget case
    r0 = {"s03-es": _fila("s03-es", True), "s03-en": _fila("s03-en", True), "c02-es": _fila("c02-es", False)}
    inf = R3.comparar(filas, segmentos, r0=r0, s17={"s03-es": True, "s03-en": True, "c02-es": True})
    assert inf["exito"]["total"] == "1/3"
    assert inf["silenciosamente_equivocadas"]["r3"] == ["s03-en"]
    assert inf["por_tarea"]["s03-en"] == {"r3": False, "r0": True, "semana17": True, "nivel_final": 4,
                                          "modelo_final": R3.MODELOS_COMBO[3], "llamadas": 2, "segundos": 30}
    assert inf["latencia_s_mediana"] == 20
    assert inf["llamadas_por_modelo"] == {R3.MODELOS_COMBO[1]: 1, R3.MODELOS_COMBO[2]: 3, R3.MODELOS_COMBO[3]: 1}
    assert inf["cambios_vs_r0"] == {"gana": [], "pierde": ["s03-en"]}


def test_the_report_refuses_segments_that_do_not_match_the_tasks():
    with pytest.raises(ValueError):
        R3.comparar([_fila("s03-es", True)], [_segmento("s06-es", 3)], r0={}, s17={})


# ---------------------------------------------------------------- the environment

def test_the_real_run_needs_the_omniroute_key_and_the_ci_database_and_never_an_anthropic_key():
    assert R3.faltantes({}, si=True) == ["OMNIROUTE_API_KEY", "PG_ADMIN_DSN"]
    assert R3.faltantes({}, si=False) == ["PG_ADMIN_DSN"]
    assert R3.faltantes({"OMNIROUTE_API_KEY": "k", "PG_ADMIN_DSN": "d", "ANTHROPIC_API_KEY": "x"}, si=True) == [
        "ANTHROPIC_API_KEY (unset it: R3 uses no Anthropic key)"]


# ---------------------------------------------------------------- errors, the HTTP call, the entry point

def _api_que_falla(entradas):
    def post(req):
        raise RuntimeError("omniroute 503: all combo models failed")
    return R3.api_omniroute(post, leer=lambda d: entradas, tope=R3.Tope(tokens=10**6, llamadas=10),
                            bitacora=R3.Bitacora(), espera_s=0)


def test_a_failed_call_raises_its_own_error_for_the_loop_when_nothing_was_charged():
    with pytest.raises(RuntimeError, match="503"):
        _api_que_falla([_entrada(status=429), _entrada(modelo=R3.MODELOS_COMBO[1], status=429)])(CUERPO)


def test_a_failed_call_with_a_charge_stops_the_run():
    with pytest.raises(R3.Detenida):
        _api_que_falla([_entrada(status=429, usd=0.02)])(CUERPO)


class _Respuesta:
    def __init__(self, cuerpo):
        self.cuerpo = cuerpo

    def read(self):
        return json.dumps(self.cuerpo).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_the_http_call_posts_the_json_body_to_the_local_messages_endpoint_with_the_omniroute_key(monkeypatch):
    vistas = []
    monkeypatch.setattr(R3.urllib.request, "urlopen", lambda req, timeout: vistas.append(req) or _Respuesta(_respuesta()))
    resp = R3.post_omniroute("clave-local")({"model": "free-mix"})
    (req,) = vistas
    assert req.full_url == "http://127.0.0.1:20128/v1/messages" and req.get_method() == "POST"
    assert json.loads(req.data) == {"model": "free-mix"}
    assert req.get_header("X-api-key") == "clave-local" and resp["stop_reason"] == "end_turn"


def test_an_http_error_becomes_an_error_with_its_status(monkeypatch):
    import io
    import urllib.error

    def falla(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, io.BytesIO(b"rate limited"))
    monkeypatch.setattr(R3.urllib.request, "urlopen", falla)
    with pytest.raises(RuntimeError, match="omniroute 429: rate limited"):
        R3.post_omniroute("k")({})


@pytest.mark.parametrize("entorno,args", [({}, ["--prueba"]), ({}, ["--si"]),
                                          ({"OMNIROUTE_API_KEY": "k", "ANTHROPIC_API_KEY": "x"}, ["--prueba"])])
def test_the_entry_point_refuses_to_call_anything_without_its_environment(monkeypatch, entorno, args):
    for v in ("OMNIROUTE_API_KEY", "PG_ADMIN_DSN", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(v, raising=False)
    for k, v in entorno.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(R3, "post_omniroute", lambda *a, **k: pytest.fail("no call without the environment"))
    assert R3.main(args) == 2


def test_the_report_writes_the_comparison_from_the_raw_files(tmp_path, monkeypatch):
    filas = [_fila("s03-es", True)]
    (tmp_path / "r3.json").write_text(json.dumps({"filas": filas, "segmentos": [_segmento("s03-es", 1)],
                                                  "fecha": "2026-11-29", "combo": "free-mix", "tokens": 110,
                                                  "llamadas": 1, "detenida": None, "segundos": 10.0}))
    (tmp_path / "r0.json").write_text(json.dumps({"filas": [_fila("s03-es", False)]}))
    monkeypatch.setattr(R3, "CRUDO_R0", tmp_path / "r0.json")
    monkeypatch.setattr(R3.R0, "semana17", lambda: {"s03-es": True})
    R3.informe(R3.Combo("free-mix", R3.MODELOS_COMBO, tmp_path / "r3.json", tmp_path / "comparacion.json"))
    escrito = json.loads((tmp_path / "comparacion.json").read_text())
    assert escrito["cambios_vs_r0"] == {"gana": ["s03-es"], "pierde": []} and escrito["corrida"]["llamadas"] == 1


# ---------------------------------------------------------------- the second combo: OmniRoute's auto/best-free

OTRO_GRATIS = "baidu/ernie-5.5-flash-preview:free"


def test_best_free_is_a_combo_omniroute_fills_per_call_so_it_has_no_fixed_list_and_its_own_files():
    assert R3.BEST_FREE.nombre == "auto/best-free" and R3.BEST_FREE.modelos is None
    assert R3.COMBOS == {"free-mix": R3.FREE_MIX, "auto/best-free": R3.BEST_FREE}
    assert len({R3.FREE_MIX.crudo, R3.BEST_FREE.crudo, R3.FREE_MIX.comparacion, R3.BEST_FREE.comparacion}) == 4
    assert R3.FREE_MIX.crudo.name == "r3_local.json"                       # free-mix keeps the merged script's names


def test_best_free_sends_its_name_as_the_model_and_takes_any_free_variant_without_a_tier():
    api, enviados, bitacora, _ = _api(entradas=[_entrada(modelo=OTRO_GRATIS)], combo=R3.BEST_FREE)
    bitacora.empezar("s03-es")
    api(CUERPO)
    assert enviados[0]["model"] == "auto/best-free"
    (llamada,) = bitacora.segmentos[0]["llamadas"]
    assert llamada["modelo"] == OTRO_GRATIS and llamada["nivel"] is None


@pytest.mark.parametrize("entradas", [[_entrada(modelo="baidu/ernie-5.5-flash-preview")],      # the paid variant
                                      [_entrada(modelo=OTRO_GRATIS, usd=0.001)], [_entrada(modelo=None)]])
def test_best_free_stops_the_run_on_a_model_that_is_not_a_free_variant_or_on_a_charge(entradas):
    api, _, _, _ = _api(entradas=entradas, combo=R3.BEST_FREE)
    with pytest.raises(R3.Detenida):
        api(CUERPO)


def test_free_mix_still_refuses_a_free_variant_outside_its_list():
    api, _, _, _ = _api(entradas=[_entrada(modelo=OTRO_GRATIS)])
    with pytest.raises(R3.Detenida):
        api(CUERPO)


def test_the_log_reader_reads_the_given_combos_entries_only(tmp_path):
    base = {"duration": 5, "status": 200, "timestamp": "2026-11-29T10:00:06.000Z"}
    _escribir(tmp_path, "a.json", dict(base, model=GRATIS, comboName="free-mix"))
    _escribir(tmp_path, "b.json", dict(base, model=OTRO_GRATIS, comboName="auto/best-free"))
    assert [e["modelo"] for e in R3.leer_registro(tmp_path, 0, "auto/best-free")] == [OTRO_GRATIS]
    assert [e["modelo"] for e in R3.leer_registro(tmp_path, 0, "free-mix")] == [GRATIS]


def test_the_entry_point_takes_only_the_two_combos():
    with pytest.raises(SystemExit):
        R3.main(["--combo", "OpusCombo"])
