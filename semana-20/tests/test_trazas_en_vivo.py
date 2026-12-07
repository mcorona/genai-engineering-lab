"""Week 20, activity 7, step 4: the live tool of the traces (trazas/en_vivo.py), offline and $0. What it requires of the
deployed agent, the hard caps (model and the whole run, with the stack's clock), how a retrieved trace is judged and
redacted, and the one Cost Explorer call's ledger."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

S20 = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(S20 / "trazas"))

import en_vivo as V  # noqa: E402

LIMITE = V.Limite(usd=0.0693, tokens=46_000)
AGENTE_OK = {"TRAZAS_OTLP": "on", "CAMINO_HERRAMIENTAS": "gateway", "GATEWAY_URL": "https://g.example/mcp",
             "KB_ID": "KB1", "KB_RESULTADOS": "3"}
CUENTA = "123456789012"


# ---------------------------------------------------------------- what the deployed agent must be

def test_the_agent_deployed_for_the_traces_passes():
    V.exigir_agente(AGENTE_OK)


@pytest.mark.parametrize("cambio", [
    {"TRAZAS_OTLP": None}, {"TRAZAS_OTLP": "off"}, {"CAMINO_HERRAMIENTAS": "directo"}, {"GATEWAY_URL": None},
    {"KB_ID": None}, {"S19_FORZAR_FALLO": "crash"}])
def test_any_other_agent_sends_nothing(cambio):
    variables = {k: v for k, v in {**AGENTE_OK, **cambio}.items() if v is not None}
    with pytest.raises(SystemExit, match="nothing is sent"):
        V.exigir_agente(variables)


# ---------------------------------------------------------------- the caps

def test_the_stack_cost_comes_from_activity_6():
    assert V.COSTO_PILA_USD_H == round((0.918169 - 0.08) / (6.3 + 5.1 + 5), 6)
    assert V.DESMONTAJE_S == 2426 + 1442 + 33 + 32 + 64


def test_the_projection_counts_the_stack_until_torn_down_the_model_and_cost_explorer():
    p = V.proyeccion(horas_pila=2.0, gastado_usd=0.05, limite=LIMITE)
    horas = 2.0 + V.MARGEN_H + V.DESMONTAJE_S / 3600
    assert p == pytest.approx(horas * V.COSTO_PILA_USD_H + 0.05 + LIMITE.usd + V.COSTO_CE_USD)


def test_a_question_fits_when_every_cap_holds():
    assert V.cabe_otra(horas_pila=1.0, gastado_usd=0.0, gastado_tokens=0, limite=LIMITE) is None


@pytest.mark.parametrize("gastado_usd,gastado_tokens,horas,motivo", [
    (0.20 - 0.0693 + 0.0001, 0, 1.0, "model USD"),
    (0.0, 150_000 - 46_000 + 1, 1.0, "model tokens"),
    (0.0, 0, 7.0, "whole run"),
])
def test_a_question_that_could_pass_a_cap_is_not_sent(gastado_usd, gastado_tokens, horas, motivo):
    assert motivo in V.cabe_otra(horas_pila=horas, gastado_usd=gastado_usd, gastado_tokens=gastado_tokens,
                                 limite=LIMITE)


def test_the_exact_edge_still_fits():
    assert V.cabe_otra(horas_pila=0.0, gastado_usd=round(0.20 - 0.0693, 6), gastado_tokens=150_000 - 46_000,
                       limite=LIMITE) is None


def test_a_projection_exactly_at_the_total_cap_still_fits(monkeypatch):
    monkeypatch.setattr(V, "proyeccion", lambda **_: V.TOPE_TOTAL_USD)
    assert V.cabe_otra(horas_pila=0.0, gastado_usd=0.0, gastado_tokens=0, limite=LIMITE) is None
    monkeypatch.setattr(V, "proyeccion", lambda **_: V.TOPE_TOTAL_USD + 1e-9)
    assert "whole run" in V.cabe_otra(horas_pila=0.0, gastado_usd=0.0, gastado_tokens=0, limite=LIMITE)


def test_the_stack_clock_starts_at_the_oldest_stack_of_the_project():
    t0 = datetime(2026, 12, 6, 20, 0, tzinfo=timezone.utc)
    pilas = [{"StackName": "semana19-computo", "CreationTime": t0 + timedelta(minutes=20)},
             {"StackName": "semana19-control", "CreationTime": t0},
             {"StackName": "otra-pila", "CreationTime": t0 - timedelta(days=30)}]
    assert V.inicio_de_la_pila(pilas) == t0


def test_with_no_stack_of_the_project_the_clock_refuses():
    with pytest.raises(SystemExit, match="no semana19 stack"):
        V.inicio_de_la_pila([{"StackName": "otra", "CreationTime": datetime.now(timezone.utc)}])


def test_spend_counts_every_earlier_run_in_the_folder(tmp_path):
    (tmp_path / "preguntas.json").write_text(json.dumps({"filas": [{"costo_usd": 0.04, "tokens_entrada": 30_000,
                                                                     "tokens_salida": 2_000}]}))
    (tmp_path / "preguntas_descartada_1.json").write_text(json.dumps({"filas": [{"costo_usd": 0.01,
                                                                                 "tokens_entrada": 5_000}]}))
    assert V.gastado(tmp_path) == (pytest.approx(0.05), 37_000)


def test_a_question_not_sent_spends_nothing(tmp_path):
    (tmp_path / "preguntas.json").write_text(json.dumps({"filas": [{"estado": "no_corrida", "motivo": "model USD"}]}))
    assert V.gastado(tmp_path) == (0.0, 0)


# ---------------------------------------------------------------- the questions

def test_the_proposal_goes_first_and_every_question_has_its_user():
    preguntas = V.preguntas(sku="SKU-0011", cedis=1)
    assert preguntas[0]["usuario"] == "comprador" and "SKU-0011" in preguntas[0]["tarea"]["tarea"]
    assert [p["usuario"] for p in preguntas[1:]] == ["analista"] * (len(preguntas) - 1)
    assert len({p["tarea"]["id"] for p in preguntas}) == len(preguntas) == 4


# ---------------------------------------------------------------- finding and judging the traces

def _resumen(id_, inicio, servicios):
    return {"Id": id_, "StartTime": inicio, "ServiceIds": [{"Name": s} for s in servicios]}


def test_each_question_gets_the_trace_that_reached_the_agent_inside_its_window():
    filas = [{"id_tarea": "p", "inicio": 100.0, "fin": 160.0}, {"id_tarea": "q", "inicio": 200.0, "fin": 260.0}]
    resumenes = [_resumen("1-a", datetime.fromtimestamp(100.2, timezone.utc), ["semana19-computo-FuncionConsultas1", "legadobridge"]),
                 _resumen("1-b", datetime.fromtimestamp(110.0, timezone.utc), ["semana19-computo-FuncionConsultas1"]),
                 _resumen("1-c", datetime.fromtimestamp(200.5, timezone.utc), ["semana19-computo-FuncionAgente9"])]
    assert V.trazas_por_pregunta(filas, resumenes) == {"p": ["1-a"], "q": ["1-c"]}


def test_the_window_includes_its_edges_and_a_second_of_clock_skew_before_it():
    filas = [{"id_tarea": "p", "inicio": 100.0, "fin": 160.0}]
    resumenes = [_resumen("1-antes", datetime.fromtimestamp(99.0, timezone.utc), ["legadobridge"]),
                 _resumen("1-fin", datetime.fromtimestamp(160.0, timezone.utc), ["legadobridge"]),
                 _resumen("1-tarde", datetime.fromtimestamp(160.5, timezone.utc), ["legadobridge"]),
                 _resumen("1-temprano", datetime.fromtimestamp(98.5, timezone.utc), ["legadobridge"])]
    assert V.trazas_por_pregunta(filas, resumenes) == {"p": ["1-antes", "1-fin"]}


def _span(sid, padre, nombre, servicio, **atributos):
    return {"traceId": "t", "spanId": sid, "parentSpanId": padre, "name": nombre,
            "startTimeUnixNano": 1, "endTimeUnixNano": 2,
            "resource": {"attributes": {"service.name": servicio}}, "attributes": atributos}


TRAZA = [
    _span("a", None, "semana19-computo-FuncionConsultasX", "semana19-computo-FuncionConsultasX"),
    _span("b", "a", "Invoke", "semana19-computo-FuncionConsultasX", **{"aws.remote.service": "AWS::Lambda"}),
    _span("c", "b", "invoke_agent", "legadobridge"),
    _span("d", "c", "chat", "legadobridge", **{"gen_ai.usage.input_tokens": 10}),
    _span("e", "c", "execute_tool", "legadobridge", **{"gen_ai.tool.name": "proponer_orden_compra"}),
    _span("f", "e", "semana19-gateway-abc", "semana19-gateway-abc"),
    _span("g", "f", "semana19-computo-FuncionHerramientasY", "semana19-computo-FuncionHerramientasY"),
    _span("h", "g", "semana19-aprobacion", "semana19-aprobacion"),
]


def test_a_complete_trace_has_one_root_every_hop_and_no_orphans():
    j = V.juzgar_traza(TRAZA, textos_prohibidos=["Propón una orden"])
    assert j["raices"] == 1 and j["huerfanos"] == 0 and j["spans"] == len(TRAZA)
    assert j["saltos"] == {s: True for s in V.SALTOS}
    assert j["sin_contenido"] is True


def test_a_missing_hop_and_an_orphan_are_reported_not_hidden():
    traza = [s for s in TRAZA if s["spanId"] not in ("f",)]
    j = V.juzgar_traza(traza, textos_prohibidos=[])
    assert j["saltos"]["gateway"] is False and j["huerfanos"] == 1 and j["raices"] == 1


@pytest.mark.parametrize("atributos", [{"gen_ai.prompt": "x"}, {"gen_ai.input.messages": "[]"},
                                       {"lab.respuesta": "Propón una orden de compra de 5"}])
def test_content_in_a_span_fails_the_trace(atributos):
    traza = TRAZA + [_span("z", "c", "chat", "legadobridge", **atributos)]
    assert V.juzgar_traza(traza, textos_prohibidos=["Propón una orden"])["sin_contenido"] is False


def test_cold_starts_are_measured_from_the_init_spans():
    init = {**_span("i", "a", "Initialization", "semana19-computo-FuncionAgente9"),
            "startTimeUnixNano": 1_000_000_000, "endTimeUnixNano": 1_850_500_000}
    assert V.juzgar_traza(TRAZA + [init], textos_prohibidos=[])["inicios_ms"] == [850.5]


def test_transaction_search_init_spans_count_and_spans_without_an_end_are_skipped():
    """Live OTEL retrievals name the cold start Init/LambdaExecutionEnvironment and leave some ends empty."""
    init = {**_span("i", "a", "Init/LambdaExecutionEnvironment", "Init"),
            "startTimeUnixNano": 1_000_000_000, "endTimeUnixNano": 1_689_000_000}
    abierto = {**_span("j", "a", "Init/LambdaExecutionEnvironment", "Init"), "endTimeUnixNano": None}
    otro = {**_span("k", "a", "Overhead/LambdaExecutionEnvironment", "Overhead"),
            "startTimeUnixNano": 0, "endTimeUnixNano": 19_500_000}
    assert V.juzgar_traza(TRAZA + [init, abierto, otro], textos_prohibidos=[])["inicios_ms"] == [689.0]


def test_otlp_attribute_lists_are_read_like_maps():
    s = {"spanId": "a", "parentSpanId": "", "name": "n",
         "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "legadobridge"}}]},
         "attributes": [{"key": "gen_ai.prompt", "value": {"stringValue": "x"}}]}
    j = V.juzgar_traza([s], textos_prohibidos=[])
    assert j["raices"] == 1 and j["saltos"]["agente"] is True and j["sin_contenido"] is False


def test_documents_parse_and_bytes_per_span_are_measured():
    docs = [{"Id": "a", "Document": json.dumps(TRAZA[0])}, {"Id": "b", "Document": json.dumps(TRAZA[1])}]
    spans, bytes_ = V.spans_de(docs)
    assert [s["spanId"] for s in spans] == ["a", "b"]
    assert bytes_ == [len(d["Document"].encode()) for d in docs]


def test_the_example_trace_is_redacted():
    traza = [_span("a", None, f"arn:aws:lambda:us-east-1:{CUENTA}:function:x", "s",
                   **{"enduser.id": "4f1c9a2e-0d8b-4a57-9e3c-1b2a3c4d5e6f", "aws.account.id": CUENTA,
                      "http.request.header.authorization": "Bearer eyJhbGciOi.eyJzdWIi.sig"})]
    texto = json.dumps(V.redactar_traza(traza, [CUENTA]))
    assert CUENTA not in texto and "4f1c9a2e" not in texto and "eyJ" not in texto


# ---------------------------------------------------------------- Cost Explorer: one call, recorded first

class _CE:
    def __init__(self):
        self.llamadas = 0

    def get_cost_and_usage(self, **_):
        self.llamadas += 1
        def fila(servicio, tipo, usd):
            return {"Keys": [servicio, tipo], "Metrics": {"UnblendedCost": {"Amount": usd}}}
        return {"ResultsByTime": [
            {"TimePeriod": {"Start": "2026-12-07"}, "Groups": [fila("AWS X-Ray", "Usage", "0.0001"),
                                                              fila("Amazon VPC", "Usage", "0.2"),
                                                              fila("Amazon VPC", "Credit", "-0.2")]},
            {"TimePeriod": {"Start": "2026-12-08"}, "Groups": [fila("Amazon VPC", "Usage", "0.1")]}]}


def test_cost_explorer_is_called_once_and_the_ledger_is_written_first(tmp_path):
    registro, ce = tmp_path / "resultados" / "trazas" / "cost_explorer.json", _CE()
    r = V.costo(ce, ("2026-12-07", "2026-12-09"), registro)
    assert ce.llamadas == 1
    assert r["por_servicio"] == {"AWS X-Ray": 0.0001, "Amazon VPC": 0.3} and r["uso_usd"] == 0.3001
    assert r["periodo"] == {"inicio": "2026-12-07", "fin_exclusivo": "2026-12-09"}
    (llamada,) = json.loads(registro.read_text())
    assert llamada["solicitud"]["TimePeriod"] == {"Start": "2026-12-07", "End": "2026-12-09"}
    assert llamada["solicitud"]["GroupBy"] == [{"Type": "DIMENSION", "Key": "SERVICE"},
                                               {"Type": "DIMENSION", "Key": "RECORD_TYPE"}]
    with pytest.raises(SystemExit, match="already has 1 call"):
        V.costo(ce, ("2026-12-07", "2026-12-08"), registro)
    assert ce.llamadas == 1


@pytest.mark.parametrize("hoy", ["2026-12-06", "2026-12-07"])
def test_the_cost_window_is_refused_until_the_run_s_last_day_is_complete(hoy):
    datos = {"inicio_pila_utc": "2026-12-06T22:06:07+00:00", "fecha_utc": "2026-12-07"}
    with pytest.raises(SystemExit, match="day after the run"):
        V.dias_costo(datos, hoy)


def test_the_cost_window_runs_from_the_stack_s_first_day_to_today_exclusive():
    datos = {"inicio_pila_utc": "2026-12-06T22:06:07+00:00", "fecha_utc": "2026-12-07"}
    assert V.dias_costo(datos, "2026-12-08") == ("2026-12-06", "2026-12-08")


def test_the_simulation_makes_no_call_and_prints_the_plan(capsys):
    assert V.main([]) == 0
    salida = capsys.readouterr().out
    assert "Simulation" in salida and '"tope_total_usd": 0.5' in salida


@pytest.mark.parametrize("fase", ["preguntas", "trazas", "costo"])
def test_a_phase_without_yes_only_simulates(fase, monkeypatch, capsys):
    """Naming a phase is not consent: without --si no live phase runs."""
    llamadas = []
    monkeypatch.setattr(V, f"correr_{fase}", lambda perfil: llamadas.append(perfil))
    assert V.main([fase]) == 0
    assert llamadas == [] and "Simulation" in capsys.readouterr().out


# ---------------------------------------------------------------- retrieving the traces from aws/spans

class _XRay:
    """StartTraceRetrieval and ListRetrievedTraces: `estados` is what each poll answers; the last pages follow."""
    def __init__(self, estados, paginas=((),)):
        self.estados, self.paginas, self.inicios, self.listados = list(estados), list(paginas), [], []

    def start_trace_retrieval(self, **kw):
        self.inicios.append(kw)
        return {"RetrievalToken": f"r{len(self.inicios)}"}

    def list_retrieved_traces(self, **kw):
        self.listados.append(kw)
        if "NextToken" in kw:
            n = int(kw["NextToken"])
            return {"RetrievalStatus": "COMPLETE", "Traces": list(self.paginas[n]),
                    **({"NextToken": str(n + 1)} if n + 1 < len(self.paginas) else {})}
        estado = self.estados.pop(0) if len(self.estados) > 1 else self.estados[0]
        if estado != "COMPLETE":
            return {"RetrievalStatus": estado}
        return {"RetrievalStatus": "COMPLETE", "Traces": list(self.paginas[0]),
                **({"NextToken": "1"} if len(self.paginas) > 1 else {})}


T0, T1 = datetime(2026, 12, 7, tzinfo=timezone.utc), datetime(2026, 12, 7, 1, tzinfo=timezone.utc)


def test_retrieval_polls_until_complete_and_reads_every_page_in_otel():
    xray, esperas = _XRay(["RUNNING", "RUNNING", "COMPLETE"], paginas=([{"Id": "1-a"}], [{"Id": "1-b"}])), []
    trazas = V.recuperar(xray, ["1-a", "1-b"], T0, T1, reloj=lambda: 0.0, dormir=esperas.append)
    assert [t["Id"] for t in trazas] == ["1-a", "1-b"]
    assert xray.inicios == [{"TraceIds": ["1-a", "1-b"], "StartTime": T0, "EndTime": T1}]
    assert all(kw["TraceFormat"] == "OTEL" and kw["RetrievalToken"] == "r1" for kw in xray.listados)
    assert esperas == [V.SONDEO_S, V.SONDEO_S]


def test_retrieval_asks_at_most_a_hundred_ids_at_a_time():
    xray = _XRay(["COMPLETE"])
    V.recuperar(xray, [f"1-{i}" for i in range(150)], T0, T1, reloj=lambda: 0.0, dormir=lambda _: None)
    assert [len(kw["TraceIds"]) for kw in xray.inicios] == [100, 50]


@pytest.mark.parametrize("estado", ["FAILED", "CANCELLED", "TIMEOUT"])
def test_a_failed_retrieval_stops_the_phase(estado):
    with pytest.raises(SystemExit, match=f"ended {estado}"):
        V.recuperar(_XRay([estado]), ["1-a"], T0, T1, reloj=lambda: 0.0, dormir=lambda _: None)


def test_a_retrieval_that_never_completes_stops_at_the_wait_limit():
    relojes, esperas = iter([0.0, V.ESPERA_RECUPERACION_S, V.ESPERA_RECUPERACION_S + 1]), []
    with pytest.raises(SystemExit, match="ended RUNNING"):
        V.recuperar(_XRay(["RUNNING"]), ["1-a"], T0, T1, reloj=lambda: next(relojes), dormir=esperas.append)
    assert esperas == [V.SONDEO_S]                      # the poll at the limit itself still waits once more


def test_each_question_is_judged_and_the_proposal_is_the_redacted_example():
    docs = V.por_id([{"Id": "1-a", "Spans": [{"Id": s["spanId"], "Document": json.dumps(s)} for s in TRAZA]}])
    juicios, ejemplo = V.juzgar_preguntas({"propuesta": ["1-a"], "s06-en": ["1-x"]}, docs,
                                          textos_prohibidos=["Propón"], cuentas=[CUENTA])
    assert juicios["propuesta"][0]["traza"] == "1-a" and juicios["propuesta"][0]["raices"] == 1
    assert len(juicios["propuesta"][0]["bytes_por_span"]) == len(TRAZA)
    assert juicios["s06-en"] == [{"traza": "1-x", **V.juzgar_traza([], textos_prohibidos=[]), "bytes_por_span": []}]
    assert [s["spanId"] for s in ejemplo] == [s["spanId"] for s in TRAZA]


def test_without_a_proposal_trace_there_is_no_example():
    docs = V.por_id([{"Id": "1-a", "Spans": [{"Id": "a", "Document": json.dumps(TRAZA[0])}]}])
    assert V.juzgar_preguntas({"s06-en": ["1-a"]}, docs, textos_prohibidos=[], cuentas=[])[1] is None


def test_the_written_files_are_redacted(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "SALIDA", tmp_path)
    archivo = V.escribir("x.json", {"arn": f"arn:aws:iam::{CUENTA}:role/r"}, [CUENTA])
    assert archivo == tmp_path / "x.json" and CUENTA not in archivo.read_text()


def test_otel_retrievals_name_the_trace_in_w3c_form_and_still_match():
    """Live, 2026-12-07: ListRetrievedTraces in OTEL form returns the Id without the X-Ray '1-' and dashes."""
    docs = {"6b1635f22f43b4de2966dee943ec4834": {"Id": "6b1635f22f43b4de2966dee943ec4834",
                                                 "Spans": [{"Id": "a", "Document": json.dumps(TRAZA[0])}]}}
    juicios, _ = V.juzgar_preguntas({"propuesta": ["1-6b1635f2-2f43b4de2966dee943ec4834"]}, V.por_id(docs.values()),
                                    textos_prohibidos=[], cuentas=[])
    assert juicios["propuesta"][0]["spans"] == 1
    assert set(V.por_id([{"Id": "1-6b1635f2-2f43b4de2966dee943ec4834"}])) == set(V.por_id(docs.values()))
