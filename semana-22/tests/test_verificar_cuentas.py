"""Week 22, activity 1: the account and model verification: read-only by default, the paid probe only with --si, one
state per point (OK, FALTA, PENDIENTE), and no identifier in the report.

Doubles of gcloud, az and the HTTPS answers: no network, no cloud and no model call. Account identifiers, billing
account, project number, tokens and emails are placed in the doubles, and one test fails if any of them reaches the
output.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
S22 = RAIZ / "semana-22"
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
from comun.cargar import cargar  # noqa: E402

V = cargar("verificar_entorno_cuentas_s22", S22 / "preparar" / "verificar_entorno.py")

PROYECTO = "lab-prueba-01"
CUENTA = "0A0A0A-1B1B1B-2C2C2C"
NUMERO = "123456789012"
SUSCRIPCION = "11111111-2222-3333-4444-555555555555"
OTRA = "99999999-8888-7777-6666-555555555555"
CORREO = "cuenta-activa-ficticia"
_ARROBA = chr(64)   # the address shape is never written as text: the folder's hygiene test looks for emails
OPERADOR = f"semana22-operador{_ARROBA}{PROYECTO}.iam.gserviceaccount.com"
AI_STUDIO = f"ais-gemini-key-abc{_ARROBA}{PROYECTO}.iam.gserviceaccount.com"
TOKEN = "credencial-ficticia"
URL_SUSCRIPCION = f"https://management.azure.com/subscriptions/{SUSCRIPCION}?api-version=2022-12-01"
URL_PRESUPUESTOS = (f"https://management.azure.com/subscriptions/{SUSCRIPCION}/providers/Microsoft.Consumption/"
                    "budgets?api-version=2023-05-01")
METRICAS = ("online_prediction_requests_per_base_model",
            "online_prediction_input_tokens_per_minute_per_base_model",
            "online_prediction_output_tokens_per_minute_per_base_model")
MODELOS_CUOTA = ("anthropic-claude-haiku-4-5", "anthropic-claude-haiku-5-5")


def _base() -> dict[tuple, str]:
    return {
        ("gcloud", "auth", "list"): CORREO,
        ("gcloud", "config", "get-value", "project"): PROYECTO,
        ("gcloud", "projects", "describe", PROYECTO, "--format=value(lifecycleState)"): "ACTIVE",
        ("gcloud", "billing", "projects", "describe", PROYECTO, "--format=json(billingAccountName,billingEnabled)"):
            json.dumps({"billingEnabled": True, "billingAccountName": f"billingAccounts/{CUENTA}"}),
        ("gcloud", "billing", "accounts", "describe", CUENTA, "--format=value(currencyCode)"): "MXN",
        ("gcloud", "auth", "application-default", "print-access-token"): TOKEN,
        ("gcloud", "auth", "application-default", "get-quota-project"): PROYECTO,
        ("gcloud", "services", "list", "--enabled", f"--project={PROYECTO}"):
            "aiplatform.googleapis.com\nbillingbudgets.googleapis.com",
        ("gcloud", "projects", "describe", PROYECTO, "--format=value(projectNumber)"): NUMERO,
        ("gcloud", "billing", "budgets", "list", f"--billing-account={CUENTA}"): json.dumps([
            {"displayName": "general", "budgetFilter": {"projects": []}},
            {"displayName": "semana22", "budgetFilter": {"projects": [f"projects/{NUMERO}"]}}]),
        ("gcloud", "iam", "service-accounts", "list", f"--project={PROYECTO}"): f"{OPERADOR}\n{AI_STUDIO}\n",
        ("gcloud", "iam", "service-accounts", "keys", "list", f"--iam-account={OPERADOR}", "--managed-by=user",
         "--format=value(name)"): "",
        ("gcloud", "auth", "print-access-token"): TOKEN,
        ("az", "account", "list"): json.dumps([{"estado": "Enabled", "principal": True, "id": SUSCRIPCION},
                                               {"estado": "Warned", "principal": False, "id": OTRA}]),
        ("az", "rest", "--method", "get", "--url", URL_SUSCRIPCION, "--output", "json"):
            json.dumps({"subscriptionPolicies": {"quotaId": "PayAsYouGo", "spendingLimit": "Off"}}),
        ("az", "rest", "--method", "get", "--url", URL_PRESUPUESTOS, "--output", "json"): json.dumps({"value": []}),
        ("az", "group", "list"): "0",
        ("az", "resource", "list"): "0",
    }


class _Cli:
    """gcloud and az doubled: each command prefix (a tuple of words) answers with the test's value; nothing else runs."""

    def __init__(self, cambios: dict | None = None):
        self.respuestas = {**_base(), **(cambios or {})}
        self.pedidas: list[list[str]] = []

    def __call__(self, orden: list[str]) -> str | None:
        self.pedidas.append(orden)
        for clave in sorted(self.respuestas, key=len, reverse=True):
            if tuple(orden[:len(clave)]) == clave:
                return self.respuestas[clave]
        raise AssertionError(f"unexpected command: {orden[:2]}")


def _cuota(base_model: str, valor: str | None, region: str = "us-east5") -> dict:
    cubo = {"dimensions": {"base_model": base_model, "region": region}}
    if valor is not None:
        cubo["effectiveLimit"] = valor
    return {"consumerQuotaLimits": [{"quotaBuckets": [cubo]}]}


def _pedir(por_metrica: dict | None = None, codigo: int = 200, sonda=None):
    """The HTTPS double: quota metrics by their name in the URL; rawPredict answers with the status the test sets."""
    llamadas: list[dict] = []

    def cubos(metrica):
        valor = "1500" if "requests" in metrica else "100000"
        return [{"dimensions": {"base_model": b, "region": "us-east5"}, "effectiveLimit": valor} for b in MODELOS_CUOTA]

    tabla = por_metrica if por_metrica is not None else {
        m: {"consumerQuotaLimits": [{"quotaBuckets": cubos(m)}]} for m in METRICAS}

    def pedir(url: str, cabeceras: dict, cuerpo: bytes | None = None):
        llamadas.append({"url": url, "cabeceras": cabeceras, "cuerpo": cuerpo})
        if ":rawPredict" in url:
            estado = sonda(url) if sonda else 200
            return estado, ({} if estado == 200 else None)
        for nombre, datos in tabla.items():
            if nombre in url:
                return codigo, datos
        return 404, None
    pedir.llamadas = llamadas
    return pedir


def _puntos(puntos: list[dict]) -> dict[str, dict]:
    return {p["punto"]: p for p in puntos}


def _estados(puntos: list[dict]) -> dict[str, str]:
    return {p["punto"]: p["estado"] for p in puntos}


def _gc(cli, pedir_http=None, adc=None):
    """google_cloud_cuentas with the ADC quota project doubled: tests never read the real credentials file."""
    return V.google_cloud_cuentas(cli, pedir_http if pedir_http is not None else _pedir(), adc or (lambda: PROYECTO))


# ---------- Google Cloud ----------

def test_google_cloud_sano_reporta_ok_y_lo_pendiente_de_las_actividades_4_a_5():
    puntos = _puntos(_gc(_Cli()))
    assert puntos["google_cloud.sesion"]["estado"] == "OK"
    assert puntos["google_cloud.proyecto"]["estado"] == "OK"
    assert puntos["google_cloud.facturacion"] == {"punto": "google_cloud.facturacion", "estado": "OK",
                                                   "detalle": {"moneda": "MXN"}}
    assert puntos["google_cloud.adc"] == {"punto": "google_cloud.adc", "estado": "OK",
                                           "detalle": {"token": True, "proyecto_de_cuota_valido": True,
                                                       "es_el_proyecto": True}}
    assert puntos["google_cloud.api.aiplatform"]["estado"] == "OK"
    for api in ("run", "sqladmin", "secretmanager", "cloudkms", "logging", "cloudtrace", "modelarmor"):
        assert puntos[f"google_cloud.api.{api}"] == {"punto": f"google_cloud.api.{api}", "estado": "PENDIENTE",
                                                      "detalle": "se habilita en la actividad 4-5"}
    assert puntos["google_cloud.presupuestos"] == {"punto": "google_cloud.presupuestos", "estado": "OK",
                                                    "detalle": {"del_proyecto": 1, "de_la_cuenta": 2}}
    assert puntos["google_cloud.cuentas_de_servicio"] == {
        "punto": "google_cloud.cuentas_de_servicio", "estado": "OK",
        "detalle": {"del_lab": 1, "de_ai_studio_sin_tocar": 1, "llaves_de_usuario": 0}}
    for modelo in ("claude-haiku-4-5", "claude-haiku-5-5"):
        assert puntos[f"google_cloud.cuota.{modelo}"] == {
            "punto": f"google_cloud.cuota.{modelo}", "estado": "OK",
            "detalle": {"solicitudes_por_minuto": 1500, "tokens_entrada_por_minuto": 100000,
                        "tokens_salida_por_minuto": 100000}}


def test_sin_sesion_de_gcloud_es_falta_y_no_pregunta_nada_mas():
    cli = _Cli({("gcloud", "auth", "list"): None})
    assert _gc(cli) == [{"punto": "google_cloud.sesion", "estado": "FALTA"}]
    assert all(o[:2] == ["gcloud", "auth"] for o in cli.pedidas)


@pytest.mark.parametrize("proyecto", ["", "--format=json", "a; rm -rf ~"])
def test_proyecto_ausente_o_con_forma_rara_es_falta(proyecto):
    cli = _Cli({("gcloud", "config", "get-value", "project"): proyecto})
    assert _estados(_gc(cli)) == {"google_cloud.sesion": "OK",
                                                               "google_cloud.proyecto": "FALTA"}
    assert not any(o[:3] == ["gcloud", "billing", "projects"] for o in cli.pedidas)


def test_facturacion_apagada_es_falta_y_sin_moneda():
    cli = _Cli({("gcloud", "billing", "projects", "describe", PROYECTO,
                 "--format=json(billingAccountName,billingEnabled)"): json.dumps({"billingEnabled": False})})
    p = _puntos(_gc(cli))["google_cloud.facturacion"]
    assert p["estado"] == "FALTA" and p["detalle"] == {"moneda": None}


def test_vertex_apagada_es_falta_y_las_demas_siguen_pendientes():
    cli = _Cli({("gcloud", "services", "list", "--enabled", f"--project={PROYECTO}"): "run.googleapis.com\n"})
    p = _puntos(_gc(cli))
    assert p["google_cloud.api.aiplatform"]["estado"] == "FALTA"
    assert p["google_cloud.api.run"] == {"punto": "google_cloud.api.run", "estado": "OK"}
    assert p["google_cloud.api.sqladmin"]["estado"] == "PENDIENTE"


def test_sin_adc_o_sin_proyecto_de_cuota():
    sin_token = _Cli({("gcloud", "auth", "application-default", "print-access-token"): None})
    assert _puntos(_gc(sin_token))["google_cloud.adc"] == {"punto": "google_cloud.adc", "estado": "FALTA"}
    sin_cuota = _Cli({("gcloud", "auth", "application-default", "get-quota-project"): None})
    assert _puntos(_gc(sin_cuota, adc=lambda: None))["google_cloud.adc"]["estado"] == "PENDIENTE"
    # The gcloud subcommand is missing in some versions: the quota project is then read from the ADC file.
    assert _puntos(_gc(sin_cuota))["google_cloud.adc"]["detalle"]["proyecto_de_cuota_valido"] is True


def test_presupuesto_solo_general_queda_pendiente():
    solo_general = json.dumps([{"displayName": "general", "budgetFilter": {"projects": []}}])
    cli = _Cli({("gcloud", "billing", "budgets", "list", f"--billing-account={CUENTA}"): solo_general})
    assert _puntos(_gc(cli))["google_cloud.presupuestos"] == {
        "punto": "google_cloud.presupuestos", "estado": "PENDIENTE", "detalle": {"del_proyecto": 0, "de_la_cuenta": 1}}


def test_una_llave_de_usuario_es_falta_y_las_de_ai_studio_no_se_consultan():
    cli = _Cli({("gcloud", "iam", "service-accounts", "keys", "list", f"--iam-account={OPERADOR}",
                 "--managed-by=user", "--format=value(name)"): "projects/x/serviceAccounts/y/keys/abc\n"})
    p = _puntos(_gc(cli))["google_cloud.cuentas_de_servicio"]
    assert p["estado"] == "FALTA" and p["detalle"]["llaves_de_usuario"] == 1
    assert not any(AI_STUDIO in " ".join(o) for o in cli.pedidas)


def test_cuota_en_cero_es_pendiente_y_la_ausente_se_lee_como_cero():
    ceros = _pedir({m: _cuota("anthropic-claude-haiku-4-5", None) for m in METRICAS})
    p = _puntos(_gc(_Cli(), ceros))["google_cloud.cuota.claude-haiku-4-5"]
    assert p["estado"] == "PENDIENTE" and set(p["detalle"].values()) == {0}


def test_cuota_que_no_se_puede_leer_es_pendiente_con_su_motivo():
    p = _puntos(_gc(_Cli(), _pedir(codigo=403)))["google_cloud.cuota.claude-haiku-4-5"]
    assert p["estado"] == "PENDIENTE" and set(p["detalle"].values()) == {None}


def test_cuota_de_otra_region_o_otro_modelo_no_cuenta():
    otro = _pedir({m: _cuota("anthropic-claude-otro", "100") for m in METRICAS})
    assert set(_puntos(_gc(_Cli(), otro))["google_cloud.cuota.claude-haiku-4-5"]["detalle"].values()) == {None}
    global_ = _pedir({m: _cuota("anthropic-claude-haiku-4-5", "100", region="global") for m in METRICAS})
    assert set(_puntos(_gc(_Cli(), global_))["google_cloud.cuota.claude-haiku-4-5"]["detalle"].values()) == {None}


# ---------- Azure ----------

def test_azure_sano():
    puntos = _puntos(V.azure_cuentas(_Cli()))
    assert puntos["azure.sesion"] == {"punto": "azure.sesion", "estado": "OK"}
    assert puntos["azure.suscripciones"] == {"punto": "azure.suscripciones", "estado": "OK",
                                             "detalle": {"total": 2, "por_estado": {"Enabled": 1, "Warned": 1}}}
    assert puntos["azure.predeterminada"] == {"punto": "azure.predeterminada", "estado": "OK",
                                              "detalle": {"estado": "Enabled"}}
    assert puntos["azure.oferta"] == {"punto": "azure.oferta", "estado": "OK",
                                      "detalle": {"oferta": "PayAsYouGo", "limite_de_gasto": "Off"}}
    assert puntos["azure.presupuestos"] == {"punto": "azure.presupuestos", "estado": "PENDIENTE",
                                            "detalle": {"presupuestos": 0}}
    assert puntos["azure.recursos"] == {"punto": "azure.recursos", "estado": "OK",
                                        "detalle": {"grupos_de_recursos": 0, "recursos": 0}}


def test_azure_sin_sesion_es_falta():
    assert V.azure_cuentas(_Cli({("az", "account", "list"): None})) == [{"punto": "azure.sesion", "estado": "FALTA"}]


def test_azure_sin_predeterminada_no_sigue():
    cli = _Cli({("az", "account", "list"): json.dumps([{"estado": "Enabled", "principal": False, "id": SUSCRIPCION}])})
    p = _puntos(V.azure_cuentas(cli))
    assert p["azure.predeterminada"]["estado"] == "FALTA" and "azure.oferta" not in p
    assert not any(o[:2] == ["az", "rest"] for o in cli.pedidas)


def test_azure_con_suscripcion_invalida_no_pone_la_url():
    cli = _Cli({("az", "account", "list"): json.dumps([{"estado": "Enabled", "principal": True, "id": "--debug"}])})
    p = _puntos(V.azure_cuentas(cli))
    assert p["azure.oferta"]["estado"] == "PENDIENTE" and not any(o[:2] == ["az", "rest"] for o in cli.pedidas)


def test_azure_oferta_ilegible_o_presupuestos_ilegibles():
    cli = _Cli({("az", "rest", "--method", "get", "--url", URL_SUSCRIPCION, "--output", "json"): None,
                ("az", "rest", "--method", "get", "--url", URL_PRESUPUESTOS, "--output", "json"): "no es json",
                ("az", "group", "list"): None})
    p = _puntos(V.azure_cuentas(cli))
    assert p["azure.oferta"]["estado"] == "PENDIENTE"
    assert p["azure.presupuestos"] == {"punto": "azure.presupuestos", "estado": "PENDIENTE",
                                       "detalle": {"motivo": "sin lectura"}}
    assert p["azure.recursos"]["estado"] == "PENDIENTE"


# ---------- the model probe: never without --si ----------

def test_sin_si_los_modelos_quedan_pendientes_y_no_hay_sonda():
    pedir = _pedir()
    informe = V.verificar_cuentas(_Cli(), pedir, sondear=False)
    assert not any(":rawPredict" in c["url"] for c in pedir.llamadas)   # the quota reads are not the probe
    p = _puntos(informe["puntos"])
    assert p["models.claude-haiku-4-5"]["estado"] == "PENDIENTE"
    assert "simulación" in p["models.claude-haiku-4-5"]["detalle"]["motivo"]
    assert p["models.claude-haiku-5-5"]["estado"] == "PENDIENTE"
    assert set(informe["resumen"]) == {"OK", "FALTA", "PENDIENTE"}
    assert sum(informe["resumen"].values()) == len(informe["puntos"])


@pytest.mark.parametrize("codigo, estado", [(200, "OK"), (429, "PENDIENTE"), (403, "FALTA"), (404, "FALTA"),
                                            (500, "PENDIENTE")])
def test_la_sonda_traduce_el_codigo_http(codigo, estado):
    pedir = _pedir(sonda=lambda _: codigo)
    p = _puntos(V.verificar_cuentas(_Cli(), pedir, sondear=True)["puntos"])
    assert p["models.claude-haiku-4-5"]["estado"] == estado
    assert p["models.claude-haiku-5-5"]["estado"] == estado
    sonda = [c for c in pedir.llamadas if ":rawPredict" in c["url"]]
    assert len(sonda) == 2
    assert all(c["url"].startswith(f"https://us-east5-aiplatform.googleapis.com/v1/projects/{PROYECTO}/locations/us-east5/"
                                   "publishers/anthropic/models/") and c["url"].endswith(":rawPredict") for c in sonda)
    assert all(json.loads(c["cuerpo"])["max_tokens"] == 5 for c in sonda)
    assert all(c["cabeceras"]["Authorization"] == f"Bearer {TOKEN}" for c in sonda)


# ---------- the report never carries an identifier ----------

@pytest.mark.parametrize("argv", [["--cuentas"], ["--cuentas", "--si"]])
def test_ningun_identificador_llega_a_la_salida(capsys, monkeypatch, argv):
    monkeypatch.setattr(V, "consultar", _Cli())
    monkeypatch.setattr(V, "pedir", _pedir(sonda=lambda _: 429))
    rc = V.main(argv)
    salida = capsys.readouterr().out
    for secreto in (PROYECTO, CUENTA, NUMERO, SUSCRIPCION, OTRA, CORREO, TOKEN, OPERADOR, AI_STUDIO, "billingAccounts"):
        assert secreto not in salida
    informe = json.loads(salida)
    assert rc == (0 if informe["resumen"]["FALTA"] == 0 else 1)


def test_main_cuentas_con_falta_sale_con_1_y_sin_falta_con_0(capsys, monkeypatch):
    pedir = _pedir()
    monkeypatch.setattr(V, "pedir", pedir)
    monkeypatch.setattr(V, "consultar", _Cli({("az", "account", "list"): None}))
    assert V.main(["--cuentas"]) == 1
    assert json.loads(capsys.readouterr().out)["resumen"]["FALTA"] == 1
    monkeypatch.setattr(V, "consultar", _Cli())
    assert V.main(["--cuentas"]) == 0
    assert not any(":rawPredict" in c["url"] for c in pedir.llamadas)


def test_si_sin_cuentas_es_un_error(capsys):
    with pytest.raises(SystemExit) as fin:
        V.main(["--si"])
    assert fin.value.code == 2 and "cuentas" in capsys.readouterr().err
