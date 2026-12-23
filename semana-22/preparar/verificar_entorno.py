"""Week 22, preparation: readiness check that costs $0, changes nothing and prints no identifier.

    uv run --group semana22 python semana-22/preparar/verificar_entorno.py --ci
    uv run --group semana22 python semana-22/preparar/verificar_entorno.py
    uv run --group semana22 python semana-22/preparar/verificar_entorno.py --cuentas [--si]

It runs the checks every week shares (`semana-20/preparar/verificar_entorno.py`) with this week's pins, hand-off and
week, and on the Mac it asks the command line tools, read-only:
- Google Cloud: the gcloud session, the active project, its billing, the enabled APIs, the week 12 and week 22 service
  accounts (present or deleted), whether the operator can be impersonated, and the budgets by name;
- Azure: whether the CLI has a session, and how many subscriptions are enabled;
- Terraform: the installed version against the pin.

Required on the Mac: the session, the project, its billing and the Vertex AI API. The rest is reported: the operator
account and the week's budget are created in activity 5, Terraform is first applied there, and Azure is optional.

--cuentas (activity 1) reports the accounts and the models instead, one state per point: OK, FALTA (missing) or
PENDIENTE (not needed yet, waiting for someone, or not readable). It adds the billing currency, the quota project of
the Application Default Credentials, user-managed keys, the offer and spending limit of the default Azure subscription,
and the Vertex AI quotas of the two Claude models. The exit code is 1 if a point is FALTA. A session that cannot be
read counts as FALTA, so the check never passes without having looked.

--si, only with --cuentas, is the one option that costs: it sends each model one request of at most 5 output tokens.

What it does not do: read a price or a bill. Each billing query needs Manuel's OK.

The report holds only booleans, counts, versions and names this file already knows: never an email, a project, an
account, a subscription or a token. `null` means the query was refused or failed, which is not evidence of absence.
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from typing import NamedTuple

AQUI = Path(__file__).absolute().parent
S22 = AQUI.parent
RAIZ = S22.parent
S19, S21 = RAIZ / "semana-19", RAIZ / "semana-21"
if str(S19) not in sys.path:
    sys.path.append(str(S19))   # last, for comun (shared): never ahead of what is already there
from comun.cargar import cargar  # noqa: E402

S20V = cargar("verificar_entorno_s20", RAIZ / "semana-20" / "preparar" / "verificar_entorno.py")
V = json.loads((AQUI / "versiones.json").read_text(encoding="utf-8"))
TRASPASO = {
    "traspaso de la semana 21": (S21 / "README.md", r"^## Hand-off to week 22$"),
    "casos del corpus": (S21 / "corpus" / "casos.jsonl", None),
    "variantes del corpus": (S21 / "corpus" / "variantes.jsonl", None),
    "oráculos": (S21 / "oraculos" / "indice.py", r"^def evaluar\("),
    "arnés": (S21 / "arnes" / "correr.py", r"^def ejecutar_modulo\("),
    "contrato de la observación": (S21 / "arnes" / "esquema_resultado.json", None),
    "modelo de amenazas, primera frontera": (S19 / "seguridad" / "threat_model.md", r"^## F1 · "),
    "modelo de amenazas, última frontera": (S19 / "seguridad" / "threat_model.md", r"^### F11 · "),
    "modelo.invocar": (S19 / "agente" / "modelo.py", r"^def invocar\("),
    "capa determinista": (S19 / "agente" / "capa_determinista.py", r"^def revisar_herramienta\("),
    "modelo de cotización v4": (S19 / "costos" / "modelo.py", r'^\s+"v4": '),
    "regla de la semana 10": (S19 / "eval" / "eval_aws.py", r"^def regla_semana10\("),
    "verificador de la semana 13": (RAIZ / "semana-13" / "agente" / "verificar.py", r"^def verificar\("),
    "evaluadores de la semana 17": (RAIZ / "semana-17" / "trayectorias" / "evaluadores.py", r"^def evaluar\("),
    "detalle de la corrida optimizada": (RAIZ / "semana-20" / "resultados" / "optimizado_detalle.jsonl", None),
    "detalle de las tareas de la ronda 2": (S21 / "resultados" / "dorado_ronda2_detalle.jsonl", None),
    "fundación de Google Cloud": (RAIZ / "semana-12" / "README.md", r"^## 1\. Accounts, permissions and cost control$"),
}
ESPERA_S = 60
# gcloud offers to enable a missing API when it can ask: here it can neither ask nor offer. Terraform calls no server.
SIN_PREGUNTAS = {"CLOUDSDK_CORE_DISABLE_PROMPTS": "1", "CLOUDSDK_CORE_SHOULD_PROMPT_TO_ENABLE_API": "false",
                 "CHECKPOINT_DISABLE": "1"}
VERTEX = "aiplatform.googleapis.com"
APIS = (VERTEX, "run.googleapis.com", "sqladmin.googleapis.com", "secretmanager.googleapis.com",
        "cloudkms.googleapis.com", "modelarmor.googleapis.com", "cloudtrace.googleapis.com",
        "billingbudgets.googleapis.com", "iamcredentials.googleapis.com")
OPERADOR = "semana22-operador"
CUENTAS = ("semana12-operador", "semana12-ci", OPERADOR)
PRESUPUESTOS = ("semana12", "semana22")
PROYECTO = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]")   # Google's own format; it also keeps an option out of argv
FACTURACION = re.compile(r"billingAccounts/([0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6})")


def consultar(orden: list[str]) -> str | None:
    """What a read-only command prints, or None if the tool is missing, fails or does not answer in time. Its error
    text is dropped: it can name the account."""
    try:
        r = subprocess.run(orden, env={**os.environ, **SIN_PREGUNTAS}, stdin=subprocess.DEVNULL, capture_output=True,
                           encoding="utf-8", errors="replace", timeout=ESPERA_S)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def _json(texto: str | None, tipo: type):
    """The JSON value of that type (dict or list) a tool printed, or None if it printed anything else."""
    try:
        datos = json.loads(texto or "")
    except ValueError:
        return None
    return datos if isinstance(datos, tipo) else None


def _presentes(salida: str | None, nombres: dict[str, str]) -> dict[str, bool | None]:
    """Which names have their value on a line of the tool's answer; None for each if there was no answer."""
    return {n: None if salida is None else valor in salida.splitlines() for n, valor in nombres.items()}


def _facturacion(texto: str | None) -> tuple[bool | None, str | None]:
    """Whether the project's billing is enabled (None if the answer does not say), and the account to ask about."""
    datos = _json(texto, dict)
    habilitada = None if datos is None else datos.get("billingEnabled", False)
    if not isinstance(habilitada, bool):
        return None, None
    cuenta = FACTURACION.fullmatch(str(datos.get("billingAccountName")))
    return habilitada, cuenta.group(1) if habilitada and cuenta else None


def _proyecto_activo(consultar) -> str | None:
    """The configured project, if it has a project's format and Google Cloud says it is active."""
    proyecto = consultar(["gcloud", "config", "get-value", "project"]) or ""
    if not PROYECTO.fullmatch(proyecto):
        return None
    estado = consultar(["gcloud", "projects", "describe", proyecto, "--format=value(lifecycleState)"])
    return proyecto if estado == "ACTIVE" else None


def google_cloud(consultar) -> dict:
    """The state of the week 12 project, read-only. It stops at the first thing without which the rest has no answer."""
    if not consultar(["gcloud", "auth", "list", "--filter=status:ACTIVE", "--format=value(account)"]):
        return {"sesion": False}
    proyecto = _proyecto_activo(consultar)
    if proyecto is None:
        return {"sesion": True, "proyecto_activo": False}
    del_proyecto = f"--project={proyecto}"
    facturacion, cuenta = _facturacion(consultar(
        ["gcloud", "billing", "projects", "describe", proyecto, "--format=json(billingAccountName,billingEnabled)"]))
    apis = consultar(["gcloud", "services", "list", "--enabled", del_proyecto, "--format=value(config.name)"])
    correos = {n: f"{n}@{proyecto}.iam.gserviceaccount.com" for n in CUENTAS}
    cuentas = _presentes(consultar(
        ["gcloud", "iam", "service-accounts", "list", del_proyecto, "--format=value(email)"]), correos)
    presupuestos = consultar(["gcloud", "billing", "budgets", "list", f"--billing-account={cuenta}",
                              "--format=value(displayName)"]) if cuenta else None
    return {
        "sesion": True, "proyecto_activo": True, "facturacion": facturacion,
        "apis": _presentes(apis, {a: a for a in APIS}),
        "cuentas_de_servicio": cuentas,
        # The token is only tested for existence; it is never kept or printed.
        "suplantacion_operador": bool(consultar(
            ["gcloud", "auth", "print-access-token", f"--impersonate-service-account={correos[OPERADOR]}"]))
        if cuentas[OPERADOR] else None,
        "presupuestos": _presentes(presupuestos, {p: p for p in PRESUPUESTOS}),
    }


def azure(consultar) -> dict:
    """Whether the Azure CLI has a session, and how many subscriptions are enabled. It asks the server: the local list
    outlives an expired session. No name or identifier is asked."""
    estados = consultar(["az", "account", "list", "--all", "--refresh", "--query", "[].state", "--output", "tsv"])
    if not estados:
        return {"sesion": False}
    return {"sesion": True, "suscripciones_activas": estados.splitlines().count("Enabled")}


def terraform(consultar) -> dict:
    """The installed Terraform against the pin, as versions.tf reads it (`~>`): the same minor, that patch or later."""
    instalado = str((_json(consultar(["terraform", "version", "-json"]), dict) or {}).get("terraform_version"))
    if not re.fullmatch(r"\d+\.\d+\.\d+", instalado):
        return {"instalado": None, "ok": False}
    *menor, parche = map(int, instalado.split("."))
    *menor_fijado, parche_fijado = map(int, V["terraform"]["version"].split("."))
    return {"instalado": instalado, "ok": menor == menor_fijado and parche >= parche_fijado}


def nubes(_: argparse.Namespace) -> tuple[dict, list[bool]]:
    """Mac mode: what the three tools report, and the result of each required check (all of Google Cloud's)."""
    g = google_cloud(consultar)
    requeridos = [g.get("facturacion") is True, g.get("apis", {}).get(VERTEX) is True]
    return {"google_cloud": g, "azure": azure(consultar), "terraform": terraform(consultar)}, requeridos


# ---------- --cuentas: the accounts and the models, one state per point ----------

ESTADO = {True: "OK", False: "FALTA", None: "PENDIENTE"}
APIS_ACTIVIDADES = ("run", "sqladmin", "secretmanager", "cloudkms", "logging", "cloudtrace", "modelarmor")
SUSCRIPCION = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")   # it also keeps an option out of the URL
SIN_LECTURA = {"motivo": "sin lectura"}


class Modelo(NamedTuple):
    """Where a model answers online with processing in the US, and how its quota is named there."""
    lugar: str
    servidor: str
    cuota: str
    metrica: str   # the prefix of the quota metrics of that kind of endpoint


MODELOS = {
    "claude-haiku-4-5": Modelo(cuota="anthropic-claude-haiku-4-5", metrica="", lugar="us-east5",
                               servidor="us-east5-aiplatform.googleapis.com"),
    # From Claude 4.7 on there is no single-region endpoint, and the quota is shared by the model's lineage.
    "claude-haiku-5-5": Modelo(cuota="anthropic-claude-haiku", metrica="us_multi_region_", lugar="us",
                               servidor="aiplatform.us.rep.googleapis.com"),
}
METRICAS = {"solicitudes_por_minuto": "online_prediction_requests_per_base_model",
            "tokens_entrada_por_minuto": "online_prediction_input_tokens_per_minute_per_base_model",
            "tokens_salida_por_minuto": "online_prediction_output_tokens_per_minute_per_base_model"}
SONDA = json.dumps({"anthropic_version": "vertex-2023-10-16", "max_tokens": 5,
                    "messages": [{"role": "user", "content": "ping"}]}).encode()
RESPUESTAS = {200: ("OK", "vivo"), 429: ("PENDIENTE", "cuota pendiente"), 403: ("FALTA", "no habilitado o sin permiso"),
              404: ("FALTA", "ID o región incorrectos"), 0: ("PENDIENTE", "sin respuesta")}


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        """None: the redirection is an answer like any other. Following it would send the token to another host."""


def pedir(url: str, cabeceras: dict, datos: bytes | None = None) -> tuple[int, dict | None]:
    """The status of one HTTPS request and its JSON object, if it is one; status 0 without an answer. An error's body
    is dropped: it can name the project."""
    peticion = urllib.request.Request(url, data=datos, headers=cabeceras)
    try:
        with urllib.request.build_opener(_SinRedireccion).open(peticion, timeout=ESPERA_S) as r:
            return r.status, _json(r.read().decode("utf-8", "replace"), dict)
    except urllib.error.HTTPError as e:
        return e.code, None
    except (OSError, http.client.HTTPException):
        return 0, None


def _punto(nombre: str, estado: str, detalle=None) -> dict:
    return {"punto": nombre, "estado": estado, **({} if detalle is None else {"detalle": detalle})}


def _token(consultar) -> dict | None:
    """The authorization header of the gcloud session, or None without a token. Anything but one printable word is
    refused: http.client rejects a header with a line break in an error that quotes it."""
    token = consultar(["gcloud", "auth", "print-access-token"]) or ""
    if not re.fullmatch(r"[!-~]+", token):
        return None
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def proyecto_de_cuota() -> str | None:
    """The quota project in the Application Default Credentials file (gcloud has no command that reads it). Nothing
    else leaves this function: the file also holds a refresh token."""
    ruta = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "~/.config/gcloud/application_default_credentials.json")
    try:
        texto = Path(ruta).expanduser().read_text(encoding="utf-8")
    except (OSError, ValueError):
        return None
    return (_json(texto, dict) or {}).get("quota_project_id")


def _adc(consultar, proyecto: str) -> dict:
    if not consultar(["gcloud", "auth", "application-default", "print-access-token"]):
        return _punto("google_cloud.adc", "FALTA")
    propio = proyecto_de_cuota() == proyecto
    return _punto("google_cloud.adc", ESTADO[propio or None], {"proyecto_de_cuota_es_el_proyecto": propio})


def _apis(consultar, proyecto: str) -> list[dict]:
    """Vertex AI, required, and the APIs that activities 4 and 5 enable, which are not missing before then."""
    nombre = "google_cloud.api.{}".format
    salida = consultar(["gcloud", "services", "list", "--enabled", f"--project={proyecto}", "--format=value(config.name)"])
    if salida is None:
        return [_punto(nombre(a), "PENDIENTE", "sin lectura") for a in ("aiplatform", *APIS_ACTIVIDADES)]
    habilitadas = salida.split()
    return [_punto(nombre("aiplatform"), ESTADO[VERTEX in habilitadas]),
            *(_punto(nombre(a), "OK") if f"{a}.googleapis.com" in habilitadas
              else _punto(nombre(a), "PENDIENTE", "se habilita en la actividad 4-5") for a in APIS_ACTIVIDADES)]


def _presupuestos(consultar, proyecto: str, cuenta: str | None) -> dict:
    """How many budgets of the billing account are scoped to this project, which Google names by number or by ID."""
    datos = _json(consultar(["gcloud", "billing", "budgets", "list", f"--billing-account={cuenta}", "--format=json"])
                  if cuenta else None, list)
    if datos is None:
        return _punto("google_cloud.presupuestos", "PENDIENTE", SIN_LECTURA)
    numero = consultar(["gcloud", "projects", "describe", proyecto, "--format=value(projectNumber)"])
    propios = {f"projects/{proyecto}", f"projects/{numero}"}
    del_proyecto = sum(bool(propios & set(p.get("budgetFilter", {}).get("projects", []))) for p in datos)
    return _punto("google_cloud.presupuestos", ESTADO[bool(del_proyecto) or None],
                  {"del_proyecto": del_proyecto, "de_la_cuenta": len(datos)})


def _cuentas_de_servicio(consultar, proyecto: str) -> dict:
    """No lab account may have a user-managed key. AI Studio's own accounts are counted and left alone."""
    salida = consultar(["gcloud", "iam", "service-accounts", "list", f"--project={proyecto}", "--format=value(email)"])
    if salida is None:
        return _punto("google_cloud.cuentas_de_servicio", "PENDIENTE", SIN_LECTURA)
    correos = salida.split()
    lab = [c for c in correos if not c.startswith("ais-gemini-key-")]
    llaves = [consultar(["gcloud", "iam", "service-accounts", "keys", "list", f"--iam-account={c}", "--managed-by=user",
                         "--format=value(name)"]) for c in lab]
    total = None if None in llaves else sum(len(ll.split()) for ll in llaves)
    return _punto("google_cloud.cuentas_de_servicio", ESTADO[None if total is None else not total],
                  {"del_lab": len(lab), "de_ai_studio_sin_tocar": len(correos) - len(lab), "llaves_de_usuario": total})


def _limite(datos: dict | None, modelo: Modelo) -> int | None:
    """The model's limit in one quota metric; None if the answer does not hold it. The API omits a limit of 0. The
    buckets of a single-region metric name their region; the ones of a multi-region metric do not."""
    try:
        for cubo in (c for limite in datos["consumerQuotaLimits"] for c in limite.get("quotaBuckets", [])):
            dimensiones = cubo.get("dimensions", {})   # the default bucket has none
            if (dimensiones.get("base_model"), dimensiones.get("region", modelo.lugar)) == (modelo.cuota, modelo.lugar):
                return int(cubo.get("effectiveLimit", 0))
    except (AttributeError, LookupError, TypeError, ValueError):
        pass
    return None


def _cuotas(consultar, proyecto: str, pedir) -> list[dict]:
    """The quotas of each model where it is used. OK needs the three of them: a limit of 0 stops every request."""
    cabeceras, puntos = _token(consultar), []
    for nombre, modelo in MODELOS.items():
        detalle = SIN_LECTURA
        if cabeceras:
            base = (f"https://serviceusage.googleapis.com/v1beta1/projects/{proyecto}/services/{VERTEX}/"
                    f"consumerQuotaMetrics/{VERTEX}%2F{modelo.metrica}")
            detalle = {"lugar": modelo.lugar, **{
                k: _limite(pedir(f"{base}{m}?view=FULL", {**cabeceras, "x-goog-user-project": proyecto})[1], modelo)
                for k, m in METRICAS.items()}}
        puntos.append(_punto(f"google_cloud.cuota.{nombre}", ESTADO[all(detalle.get(k) for k in METRICAS) or None], detalle))
    return puntos


def google_cloud_cuentas(consultar, pedir) -> list[dict]:
    """Google Cloud's points. Without a session or an active project, the rest has no answer."""
    if not consultar(["gcloud", "auth", "list", "--filter=status:ACTIVE", "--format=value(account)"]):
        return [_punto("google_cloud.sesion", "FALTA")]
    proyecto = _proyecto_activo(consultar)
    puntos = [_punto("google_cloud.sesion", "OK"), _punto("google_cloud.proyecto", ESTADO[bool(proyecto)])]
    if not proyecto:
        return puntos
    facturacion, cuenta = _facturacion(consultar(
        ["gcloud", "billing", "projects", "describe", proyecto, "--format=json(billingAccountName,billingEnabled)"]))
    moneda = consultar(["gcloud", "billing", "accounts", "describe", cuenta, "--format=value(currencyCode)"]) if cuenta else None
    return [*puntos, _punto("google_cloud.facturacion", ESTADO[facturacion], {"moneda": moneda}),
            _adc(consultar, proyecto), *_apis(consultar, proyecto), _presupuestos(consultar, proyecto, cuenta),
            _cuentas_de_servicio(consultar, proyecto), *_cuotas(consultar, proyecto, pedir)]


def _arm(consultar, suscripcion: str, resto: str) -> dict:
    """One read of Azure Resource Manager; an empty object if it was refused."""
    url = f"https://management.azure.com/subscriptions/{suscripcion}{resto}"
    return _json(consultar(["az", "rest", "--method", "get", "--url", url, "--output", "json"]), dict) or {}


def azure_cuentas(consultar) -> list[dict]:
    """Azure's points. `az account show` does not hold the offer or the spending limit: Resource Manager does."""
    datos = _json(consultar(["az", "account", "list", "--all", "--refresh", "--query",
                             "[].{estado:state,principal:isDefault,id:id}", "--output", "json"]), list)
    if not datos:
        return [_punto("azure.sesion", "FALTA")]
    puntos = [_punto("azure.sesion", "OK"), _punto("azure.suscripciones", "OK", {
        "total": len(datos), "por_estado": dict(Counter(d["estado"] for d in datos))})]
    principal = next((d for d in datos if d["principal"] and SUSCRIPCION.fullmatch(d["id"])), None)
    if principal is None:
        return [*puntos, _punto("azure.predeterminada", "FALTA")]
    return [*puntos, _punto("azure.predeterminada", "OK", {"estado": principal["estado"]}),
            *_azure_suscripcion(consultar, principal["id"])]


def _azure_suscripcion(consultar, suscripcion: str) -> list[dict]:
    """What the default subscription can spend, what warns about it, and what it holds."""
    politicas = _arm(consultar, suscripcion, "?api-version=2022-12-01").get("subscriptionPolicies", {})
    oferta = {"oferta": politicas.get("quotaId"), "limite_de_gasto": politicas.get("spendingLimit")}
    presupuestos = _arm(consultar, suscripcion,
                        "/providers/Microsoft.Consumption/budgets?api-version=2023-05-01").get("value")
    recursos = {}
    for clave, tipo in (("grupos_de_recursos", "group"), ("recursos", "resource")):
        salida = consultar(["az", tipo, "list", "--query", "length(@)", "--output", "tsv"]) or ""
        recursos[clave] = int(salida) if salida.isdecimal() else None
    return [_punto("azure.oferta", ESTADO[all(oferta.values()) or None], oferta),
            _punto("azure.presupuestos", ESTADO[bool(presupuestos) or None],
                   SIN_LECTURA if presupuestos is None else {"presupuestos": len(presupuestos)}),
            _punto("azure.recursos", ESTADO[None not in recursos.values() or None], recursos)]


def sondear_modelos(consultar, pedir) -> list[dict]:
    """One request of at most 5 output tokens to each model: the only call of this file that costs."""
    cabeceras, proyecto = _token(consultar), _proyecto_activo(consultar)
    puntos = []
    for nombre, m in MODELOS.items():
        estado, detalle = "PENDIENTE", {"motivo": "sin sesión"}
        if cabeceras and proyecto:
            codigo, _ = pedir(f"https://{m.servidor}/v1/projects/{proyecto}/locations/{m.lugar}/publishers/anthropic/"
                              f"models/{nombre}:rawPredict", cabeceras, SONDA)
            estado, motivo = RESPUESTAS.get(codigo, ("PENDIENTE", "sin clasificar"))
            detalle = {"http": codigo, "motivo": motivo}
        puntos.append(_punto(f"models.{nombre}", estado, detalle))
    return puntos


def verificar_cuentas(consultar, pedir, sondear: bool) -> dict:
    """The report of --cuentas: its points and how many are in each state. The models are called only if `sondear`."""
    modelos = sondear_modelos(consultar, pedir) if sondear else [
        _punto(f"models.{m}", "PENDIENTE", {"motivo": "simulación: falta --si"}) for m in MODELOS]
    puntos = [*google_cloud_cuentas(consultar, pedir), *azure_cuentas(consultar), *modelos]
    return {"puntos": puntos, "resumen": {e: sum(p["estado"] == e for p in puntos) for e in ESTADO.values()}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    modo = ap.add_mutually_exclusive_group()
    modo.add_argument("--ci", action="store_true", help="CI mode: no command line tool of any cloud runs")
    modo.add_argument("--cuentas", action="store_true", help="the accounts and the models, one state per point")
    ap.add_argument("--si", "--yes", action="store_true", help="with --cuentas: call each model once (it costs)")
    a = ap.parse_args(argv)
    if a.si and not a.cuentas:
        ap.error("--si goes with --cuentas")
    if a.cuentas:
        informe = verificar_cuentas(consultar, pedir, a.si)
        print(json.dumps(informe, indent=2, ensure_ascii=False))
        return 1 if informe["resumen"]["FALTA"] else 0
    return S20V.informar(*S20V.comprobar(a, V["python"], TRASPASO, 22, nubes))


if __name__ == "__main__":
    sys.exit(main())
