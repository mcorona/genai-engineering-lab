"""Week 22, activity 1: the account and model verification (`--cuentas`), offline and at $0.

gcloud, az and HTTPS are doubled, except in the tests of `pedir`, which talk to a server on the loopback address. The
doubles hold identifiers and tokens on purpose: one test fails if any of them reaches the output.
"""
from __future__ import annotations

import http.server
import json
import sys
import threading
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))   # last, for comun (shared)
from comun.cargar import cargar  # noqa: E402

V = cargar("verificar_cuentas_s22", RAIZ / "semana-22" / "preparar" / "verificar_entorno.py")

PROYECTO, NUMERO, CUENTA = "lab-prueba-01", "123456789012", "0A0A0A-1B1B1B-2C2C2C"
SUSCRIPCION, OTRA = "11111111-2222-3333-4444-555555555555", "99999999-8888-7777-6666-555555555555"
SA = chr(64) + f"{PROYECTO}.iam.gserviceaccount.com"   # never written as an address: the hygiene test looks for emails
OPERADOR, AI_STUDIO = f"semana22-operador{SA}", f"ais-gemini-key-abc{SA}"
SESION, TOKEN = "cuenta-activa-ficticia", "credencial-ficticia"
ARM = f"az rest --method get --url https://management.azure.com/subscriptions/{SUSCRIPCION}"
FACTURACION = "gcloud billing projects describe"
PRESUPUESTOS = "gcloud billing budgets list"
LLAVES = "gcloud iam service-accounts keys list"
APIS = ("run", "sqladmin", "secretmanager", "cloudkms", "logging", "cloudtrace", "modelarmor")
SANO = {
    "gcloud auth list": SESION,
    "gcloud config get-value project": PROYECTO,
    f"gcloud projects describe {PROYECTO} --format=value(lifecycleState)": "ACTIVE",
    f"gcloud projects describe {PROYECTO} --format=value(projectNumber)": NUMERO,
    FACTURACION: json.dumps({"billingEnabled": True, "billingAccountName": f"billingAccounts/{CUENTA}"}),
    f"gcloud billing accounts describe {CUENTA}": "MXN",
    PRESUPUESTOS: json.dumps([{"displayName": "general"},
                              {"displayName": "semana22", "budgetFilter": {"projects": [f"projects/{NUMERO}"]}}]),
    "gcloud auth application-default print-access-token": TOKEN,
    "gcloud auth print-access-token": TOKEN,
    "gcloud services list": "aiplatform.googleapis.com\nrun.googleapis.com",
    "gcloud iam service-accounts list": f"{OPERADOR}\n{AI_STUDIO}",
    LLAVES: "",
    "az account list": json.dumps([{"estado": "Warned", "principal": False, "id": OTRA},
                                   {"estado": "Enabled", "principal": True, "id": SUSCRIPCION}]),
    f"{ARM}?api": json.dumps({"subscriptionPolicies": {"quotaId": "PayAsYouGo", "spendingLimit": "Off"}}),
    f"{ARM}/providers/Microsoft.Consumption/budgets?api": json.dumps({"value": [{}]}),
    "az group list": "0",
    "az resource list": "3",
}


@pytest.fixture(autouse=True)
def adc(tmp_path, monkeypatch) -> Path:
    """A credentials file of the test: the real one is never read."""
    ruta = tmp_path / "adc.json"
    ruta.write_text(json.dumps({"quota_project_id": PROYECTO, "refresh_token": TOKEN}), encoding="utf-8")
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", str(ruta))
    return ruta


def _cli(cambios: dict | None = None):
    """The command line doubled: the longest prefix that matches answers, and an unknown command is an error."""
    respuestas, pedidas = {**SANO, **(cambios or {})}, []

    def consultar(orden):
        pedidas.append(" ".join(orden))
        return respuestas[max((k for k in respuestas if pedidas[-1].startswith(k)), key=len)]
    return consultar, pedidas


LIMITES = {"requests": 1500, "input": 100_000, "output": 20_000}


def _cubo(base: str, limite, **dimensiones) -> dict:
    return {"dimensions": {"base_model": base, **dimensiones}, **({} if limite is None else {"effectiveLimit": str(limite)})}


def _http(limites: dict = LIMITES, estado: int = 200, sonda: int = 429, cuerpo: dict | None = None):
    """HTTPS doubled: the probe, and each quota metric in the shape of Google's answer: the default bucket, which has no
    dimensions, and the bucket of the model among others that do not count."""
    llamadas = []

    def pedir(url, cabeceras, datos=None):
        llamadas.append((url, cabeceras, datos))
        if url.endswith(":rawPredict"):
            return sonda, None
        metrica = url.split("%2F")[1].split("?")[0]
        limite = next(v for k, v in limites.items() if k in metrica)
        cubos = ([_cubo("anthropic-claude-haiku-4-5", 9), _cubo("anthropic-claude-haiku", limite)]
                 if metrica.startswith("us_multi_region_") else
                 [_cubo("anthropic-claude-haiku-4-5", 7, region="europe-west1"), _cubo("anthropic-claude-haiku", 8, region="us-east5"),
                  _cubo("anthropic-claude-haiku-4-5", limite, region="us-east5")])
        if estado != 200:
            return estado, None   # as `pedir`: an error has no object
        return 200, cuerpo if cuerpo is not None else {"consumerQuotaLimits": [{}, {"quotaBuckets": [{"effectiveLimit": "60"}, *cubos]}]}
    return pedir, llamadas


def _informe(cambios: dict | None = None, http_=None, sondear: bool = False) -> dict[str, tuple]:
    """Each point of the report as (state, detail)."""
    informe = V.verificar_cuentas(_cli(cambios)[0], (http_ or _http())[0], sondear)
    return {p["punto"]: (p["estado"], p.get("detalle")) for p in informe["puntos"]}


def _cuota(lugar: str, solicitudes, entrada, salida) -> dict:
    return {"lugar": lugar, "solicitudes_por_minuto": solicitudes, "tokens_entrada_por_minuto": entrada,
            "tokens_salida_por_minuto": salida}


# ---------- every point, on healthy accounts ----------

def test_cuentas_sanas():
    pendiente, simulada = ("PENDIENTE", "se habilita en la actividad 4-5"), ("PENDIENTE", {"motivo": "simulación: falta --si"})
    assert _informe() == {
        "google_cloud.sesion": ("OK", None), "google_cloud.proyecto": ("OK", None),
        "google_cloud.facturacion": ("OK", {"moneda": "MXN"}),
        "google_cloud.adc": ("OK", {"proyecto_de_cuota_es_el_proyecto": True}),
        "google_cloud.api.aiplatform": ("OK", None), "google_cloud.api.run": ("OK", None),
        **{f"google_cloud.api.{a}": pendiente for a in APIS[1:]},
        "google_cloud.presupuestos": ("OK", {"del_proyecto": 1, "de_la_cuenta": 2}),
        "google_cloud.cuentas_de_servicio": ("OK", {"del_lab": 1, "de_ai_studio_sin_tocar": 1, "llaves_de_usuario": 0}),
        "google_cloud.cuota.claude-haiku-4-5": ("OK", _cuota("us-east5", 1500, 100_000, 20_000)),
        "google_cloud.cuota.claude-haiku-5-5": ("OK", _cuota("us", 1500, 100_000, 20_000)),
        "azure.sesion": ("OK", None),
        "azure.suscripciones": ("OK", {"total": 2, "por_estado": {"Warned": 1, "Enabled": 1}}),
        "azure.predeterminada": ("OK", {"estado": "Enabled"}),
        "azure.oferta": ("OK", {"oferta": "PayAsYouGo", "limite_de_gasto": "Off"}),
        "azure.presupuestos": ("OK", {"presupuestos": 1}),
        "azure.recursos": ("OK", {"grupos_de_recursos": 0, "recursos": 3}),
        "models.claude-haiku-4-5": simulada, "models.claude-haiku-5-5": simulada}


# ---------- each point when something is missing or cannot be read ----------

SIN_LECTURA = ("PENDIENTE", {"motivo": "sin lectura"})


@pytest.mark.parametrize("cambios, punto, esperado", [
    ({FACTURACION: "{}"}, "google_cloud.facturacion", ("FALTA", {"moneda": None})),
    ({FACTURACION: None}, "google_cloud.facturacion", ("PENDIENTE", {"moneda": None})),
    ({FACTURACION: None}, "google_cloud.presupuestos", SIN_LECTURA),
    ({"gcloud auth application-default print-access-token": None}, "google_cloud.adc", ("FALTA", None)),
    ({"gcloud services list": "run.googleapis.com"}, "google_cloud.api.aiplatform", ("FALTA", None)),
    ({"gcloud services list": None}, "google_cloud.api.aiplatform", ("PENDIENTE", "sin lectura")),
    ({"gcloud services list": None}, "google_cloud.api.run", ("PENDIENTE", "sin lectura")),
    ({PRESUPUESTOS: None}, "google_cloud.presupuestos", SIN_LECTURA),
    ({PRESUPUESTOS: "{}"}, "google_cloud.presupuestos", SIN_LECTURA),
    ({PRESUPUESTOS: json.dumps([{"budgetFilter": {"projects": [f"projects/9{NUMERO}"]}}])},   # another project's
     "google_cloud.presupuestos", ("PENDIENTE", {"del_proyecto": 0, "de_la_cuenta": 1})),
    ({PRESUPUESTOS: json.dumps([{"budgetFilter": {"projects": [f"projects/{PROYECTO}"]}}])},
     "google_cloud.presupuestos", ("OK", {"del_proyecto": 1, "de_la_cuenta": 1})),
    ({"gcloud iam service-accounts list": None}, "google_cloud.cuentas_de_servicio", SIN_LECTURA),
    ({LLAVES: None}, "google_cloud.cuentas_de_servicio",
     ("PENDIENTE", {"del_lab": 1, "de_ai_studio_sin_tocar": 1, "llaves_de_usuario": None})),
    ({LLAVES: "llave-1\nllave-2"}, "google_cloud.cuentas_de_servicio",
     ("FALTA", {"del_lab": 1, "de_ai_studio_sin_tocar": 1, "llaves_de_usuario": 2})),
    ({"gcloud auth print-access-token": None}, "google_cloud.cuota.claude-haiku-4-5", SIN_LECTURA),
    ({"gcloud auth print-access-token": f"{TOKEN}\naviso"},   # http.client would name it in its error
     "google_cloud.cuota.claude-haiku-4-5", SIN_LECTURA),
    ({f"{ARM}?api": None}, "azure.oferta", ("PENDIENTE", {"oferta": None, "limite_de_gasto": None})),
    ({f"{ARM}?api": '{"subscriptionPolicies": {"quotaId": "X"}}'}, "azure.oferta",
     ("PENDIENTE", {"oferta": "X", "limite_de_gasto": None})),
    ({f"{ARM}/providers/Microsoft.Consumption/budgets?api": "no es json"}, "azure.presupuestos", SIN_LECTURA),
    ({f"{ARM}/providers/Microsoft.Consumption/budgets?api": '{"value": []}'}, "azure.presupuestos",
     ("PENDIENTE", {"presupuestos": 0})),
    ({"az group list": None}, "azure.recursos", ("PENDIENTE", {"grupos_de_recursos": None, "recursos": 3})),
    ({"az resource list": "x"}, "azure.recursos", ("PENDIENTE", {"grupos_de_recursos": 0, "recursos": None})),
])
def test_lo_que_falta_y_lo_que_no_se_pudo_leer(cambios, punto, esperado):
    assert _informe(cambios)[punto] == esperado


@pytest.mark.parametrize("cambios, puntos", [
    ({"gcloud auth list": None}, {"google_cloud.sesion": ("FALTA", None)}),
    ({"gcloud config get-value project": "--format=json"},   # an option, not a project
     {"google_cloud.sesion": ("OK", None), "google_cloud.proyecto": ("FALTA", None)}),
    ({f"gcloud projects describe {PROYECTO} --format=value(lifecycleState)": "DELETE_REQUESTED"},
     {"google_cloud.sesion": ("OK", None), "google_cloud.proyecto": ("FALTA", None)}),
])
def test_sin_sesion_o_sin_proyecto_google_cloud_no_sigue(cambios, puntos):
    consultar, pedidas = _cli(cambios)
    assert {p["punto"]: (p["estado"], p.get("detalle")) for p in V.google_cloud_cuentas(consultar, _http()[0])} == puntos
    assert not any("billing" in o or "services list" in o for o in pedidas)


@pytest.mark.parametrize("suscripciones, puntos", [
    (None, {"azure.sesion": "FALTA"}),
    ("[]", {"azure.sesion": "FALTA"}),
    (json.dumps([{"estado": "Enabled", "principal": False, "id": SUSCRIPCION}]),
     {"azure.sesion": "OK", "azure.suscripciones": "OK", "azure.predeterminada": "FALTA"}),
    (json.dumps([{"estado": "Enabled", "principal": True, "id": "--debug"}]),   # never placed in a URL
     {"azure.sesion": "OK", "azure.suscripciones": "OK", "azure.predeterminada": "FALTA"}),
])
def test_azure_no_sigue_sin_sesion_ni_suscripcion_valida(suscripciones, puntos):
    consultar, pedidas = _cli({"az account list": suscripciones})
    assert {p["punto"]: p["estado"] for p in V.azure_cuentas(consultar)} == puntos
    assert len(pedidas) == 1


def test_las_cuentas_de_ai_studio_no_se_consultan():
    consultar, pedidas = _cli()
    V.google_cloud_cuentas(consultar, _http()[0])
    assert [o for o in pedidas if o.startswith(LLAVES)] == [f"{LLAVES} --iam-account={OPERADOR} --managed-by=user "
                                                            "--format=value(name)"]


# ---------- the quota project of the credentials file ----------

@pytest.mark.parametrize("contenido", ["{}", "no es json", '{"quota_project_id": "otro-proyecto"}', None])
def test_adc_sin_este_proyecto_de_cuota_queda_pendiente(adc, contenido):
    adc.unlink() if contenido is None else adc.write_text(contenido, encoding="utf-8")
    assert _informe()["google_cloud.adc"] == ("PENDIENTE", {"proyecto_de_cuota_es_el_proyecto": False})


def test_adc_por_omision_esta_en_la_carpeta_de_gcloud(tmp_path, monkeypatch):
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS")
    monkeypatch.setenv("HOME", str(tmp_path))
    carpeta = tmp_path / ".config" / "gcloud"
    carpeta.mkdir(parents=True)
    (carpeta / "application_default_credentials.json").write_text('{"quota_project_id": "x"}', encoding="utf-8")
    assert V.proyecto_de_cuota() == "x"


# ---------- quotas ----------

@pytest.mark.parametrize("http_, estado, valores", [
    ({"limites": {**LIMITES, "input": 0}}, "PENDIENTE", (1500, 0, 20_000)),
    ({"limites": {**LIMITES, "output": None}}, "PENDIENTE", (1500, 100_000, 0)),   # the API omits a quota of 0
    ({"limites": {**LIMITES, "requests": -1}}, "OK", (-1, 100_000, 20_000)),       # unlimited
    ({"estado": 403}, "PENDIENTE", (None, None, None)),
    ({"cuerpo": {}}, "PENDIENTE", (None, None, None)),
    ({"cuerpo": {"consumerQuotaLimits": ["x"]}}, "PENDIENTE", (None, None, None)),
    ({"limites": {**LIMITES, "input": "x"}}, "PENDIENTE", (1500, None, 20_000)),
])
def test_las_cuotas_de_cada_modelo_en_su_lugar(http_, estado, valores):
    informe = _informe(http_=_http(**http_))
    assert informe["google_cloud.cuota.claude-haiku-4-5"] == (estado, _cuota("us-east5", *valores))
    assert informe["google_cloud.cuota.claude-haiku-5-5"] == (estado, _cuota("us", *valores))


# ---------- the paid probe ----------

@pytest.mark.parametrize("codigo, estado, motivo", [
    (200, "OK", "vivo"), (429, "PENDIENTE", "cuota pendiente"), (403, "FALTA", "no habilitado o sin permiso"),
    (404, "FALTA", "ID o región incorrectos"), (0, "PENDIENTE", "sin respuesta"), (500, "PENDIENTE", "sin clasificar"),
])
def test_la_sonda_traduce_el_codigo_http(codigo, estado, motivo):
    informe = _informe(http_=_http(sonda=codigo), sondear=True)
    for modelo in ("claude-haiku-4-5", "claude-haiku-5-5"):
        assert informe[f"models.{modelo}"] == (estado, {"http": codigo, "motivo": motivo})


def test_la_sonda_llama_una_vez_a_cada_modelo_donde_se_ofrece():
    """Claude Haiku 5.5 has no single-region endpoint for online calls: its US one is the multi-region."""
    pedir, llamadas = _http()
    V.verificar_cuentas(_cli()[0], pedir, True)
    sondas = [ll for ll in llamadas if ll[2] is not None]
    ruta = f"v1/projects/{PROYECTO}/locations"
    assert [url for url, _, _ in sondas] == [
        f"https://us-east5-aiplatform.googleapis.com/{ruta}/us-east5/publishers/anthropic/models/claude-haiku-4-5:rawPredict",
        f"https://aiplatform.us.rep.googleapis.com/{ruta}/us/publishers/anthropic/models/claude-haiku-5-5:rawPredict"]
    assert all(json.loads(datos)["max_tokens"] == 5 and c["Authorization"] == f"Bearer {TOKEN}" for _, c, datos in sondas)


@pytest.mark.parametrize("cambios", [{"gcloud auth print-access-token": None}, {"gcloud config get-value project": ""}])
def test_sin_token_o_sin_proyecto_no_hay_sonda(cambios):
    http_ = _http()
    assert _informe(cambios, http_, sondear=True)["models.claude-haiku-4-5"] == ("PENDIENTE", {"motivo": "sin sesión"})
    assert [ll for ll in http_[1] if ll[2] is not None] == []


# ---------- the HTTPS request, against a local server ----------

@pytest.fixture
def servidor():
    vistas = []

    class Manejador(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            vistas.append((self.command, self.path, self.headers.get("Authorization")))
            codigo, _, cuerpo = self.path[1:].partition("/")
            self.send_response(int(codigo))
            if codigo == "302":
                self.send_header("Location", "/200/destino")
            self.end_headers()
            self.wfile.write(b'{"a": 1}' if cuerpo == "json" else b"texto")
        do_POST = do_GET

        def log_message(self, *_):
            pass

    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}", vistas
    s.shutdown()
    s.server_close()


@pytest.mark.parametrize("ruta, datos, esperado", [
    ("/200/json", None, (200, {"a": 1})), ("/200/json", b"{}", (200, {"a": 1})), ("/200/otro", None, (200, None)),
    ("/429/json", b"{}", (429, None)),
])
def test_pedir_devuelve_el_codigo_y_el_objeto(servidor, ruta, datos, esperado):
    base, vistas = servidor
    assert V.pedir(base + ruta, {"Authorization": "x"}, datos) == esperado
    assert vistas == [("GET" if datos is None else "POST", ruta, "x")]


def test_pedir_no_sigue_una_redireccion(servidor):
    """Following it would send the token to the host the answer names."""
    base, vistas = servidor
    assert V.pedir(f"{base}/302/x", {"Authorization": "x"}) == (302, None)
    assert [ruta for _, ruta, _ in vistas] == ["/302/x"]


def test_pedir_sin_servidor():
    assert V.pedir("http://127.0.0.1:9/", {}) == (0, None)


# ---------- the command ----------

@pytest.mark.parametrize("argv, sondas", [(["--cuentas"], 0), (["--cuentas", "--si"], 2), (["--cuentas", "--yes"], 2)])
def test_el_informe_no_lleva_identificadores_y_solo_si_gasta(capsys, monkeypatch, argv, sondas):
    (consultar, pedidas), (pedir, llamadas) = _cli(), _http()
    monkeypatch.setattr(V, "consultar", consultar)
    monkeypatch.setattr(V, "pedir", pedir)
    assert V.main(argv) == 0
    salida = capsys.readouterr().out
    secretos = (PROYECTO, NUMERO, CUENTA, SUSCRIPCION, OTRA, SESION, TOKEN, "gserviceaccount", "billingAccounts")
    assert [s for s in secretos if s in salida] == []
    assert "simulación" in salida or sondas   # for a person: accents as they are
    assert len([ll for ll in llamadas if ll[2] is not None]) == sondas
    verbos = {"create", "delete", "enable", "disable", "update", "set", "apply", "login", "post", "put", "patch"}
    assert [o for o in pedidas if verbos & set(o.split())] == []


def test_algo_que_falta_sale_con_1(capsys, monkeypatch):
    monkeypatch.setattr(V, "consultar", _cli({"az account list": None})[0])
    monkeypatch.setattr(V, "pedir", _http()[0])
    assert V.main(["--cuentas"]) == 1
    resumen = json.loads(capsys.readouterr().out)["resumen"]
    assert resumen == {"OK": 10, "FALTA": 1, "PENDIENTE": 8}


@pytest.mark.parametrize("argv", [["--si"], ["--ci", "--cuentas"]])
def test_opciones_que_no_van_juntas(capsys, argv):
    with pytest.raises(SystemExit) as fin:
        V.main(argv)
    assert fin.value.code == 2 and "--cuentas" in capsys.readouterr().err
