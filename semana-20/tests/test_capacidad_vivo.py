"""Week 20, activity 6, step 7: the live test's tool (capacidad/vivo.py), offline and $0: what each phase requires of
the deployed agent, how its result is judged, the caps, and the one Cost Explorer call's ledger."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

S20 = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(S20 / "capacidad"))

import vivo as V  # noqa: E402

CAP = V.capacidad()
BURST = CAP["throttling"]["POST /consultas"]["burst"]


# ---------------------------------------------------------------- what each phase requires of the deployed agent

@pytest.mark.parametrize("fase,falla", [("rafaga", "crash"), ("timeout", "timeout")])
def test_las_fases_sin_modelo_exigen_su_falla_forzada_en_lab(fase, falla):
    V.exigir_agente({"S19_FORZAR_FALLO": falla, "S19_PERFIL": "lab"}, fase)
    for variables in ({}, {"S19_FORZAR_FALLO": falla}, {"S19_FORZAR_FALLO": falla, "S19_PERFIL": "prod"},
                      {"S19_FORZAR_FALLO": "crash" if falla == "timeout" else "timeout", "S19_PERFIL": "lab"}):
        with pytest.raises(SystemExit):
            V.exigir_agente(variables, fase)


def test_h2_exige_el_agente_normal_con_su_base_de_conocimiento():
    V.exigir_agente({"KB_ID": "ABCDEFGHIJ", "KB_RESULTADOS": "3"}, "h2")
    for variables in ({}, {"KB_ID": "ABCDEFGHIJ"}, {"KB_RESULTADOS": "3"},
                      {"KB_ID": "ABCDEFGHIJ", "KB_RESULTADOS": "3", "S19_FORZAR_FALLO": "crash", "S19_PERFIL": "lab"}):
        with pytest.raises(SystemExit):
            V.exigir_agente(variables, "h2")


def test_una_fase_desconocida_no_se_corre():
    with pytest.raises(SystemExit):
        V.exigir_agente({}, "borrar")


# ---------------------------------------------------------------- the burst (H1)

def _rafaga(codigos, finales=None, spans=0, segundos=1.0):
    ids = [f"id{i}" for i, c in enumerate(codigos) if c == 202]
    finales = finales if finales is not None else {i: {"estado": "error", "motivo": "crash"} for i in ids}
    return V.juzgar_rafaga(codigos, finales, spans=spans, segundos=segundos, limites=CAP["throttling"]["POST /consultas"])


def test_la_rafaga_pasa_con_429_y_cada_admitida_en_error_por_crash_sin_spans():
    r = _rafaga([202] * BURST + [429] * (2 * BURST))
    assert r["ok"] and (r["admitidas"], r["rechazadas_429"], r["otros"]) == (BURST, 2 * BURST, 0)
    assert r["admitidas_maximas"] == BURST + 1   # one more token refills within the burst's second at 0.066/s
    assert _rafaga([202] * BURST + [429] * 8, segundos=30.0)["admitidas_maximas"] == BURST + 2   # ceil(0.066 x 30)


@pytest.mark.parametrize("codigos,finales,spans,falla", [
    ([202] * 12, None, 0, "sin_429"),
    ([202] * 4 + [429] * 7 + [500], None, 0, "otros_codigos"),
    ([202] * 4 + [429] * 8, {"id0": {"estado": "respondida"}}, 0, "admitidas_no_terminaron_en_crash"),
    ([202] * 4 + [429] * 8, None, 3, "spans_del_agente"),
    ([202] * 7 + [429] * 5, None, 0, "admitidas_sobre_el_burst"),
    ([429] * 12, None, 0, "ninguna_admitida"),
])
def test_la_rafaga_falla_y_dice_por_que(codigos, finales, spans, falla):
    r = _rafaga(codigos, finales, spans)
    assert not r["ok"] and falla in r["fallas"]


# ---------------------------------------------------------------- the forced timeout (H4)

def test_el_timeout_forzado_termina_en_error_por_timeout_antes_del_vencimiento():
    r = V.juzgar_timeout({"estado": "error", "motivo": "timeout"}, spans=0, latencia_s=130.0, vencimiento_s=210)
    assert r["ok"] and r["fallas"] == []


@pytest.mark.parametrize("final,spans,latencia,falla", [
    ({"estado": "error", "motivo": "vencida"}, 0, 215.0, "no_termino_por_timeout"),
    ({"estado": "en_curso"}, 0, 240.0, "no_termino_por_timeout"),
    ({"estado": "error", "motivo": "timeout"}, 1, 130.0, "spans_del_agente"),
    ({"estado": "error", "motivo": "timeout"}, 0, 211.0, "despues_del_vencimiento"),
])
def test_el_timeout_forzado_falla_y_dice_por_que(final, spans, latencia, falla):
    r = V.juzgar_timeout(final, spans=spans, latencia_s=latencia, vencimiento_s=210)
    assert not r["ok"] and falla in r["fallas"]


# ---------------------------------------------------------------- H2

def _fila(id_, herramientas=("describir_esquema", "ejecutar_sql"), estado="respondida"):
    return {"id_tarea": id_, "estado": estado, "costo_usd": 0.02,
            "spans_herramientas": [{"gen_ai.tool.name": h} for h in herramientas]}


def test_las_tareas_de_h2_salen_de_la_regla_sobre_la_corrida_de_cache():
    crudo = json.loads((S20 / "resultados" / "cache" / "crudo_eval.json").read_text(encoding="utf-8"))
    assert V.tareas_h2(crudo) == V.TAREAS_H2 == ("r05-es", "s06-en")


def test_la_regla_de_h2_toma_la_respondida_mas_barata_por_idioma_que_describe_el_esquema():
    crudo = {"filas": [{**_fila("a-es"), "costo_usd": 0.03}, {**_fila("b-es"), "costo_usd": 0.01},
                       {**_fila("c-es", ("ejecutar_sql",)), "costo_usd": 0.001},
                       {**_fila("d-en", estado="abstenida"), "costo_usd": 0.001}, _fila("e-en")]}
    assert V.tareas_h2(crudo) == ("b-es", "e-en")


def test_h2_pasa_cuando_cada_tarea_describe_el_esquema_y_el_guardrail_revisa_pasajes():
    r = V.juzgar_h2([_fila("s06-es"), _fila("s06-en")], {"apply_guardrail": 6, "kb_no_disponible": 0})
    assert r["ok"] and r["fallas"] == []


@pytest.mark.parametrize("filas,evidencia,falla", [
    ([_fila("s06-es", ("ejecutar_sql",)), _fila("s06-en")], {"apply_guardrail": 3, "kb_no_disponible": 0},
     "sin_describir_esquema"),
    ([_fila("s06-es"), _fila("s06-en")], {"apply_guardrail": 0, "kb_no_disponible": 0}, "sin_apply_guardrail"),
    ([_fila("s06-es"), _fila("s06-en")], {"apply_guardrail": 6, "kb_no_disponible": 1}, "kb_no_disponible"),
    ([_fila("s06-es"), {"id_tarea": "s06-en", "estado": "no_corrida"}], {"apply_guardrail": 6, "kb_no_disponible": 0},
     "tareas_sin_correr"),
    ([_fila("s06-es"), _fila("s06-en")], None, "sin_evidencia"),
])
def test_h2_falla_y_dice_por_que(filas, evidencia, falla):
    r = V.juzgar_h2(filas, evidencia)
    assert not r["ok"] and falla in r["fallas"]


def test_el_tope_de_h2_cuenta_las_corridas_previas_de_su_carpeta(tmp_path):
    (tmp_path / "h2.json").write_text(json.dumps({"gasto": {"usd": 0.05, "tokens": 40_000}}))
    (tmp_path / "h2_descartada_1.json").write_text(json.dumps({"gasto": {"usd": 0.10, "tokens": 60_000}}))
    (tmp_path / "rafaga.json").write_text(json.dumps({"gasto": {"usd": 9.0, "tokens": 9}}))
    t = V.tope_h2(tmp_path)
    assert (t.usd, t.tokens, round(t.gastado_usd, 6), t.gastado_tokens) == (0.30, 200_000, 0.15, 100_000)


# ---------------------------------------------------------------- read-only evidence

def test_el_throttling_desplegado_se_compara_con_el_perfil():
    etapa = {"DefaultRouteSettings": {"ThrottlingRateLimit": 1.0, "ThrottlingBurstLimit": 2},
             "RouteSettings": {r: {"ThrottlingRateLimit": v["rate"], "ThrottlingBurstLimit": v["burst"]}
                               for r, v in CAP["throttling"].items() if r != "$default"}}
    assert V.throttling_de(etapa, CAP["throttling"])["coincide"]
    etapa["RouteSettings"]["POST /consultas"]["ThrottlingBurstLimit"] = 50
    r = V.throttling_de(etapa, CAP["throttling"])
    assert not r["coincide"] and r["desplegado"]["POST /consultas"] == {"rate": 0.066, "burst": 50}


def test_los_eventos_de_kms_se_cuentan_sin_guardar_ips_ni_cuentas():
    def evento(nombre, identidad, ip="203.0.113.7"):
        return {"EventName": nombre, "CloudTrailEvent": json.dumps(
            {"eventName": nombre, "sourceIPAddress": ip, "userIdentity": identidad, "recipientAccountId": "123456789012"})}
    rol = {"type": "AssumedRole", "arn": "arn:aws:sts::123456789012:assumed-role/semana19-agente/x",
           "sessionContext": {"sessionIssuer": {"userName": "semana19-agente"}}}
    eventos = [evento("Decrypt", rol), evento("Decrypt", rol),
               evento("GenerateDataKey", {"type": "AWSService", "invokedBy": "bedrock.amazonaws.com"}, "bedrock.amazonaws.com")]
    r = V.contar_kms(eventos)
    assert r == {"total": 3, "por_evento_y_origen": {"Decrypt rol:semana19-agente": 2,
                                                     "GenerateDataKey bedrock.amazonaws.com": 1}}
    assert "203.0.113" not in json.dumps(r) and "123456789012" not in json.dumps(r)


def test_las_metricas_del_guardrail_se_filtran_por_su_id_y_sin_cuenta():
    m = [{"MetricName": "Invocations", "suma": 6.0,
          "Dimensions": [{"Name": "GuardrailArn", "Value": "arn:aws:bedrock:us-east-1:123456789012:guardrail/abc123"},
                         {"Name": "Operation", "Value": "ApplyGuardrail"}]},
         {"MetricName": "TextUnitCount", "suma": 9.0,
          "Dimensions": [{"Name": "GuardrailArn", "Value": "arn:aws:bedrock:us-east-1:123456789012:guardrail/abc123"},
                         {"Name": "Operation", "Value": "ApplyGuardrail"}]},
         {"MetricName": "Invocations", "suma": 50.0,
          "Dimensions": [{"Name": "GuardrailArn", "Value": "arn:aws:bedrock:us-east-1:123456789012:guardrail/otro99"}]}]
    r = V.metricas_guardrail(m, "abc123", ["123456789012"])
    assert [x["metrica"] for x in r] == ["Invocations", "TextUnitCount"]
    assert "123456789012" not in json.dumps(r)


def _inv(suma, **dims):
    return {"metrica": "Invocations", "dimensiones": dims, "suma": suma}


def test_las_metricas_de_operacion_de_la_cuenta_se_guardan_sin_arn():
    """CloudWatch publishes Operation and GuardrailContentSource in dimension sets without the guardrail's ARN
    (measured 2026-12-05): they are kept, next to this guardrail's own; another guardrail's are not."""
    m = [{"MetricName": "Invocations", "suma": 16.0, "Dimensions": [{"Name": "Operation", "Value": "ApplyGuardrail"},
                                                                     {"Name": "GuardrailContentSource", "Value": "Input"}]},
         {"MetricName": "Invocations", "suma": 50.0,
          "Dimensions": [{"Name": "GuardrailArn", "Value": "arn:aws:bedrock:us-east-1:123456789012:guardrail/otro99"}]}]
    r = V.metricas_guardrail(m, "abc123", ["123456789012"])
    assert r == [_inv(16.0, Operation="ApplyGuardrail", GuardrailContentSource="Input")]


def _ventana(propio=26.0, operacion=26.0, entrada=16.0, salida=10.0):
    return [_inv(propio, GuardrailArn="arn:aws:bedrock:us-east-1:<account>:guardrail/abc123", GuardrailVersion="1"),
            _inv(operacion, Operation="ApplyGuardrail"),
            _inv(entrada, Operation="ApplyGuardrail", GuardrailContentSource="Input"),
            _inv(salida, Operation="ApplyGuardrail", GuardrailContentSource="Output")]


def test_los_pasajes_revisados_son_las_entradas_menos_las_llamadas_al_modelo():
    """The live run of 2026-12-05: 10 Converse calls (each checked once on input, once on output) and 6 passages
    through ApplyGuardrail with source INPUT: 26 = 16 Input + 10 Output."""
    r = V.pasajes_revisados(_ventana(), llamadas_modelo=10)
    assert r == {"invocaciones": 26, "entrada": 16, "salida": 10, "llamadas_modelo": 10, "pasajes": 6, "fallas": []}


@pytest.mark.parametrize("ventana,llamadas,falla", [
    (_ventana(operacion=40.0), 10, "otro_guardrail_en_la_ventana"),
    (_ventana(salida=9.0), 10, "salida_distinta_de_llamadas_al_modelo"),
    (_ventana(salida=11.0), 10, "salida_distinta_de_llamadas_al_modelo"),
    (_ventana(entrada=10.0), 10, "sin_pasajes"),
])
def test_los_pasajes_no_se_cuentan_si_la_ventana_no_cuadra(ventana, llamadas, falla):
    r = V.pasajes_revisados(ventana, llamadas_modelo=llamadas)
    assert r["pasajes"] == 0 and falla in r["fallas"]


def test_lo_escrito_al_repo_no_lleva_la_cuenta(tmp_path):
    """The files go through week 19's one redaction (comun/redaccion.py, with its own tests for tokens and emails)."""
    archivo = V.escribir("x.json", {"z": "rápida", "arn": "arn:aws:lambda:us-east-1:123456789012:function:f",
                                    "c": "cuenta 123456789012"}, ["123456789012"], tmp_path / "a" / "b")
    texto = archivo.read_text(encoding="utf-8")
    assert "123456789012" not in texto and "rápida" in texto and texto.index('"arn"') < texto.index('"z"')
    assert V.escribir("x.json", {}, (), tmp_path / "a" / "b").read_text(encoding="utf-8") == "{}\n"


# ---------------------------------------------------------------- the plan and the one Cost Explorer call

def test_el_plan_sigue_el_orden_y_cabe_en_los_topes():
    p = V.plan()
    assert [f["fase"] for f in p["fases"]] == ["rafaga", "timeout", "h2", "evidencia", "cifrado"]
    assert p["tope_modelo"] == {"usd": 0.30, "tokens": 200_000}
    assert p["fases"][0]["solicitudes"] == 3 * BURST and p["fases"][2]["tareas"] == ["r05-es", "s06-en"]
    assert p["fases"][2]["tope_por_tarea"]["usd"] * 2 <= p["tope_modelo"]["usd"]
    assert p["estimacion"]["esperado_usd"] <= p["estimacion"]["cota_usd"]
    assert [p["fases"][0]["tokens_modelo"], p["fases"][1]["tokens_modelo"], p["fases"][1]["solicitudes"]] == [0, 0, 1]


def test_el_periodo_de_cost_explorer_cubre_los_dias_utc_de_la_prueba():
    crudos = [{"fecha_utc": "2026-12-03"}, {"fecha_utc": "2026-12-05"}, {"fecha_utc": "2026-12-04"}, {}]
    assert V.periodo(crudos) == ("2026-12-03", "2026-12-06")
    with pytest.raises(SystemExit):
        V.periodo([])


def test_el_periodo_empieza_antes_si_un_intento_sin_resultados_tambien_gasto():
    crudos = [{"fecha_utc": "2026-12-05"}, {"fecha_utc": "2026-12-06"}]
    assert V.periodo(crudos, "2026-12-04") == ("2026-12-04", "2026-12-07")
    assert V.periodo(crudos, "2026-12-05") == ("2026-12-05", "2026-12-07")


@pytest.mark.parametrize("desde", ["2026-12-06", "ayer", "2026-12-4", "20261204", "2026-12-04T00:00:00+00:00",
                                   "2026-13-01", ""])
def test_un_inicio_mal_escrito_o_que_deja_fuera_un_dia_de_la_prueba_se_rechaza(desde):
    with pytest.raises(SystemExit):
        V.periodo([{"fecha_utc": "2026-12-05"}], desde)


class _Ce:
    def __init__(self, falla=False):
        self.llamadas, self.falla = [], falla

    def get_cost_and_usage(self, **kw):
        self.llamadas.append(kw)
        if self.falla:
            raise RuntimeError("throttled")
        return {"ResultsByTime": [{"TimePeriod": {"Start": "2026-12-03"}, "Groups": [
            {"Keys": ["Amazon Bedrock", "Usage"], "Metrics": {"UnblendedCost": {"Amount": "0.05"}}},
            {"Keys": ["AWS Lambda", "Usage"], "Metrics": {"UnblendedCost": {"Amount": "0.001"}}},
            {"Keys": ["Amazon Bedrock", "Usage"], "Metrics": {"UnblendedCost": {"Amount": "0.02"}}},
            {"Keys": ["Amazon Bedrock", "Credit"], "Metrics": {"UnblendedCost": {"Amount": "-0.05"}}}]}]}


def test_cost_explorer_se_llama_solo_las_veces_que_cubre_el_ok_y_el_registro_va_antes(tmp_path):
    assert V.MAX_LLAMADAS_CE == 2
    registro = tmp_path / "a" / "vivo" / "cost_explorer.json"
    ce = _Ce()
    r = V.costo(ce, ("2026-12-03", "2026-12-05"), registro)
    assert r["uso_usd"] == 0.071 and r["creditos_usd"] == -0.05 and len(ce.llamadas) == 1
    assert r["por_servicio"] == {"Amazon Bedrock": 0.07, "AWS Lambda": 0.001}
    assert r["periodo"] == {"inicio": "2026-12-03", "fin_exclusivo": "2026-12-05"}
    assert ce.llamadas[0]["TimePeriod"] == {"Start": "2026-12-03", "End": "2026-12-05"}
    V.costo(ce, ("2026-12-02", "2026-12-05"), registro)
    assert len(json.loads(registro.read_text(encoding="utf-8"))) == 2
    tercera = _Ce()
    with pytest.raises(SystemExit):
        V.costo(tercera, ("2026-12-03", "2026-12-05"), registro)
    assert tercera.llamadas == [] and len(json.loads(registro.read_text(encoding="utf-8"))) == 2


def test_una_llamada_fallida_a_cost_explorer_tambien_gasta_la_suya(tmp_path):
    registro = tmp_path / "cost_explorer.json"
    for _ in range(V.MAX_LLAMADAS_CE):
        with pytest.raises(RuntimeError):
            V.costo(_Ce(falla=True), ("2026-12-03", "2026-12-05"), registro)
    assert len(json.loads(registro.read_text(encoding="utf-8"))) == V.MAX_LLAMADAS_CE
    with pytest.raises(SystemExit):
        V.costo(_Ce(), ("2026-12-03", "2026-12-05"), registro)


def test_sin_si_no_hay_llamadas_a_aws(capsys):
    assert V.main([]) == 0
    salida = capsys.readouterr().out
    assert "Simulation: no AWS calls were made" in salida and '"rafaga"' in salida
    assert V.main(["timeout"]) == 0 and "Simulation" in capsys.readouterr().out


# ---------------------------------------------------------------- the live helpers, with fakes

def test_esperar_sondea_hasta_que_cada_pregunta_sale_de_en_curso():
    respuestas = {"a": iter(["en_curso", "error"]), "b": iter(["en_curso", "en_curso", "respondida"])}
    llamadas = []

    def http(metodo, ruta, token, cuerpo):
        i = ruta.rsplit("/", 1)[1]
        llamadas.append(i)
        return 200, {"estado": next(respuestas[i]), "motivo": "crash" if i == "a" else None}

    reloj, siestas = iter(range(100)), []
    r = V.esperar(http, "t", ["a", "b"], 50, reloj=lambda: next(reloj), dormir=siestas.append)
    assert r == {"a": {"estado": "error", "motivo": "crash"}, "b": {"estado": "respondida", "motivo": None}}
    assert llamadas == ["a", "b", "a", "b", "b"] and siestas == [V.SONDEO_S] * 3


def test_esperar_se_rinde_en_el_limite_y_deja_fuera_la_que_sigue_en_curso():
    reloj, llamadas = iter(range(100, 1000, 10)), []
    r = V.esperar(lambda *a: llamadas.append(a) or (200, {"estado": "en_curso"}), "t", ["a"], 20,
                  reloj=lambda: next(reloj), dormir=lambda s: None)
    assert r == {} and len(llamadas) == 1   # polled at 10 s; at 20 s the limit has passed


def test_un_h2_repetido_guarda_el_anterior_como_descartado(tmp_path):
    assert V.descartar_h2(tmp_path) is None
    (tmp_path / "h2.json").write_text("{}")
    assert V.descartar_h2(tmp_path).name == "h2_descartada_1.json"
    (tmp_path / "h2.json").write_text("{}")
    assert V.descartar_h2(tmp_path).name == "h2_descartada_2.json" and not (tmp_path / "h2.json").exists()


class _Cw:
    def __init__(self):
        self.pedidas = []

    def get_paginator(self, nombre):
        assert nombre == "list_metrics"
        dims = lambda g: [{"Name": "GuardrailArn", "Value": f"arn:aws:bedrock:us-east-1:123456789012:guardrail/{g}"}]  # noqa: E731
        return type("P", (), {"paginate": lambda _s, **kw: [{"Metrics": [
            {"MetricName": "Invocations", "Dimensions": dims("abc123")},
            {"MetricName": "Invocations", "Dimensions": dims("otro99")}]}]})()

    def get_metric_statistics(self, **kw):
        self.pedidas.append(kw["MetricName"])
        return {"Datapoints": [{"Sum": 2.0}, {"Sum": 4.0}]}


def test_las_sumas_del_guardrail_piden_solo_sus_metricas():
    cw = _Cw()
    ahora = V.datetime.now(V.timezone.utc)
    r = V.sumas_guardrail(cw, "abc123", ahora, ahora)
    assert [m["suma"] for m in r] == [6.0] and cw.pedidas == ["Invocations"]


def test_sin_401_y_403_no_se_manda_ninguna_tarea():
    ok = [{"esperado": 401, "obtenido": 401, "ok": True}, {"esperado": 403, "obtenido": 403, "ok": True}]
    assert V.exigir_acceso(ok) == ok
    for acceso in ([], [ok[0], {"esperado": 403, "obtenido": 200, "ok": False}]):
        with pytest.raises(SystemExit):
            V.exigir_acceso(acceso)


def test_la_ayuda_muestra_solo_la_primera_linea_del_modulo(capsys):
    with pytest.raises(SystemExit):
        V.main(["--help"])
    ayuda = capsys.readouterr().out
    assert "the live test of H1" in ayuda and "Phases, in order" not in ayuda


# ---------------------------------------------------------------- the judges at their boundaries

def test_la_rafaga_en_sus_fronteras():
    assert _rafaga([202] * (BURST + 1) + [429] * 7)["ok"]            # exactly the most the bucket admits
    assert "spans_del_agente" in _rafaga([202] * BURST + [429] * 8, spans=1)["fallas"]
    finales = {f"id{i}": {"estado": "error", "motivo": "crash"} for i in range(BURST)}
    finales["ajena"] = {"estado": "respondida"}                       # a question the burst did not admit
    assert "admitidas_no_terminaron_en_crash" in _rafaga([202] * BURST + [429] * 8, finales)["fallas"]


def test_el_timeout_justo_en_el_vencimiento_todavia_pasa():
    assert V.juzgar_timeout({"estado": "error", "motivo": "timeout"}, spans=0, latencia_s=210.0, vencimiento_s=210)["ok"]


def test_h2_en_sus_fronteras():
    filas = [_fila("r05-es"), _fila("s06-en")]
    assert V.juzgar_h2(filas, {"apply_guardrail": 1, "kb_no_disponible": 0})["ok"]
    assert V.juzgar_h2(filas, {"apply_guardrail": 1})["ok"]                      # no warning lines counted
    assert "sin_apply_guardrail" in V.juzgar_h2(filas, {"kb_no_disponible": 0})["fallas"]


def test_el_guardrail_de_la_evidencia_sale_de_las_salidas_de_ia_sin_descifrar_el_entorno_del_agente():
    """The read-only profile has no kms:Decrypt, so the agent's encrypted environment is out of reach: the guardrail's
    ID comes from semana19-ia's IdGuardrail output, which describe-stacks returns in plain text."""
    salidas = [{"OutputKey": "VersionGuardrail", "OutputValue": "1"}, {"OutputKey": "IdGuardrail", "OutputValue": "gr123"}]
    assert V.guardrail_de(salidas) == "gr123"


def test_sin_la_salida_del_guardrail_la_evidencia_no_se_escribe():
    with pytest.raises(SystemExit, match="IdGuardrail"):
        V.guardrail_de([{"OutputKey": "VersionGuardrail", "OutputValue": "1"}])


# ---------------------------------------------------------------- H10 and H14 in the deployed account (cifrado)

BASE = "11111111-2222-3333-4444-555555555555"
ARRANQUE = "99999999-8888-7777-6666-555555555555"
CTA = "123456789012"


def _llave(id_llave):
    return f"arn:aws:kms:us-east-1:{CTA}:key/{id_llave}"


def _cifrado(base=BASE, arranque=ARRANQUE):
    """One deploy's creation events, as CloudTrail records them (requestParameters only, the fields the judge reads)."""
    return [
        {"eventName": "CreateAlias", "requestParameters": {"aliasName": "alias/semana19", "targetKeyId": _llave(BASE)}},
        {"eventName": "CreateAlias", "requestParameters": {"aliasName": "alias/cdk-s19-assets-key", "targetKeyId": ARRANQUE}},
        {"eventName": "CreateVectorBucket", "requestParameters": {
            "vectorBucketName": f"semana19-kb-{CTA}-us-east-1",
            "encryptionConfiguration": {"sseType": "aws:kms", "kmsKeyArn": _llave(base)}}},
        {"eventName": "CreateStateMachine", "requestParameters": {
            "name": "semana19-aprobacion", "encryptionConfiguration": {"type": "CUSTOMER_MANAGED_KMS_KEY", "kmsKeyId": _llave(base)}}},
        {"eventName": "CreateDataSource", "requestParameters": {
            "name": "***", "serverSideEncryptionConfiguration": {"kmsKeyArn": _llave(base)}}},
        {"eventName": "CreateFunction20150331", "requestParameters": {
            "functionName": "semana19-computo-FuncionAgente", "environment": {}, "kMSKeyArn": _llave(base),
            "tags": {"aws:cloudformation:stack-id": "pila-computo", "aws:cloudformation:logical-id": "FuncionAgente1"}}},
        {"eventName": "UpdateFunctionConfiguration20150331v2", "requestParameters": {
            "functionName": "semana19-computo-FuncionAgente", "environment": {}, "kMSKeyArn": _llave(base)}},
        {"eventName": "CreateFunction20150331", "requestParameters": {
            "functionName": "semana19-datos-Cargador", "environment": {},
            "tags": {"aws:cloudformation:stack-id": "pila-datos", "aws:cloudformation:logical-id": "Cargador1"}}},
        {"eventName": "CreateLogGroup", "requestParameters": {"logGroupName": "/semana19/computo/agente", "kmsKeyId": _llave(base)}},
        {"eventName": "CreateLogGroup", "errorCode": "AccessDenied", "requestParameters": None},
        {"eventName": "PutBucketEncryption", "requestParameters": {
            "bucketName": f"cdk-s19-assets-{CTA}-us-east-1", "ServerSideEncryptionConfiguration": {"Rule": {
                "ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "aws:kms", "KMSMasterKeyID": _llave(arranque)}}}}},
        {"eventName": "PutBucketEncryption", "requestParameters": {
            "bucketName": "semana19-datos-docskb-x", "ServerSideEncryptionConfiguration": {"Rule": [{
                "ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "aws:kms", "KMSMasterKeyID": _llave(base)}}]}}},
    ]


# What the deployed templates say (CloudTrail hides the variables: `environment` arrives as {}).
VARIABLES = {"semana19-computo-FuncionAgente": True, "semana19-datos-Cargador": False}


def _juzgar(eventos, variables=VARIABLES):
    return V.juzgar_cifrado(eventos, variables)


def test_cifrado_pasa_cuando_cada_recurso_esta_en_su_llave_y_no_guarda_las_llaves():
    r = _juzgar(_cifrado())
    assert r["ok"] and r["fallas"] == [] and r["fuera_de_su_llave"] == []
    assert r["denegados"] == {"CreateLogGroup": 1}
    por_tipo = {}
    for x in r["recursos"]:
        por_tipo.setdefault(x["tipo"], []).append((x["llave"], x["esperada"]))
    assert por_tipo == {"vectores": [("base", "base")], "maquina_de_estados": [("base", "base")],
                        "origen_de_datos": [("base", "base")], "funcion": [("base", "base"), ("base", "base"),
                                                                           ("ninguna", "cualquiera")],
                        "grupo_de_logs": [("base", "base")], "bucket": [("bootstrap", "bootstrap"), ("base", "base")]}
    assert BASE not in json.dumps(r) and ARRANQUE not in json.dumps(r)


def _sin(eventos, nombre):
    return [e for e in eventos if e["eventName"] != nombre]


def _cambia(eventos, nombre, **campos):
    for e in eventos:
        if e["eventName"] == nombre and not e.get("errorCode"):
            e["requestParameters"].update(campos)
            return eventos
    raise AssertionError(nombre)


OTRA = _llave("00000000-0000-0000-0000-000000000000")


@pytest.mark.parametrize("eventos,falla", [
    (_cambia(_cifrado(), "CreateVectorBucket", encryptionConfiguration={"sseType": "AES256"}), "fuera_de_su_llave"),
    (_cambia(_cifrado(), "CreateStateMachine", encryptionConfiguration={"type": "AWS_OWNED_KEY"}), "fuera_de_su_llave"),
    (_cambia(_cifrado(), "CreateDataSource", serverSideEncryptionConfiguration={}), "fuera_de_su_llave"),
    (_cambia(_cifrado(), "CreateFunction20150331", kMSKeyArn=None), "fuera_de_su_llave"),
    (_cambia(_cifrado(), "UpdateFunctionConfiguration20150331v2", kMSKeyArn=OTRA), "fuera_de_su_llave"),
    (_cambia(_cifrado(), "CreateLogGroup", kmsKeyId=None), "fuera_de_su_llave"),
    (_cifrado(arranque=BASE), "fuera_de_su_llave"),
    (_cifrado(base=ARRANQUE), "fuera_de_su_llave"),
    (_sin(_cifrado(), "CreateVectorBucket"), "falta_vectores"),
    (_sin(_cifrado(), "CreateStateMachine"), "falta_maquina_de_estados"),
    (_sin(_cifrado(), "CreateDataSource"), "falta_origen_de_datos"),
    (_sin(_cifrado(), "CreateLogGroup"), "falta_grupo_de_logs"),
    (_sin(_sin(_cifrado(), "CreateFunction20150331"), "UpdateFunctionConfiguration20150331v2"), "falta_funcion"),
    (_cifrado()[:-2] + _cifrado()[-1:], "falta_bucket_de_assets"),
    (_cifrado() + _cifrado()[:1], "alias_base"),
    (_cifrado()[:1] + _cifrado()[2:], "alias_bootstrap"),
])
def test_cifrado_falla_y_dice_por_que(eventos, falla):
    r = _juzgar(eventos)
    assert not r["ok"] and falla in r["fallas"]


def test_un_bucket_con_la_llave_administrada_de_s3_queda_fuera_aunque_sea_kms():
    eventos = _cifrado()
    eventos[-2]["requestParameters"]["ServerSideEncryptionConfiguration"]["Rule"]["ApplyServerSideEncryptionByDefault"] = {
        "SSEAlgorithm": "aws:kms"}
    r = _juzgar(eventos)
    assert r["fuera_de_su_llave"] == [{"tipo": "bucket", "nombre": f"cdk-s19-assets-{CTA}-us-east-1",
                                       "llave": "ninguna", "esperada": "bootstrap"}]


def test_cifrado_ignora_lo_que_no_es_del_proyecto():
    ajenos = [{"eventName": "CreateFunction20150331", "requestParameters": {
                  "functionName": "otra-app", "environment": {"variables": {"A": "1"}}}},
              {"eventName": "CreateLogGroup", "requestParameters": {"logGroupName": "/aws/otra-app"}},
              {"eventName": "PutBucketEncryption", "requestParameters": {"bucketName": "otro-bucket",
                  "ServerSideEncryptionConfiguration": {"Rule": {"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}}}}]
    assert _juzgar(_cifrado() + ajenos) == _juzgar(_cifrado())


def test_un_grupo_de_logs_del_proyecto_fuera_de_semana19_tambien_se_juzga():
    """H10: a log group the Lambda runtime creates (/aws/lambda/semana19-*) is not on the key."""
    eventos = _cifrado() + [{"eventName": "CreateLogGroup", "requestParameters": {"logGroupName": "/aws/lambda/semana19-x"}}]
    r = _juzgar(eventos)
    assert r["fuera_de_su_llave"] == [{"tipo": "grupo_de_logs", "nombre": "/aws/lambda/semana19-x",
                                       "llave": "ninguna", "esperada": "base"}]


def test_el_plan_y_la_ventana_de_cifrado():
    assert V.plan()["fases"][-1] == {"fase": "cifrado", "perfil": "semana19-lectura", "costo": "read-only",
                                     "eventos": list(V.EVENTOS_CIFRADO)}
    assert V.ventana_cifrado("2026-12-05T20:00:00+00:00", [{"fin": 1796507005.688}, {"fin": 1796506900.0}]) == (
        V.datetime(2026, 12, 5, 20, 0, tzinfo=V.timezone.utc), V.datetime.fromtimestamp(1796507005.688 + 120, V.timezone.utc))
    for desde in (None, "2026-12-05T20:00:00", "ayer", "2026-12-06T00:00:00+00:00"):
        with pytest.raises(SystemExit):
            V.ventana_cifrado(desde, [{"fin": 1796507005.688}])


def test_un_evento_denegado_se_cuenta_aunque_traiga_parametros_y_no_se_juzga():
    denegado = {"eventName": "PutBucketEncryption", "errorCode": "AccessDenied", "requestParameters": {
        "bucketName": "semana19-otro", "ServerSideEncryptionConfiguration": {"Rule": {
            "ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}}}}
    r = _juzgar(_cifrado() + [denegado])
    assert r["ok"] and r["denegados"] == {"CreateLogGroup": 1, "PutBucketEncryption": 1}


def test_una_llave_que_no_es_texto_cuenta_como_ninguna():
    r = _juzgar(_cambia(_cifrado(), "CreateLogGroup", kmsKeyId=12345))
    assert r["fuera_de_su_llave"] == [{"tipo": "grupo_de_logs", "nombre": "/semana19/computo/agente",
                                       "llave": "ninguna", "esperada": "base"}]


def test_la_ventana_de_cifrado_en_su_frontera():
    fin = V.datetime.fromtimestamp(1796507005.688 + 120, V.timezone.utc)
    with pytest.raises(SystemExit):
        V.ventana_cifrado(fin.isoformat(), [{"fin": 1796507005.688}])
    assert V.ventana_cifrado((fin - V.timedelta(seconds=1)).isoformat(), [{"fin": 1796507005.688}])[1] == fin


def test_una_funcion_que_las_plantillas_no_conocen_debe_llevar_la_llave():
    r = _juzgar(_cifrado(), {"semana19-computo-FuncionAgente": True})
    assert r["fuera_de_su_llave"] == [{"tipo": "funcion", "nombre": "semana19-datos-Cargador",
                                       "llave": "ninguna", "esperada": "base"}]


def test_una_funcion_sin_variables_puede_llevar_la_llave_igual():
    r = _juzgar(_cifrado(), {"semana19-computo-FuncionAgente": False, "semana19-datos-Cargador": False})
    assert r["ok"] and [x["esperada"] for x in r["recursos"] if x["tipo"] == "funcion"] == ["cualquiera"] * 3


def test_las_variables_salen_de_la_plantilla_desplegada_de_cada_funcion():
    plantillas = {"pila-computo": {"Resources": {"FuncionAgente1": {"Properties": {"Environment": {"Variables": {"A": "1"}}}}}},
                  "pila-datos": {"Resources": {"Cargador1": {"Properties": {"Handler": "x"}}}}}
    assert V.variables_por_funcion(_cifrado(), plantillas) == VARIABLES
    assert V.variables_por_funcion(_cifrado(), {"pila-computo": plantillas["pila-computo"]}) == {
        "semana19-computo-FuncionAgente": True}
    assert V.pilas_de_funciones(_cifrado()) == ["pila-computo", "pila-datos"]
    denegada = {"eventName": "CreateFunction20150331", "errorCode": "AccessDenied", "requestParameters": {
        "functionName": "semana19-x", "tags": {"aws:cloudformation:stack-id": "pila-x", "aws:cloudformation:logical-id": "X"}}}
    assert V.pilas_de_funciones(_cifrado() + [denegada]) == ["pila-computo", "pila-datos"]
    assert V.variables_por_funcion(_cifrado() + [denegada], {"pila-x": {"Resources": {"X": {"Properties": {}}}}}) == {}
