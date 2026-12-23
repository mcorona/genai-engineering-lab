"""Week 22: readiness and account check that costs $0, changes nothing and prints no identifier.

    uv run --group semana22 python semana-22/preparar/verificar_entorno.py --ci
    uv run --group semana22 python semana-22/preparar/verificar_entorno.py
    uv run --group semana22 python semana-22/preparar/verificar_entorno.py --cuentas [--si]

Without --cuentas it runs the preparation checks every week shares (`semana-20/preparar/verificar_entorno.py`) with
this week's pins, hand-off and week, and on the Mac it asks the command line tools, read-only:
- Google Cloud: the gcloud session, the active project, its billing, the enabled APIs, the week 12 and week 22 service
  accounts (present or deleted), whether the operator can be impersonated, and the budgets by name;
- Azure: whether the CLI has a session, and how many subscriptions are enabled;
- Terraform: the installed version against the pin.

--cuentas is the account and model verification. It prints one point per check with its state: OK, FALTA, or PENDIENTE
(not needed yet or awaiting someone). Google Cloud: session, active project, billing and currency, Application Default
Credentials and their quota project, aiplatform (required) and the APIs activities 4 and 5 enable, budgets of the
project, service accounts without user-managed keys (the `ais-gemini-key-*` ones of AI Studio are counted apart and
not touched), and the Vertex AI quotas of Claude Haiku 4.5 and 5.5 in `us-east5` (requests, input and output tokens
per minute). Azure: session, every subscription's state, the default one, its offer and spending limit through ARM,
budgets, and the counts of resource groups and resources. Models: one rawPredict call of `max_tokens` 5 per model in
`us-east5`, which costs a few thousandths of a cent, runs only with --si; without it the two model points are
PENDIENTE (simulation).

What it does not do: read a price or a bill. Each billing query needs Manuel's OK.

The report holds only state names, booleans, counts, versions and names this file already knows: never an email, a
project, an account, a subscription, a token or a number. `null` means the query was refused or failed, which is not
evidence of absence; the command's error text is dropped because it can name the account.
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
# Enabled by activities 4 and 5; their absence is reported as PENDIENTE, not as a failure.
APIS_ACTIVIDADES = {"run.googleapis.com": "run", "sqladmin.googleapis.com": "sqladmin",
                    "secretmanager.googleapis.com": "secretmanager", "cloudkms.googleapis.com": "cloudkms",
                    "logging.googleapis.com": "logging", "cloudtrace.googleapis.com": "cloudtrace",
                    "modelarmor.googleapis.com": "modelarmor"}
OPERADOR = "semana22-operador"
CUENTAS = ("semana12-operador", "semana12-ci", OPERADOR)
PRESUPUESTOS = ("semana12", "semana22")
PROYECTO = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]")   # Google's own format; it also keeps an option out of argv
FACTURACION = re.compile(r"billingAccounts/([0-9A-F]{6}-[0-9A-F]{6}-[0-9A-F]{6})")
GUID = re.compile(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}")
ARM = "https://management.azure.com"
ESTADOS = ("OK", "FALTA", "PENDIENTE")
MODELOS = ("claude-haiku-4-5", "claude-haiku-5-5")
CUOTA_BASE = {"claude-haiku-4-5": "anthropic-claude-haiku-4-5", "claude-haiku-5-5": "anthropic-claude-haiku-5-5"}
CUOTA_METRICAS = {"solicitudes_por_minuto": "online_prediction_requests_per_base_model",
                  "tokens_entrada_por_minuto": "online_prediction_input_tokens_per_minute_per_base_model",
                  "tokens_salida_por_minuto": "online_prediction_output_tokens_per_minute_per_base_model"}
SONDA = {"anthropic_version": "vertex-2023-10-16", "messages": [{"role": "user", "content": "ping"}], "max_tokens": 5}
CODIGOS_SONDA = {0: ("PENDIENTE", "sin respuesta"), 200: ("OK", "vivo"), 403: ("FALTA", "no habilitado o sin permiso"),
                 404: ("FALTA", "ID o región incorrectos"), 429: ("PENDIENTE", "cuota pendiente")}


def consultar(orden: list[str]) -> str | None:
    """What a read-only command prints, or None if the tool is missing, fails or does not answer in time. Its error
    text is dropped: it can name the account."""
    try:
        r = subprocess.run(orden, env={**os.environ, **SIN_PREGUNTAS}, stdin=subprocess.DEVNULL, capture_output=True,
                           encoding="utf-8", errors="replace", timeout=ESPERA_S)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def pedir(url: str, cabeceras: dict, cuerpo: bytes | None = None) -> tuple[int, dict | None]:
    """One HTTPS request: its status and its JSON body when it is an object, or (0, None) if there is no answer. The
    body is never printed; it can carry account data."""
    peticion = urllib.request.Request(url, data=cuerpo, headers=cabeceras, method="POST" if cuerpo is not None else "GET")
    try:
        with urllib.request.urlopen(peticion, timeout=ESPERA_S) as r:
            estado, texto = r.status, r.read(1_000_000)
    except urllib.error.HTTPError as e:
        return e.code, None
    except (OSError, http.client.HTTPException):
        return 0, None
    try:
        datos = json.loads(texto)
    except ValueError:
        datos = None
    return estado, datos if isinstance(datos, dict) else None


def _objeto(texto: str | None) -> dict | None:
    """The JSON object a tool printed, or None if it printed anything else."""
    try:
        datos = json.loads(texto or "")
    except ValueError:
        return None
    return datos if isinstance(datos, dict) else None


def _lista(texto: str | None) -> list | None:
    """The JSON list a tool printed, or None if it printed anything else."""
    try:
        datos = json.loads(texto or "")
    except ValueError:
        return None
    return datos if isinstance(datos, list) else None


def _presentes(salida: str | None, nombres: dict[str, str]) -> dict[str, bool | None]:
    """Which names have their value on a line of the tool's answer; None for each if there was no answer."""
    return {n: None if salida is None else valor in salida.splitlines() for n, valor in nombres.items()}


def _facturacion(texto: str | None) -> tuple[bool | None, str | None]:
    """Whether the project's billing is enabled (None if the answer does not say), and the account to ask about."""
    datos = _objeto(texto)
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
    instalado = str((_objeto(consultar(["terraform", "version", "-json"])) or {}).get("terraform_version"))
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


# ---------------------------------------------------------------- --cuentas: one state per point

def _punto(nombre: str, estado: str, detalle=None) -> dict:
    return {"punto": nombre, "estado": estado} if detalle is None else {"punto": nombre, "estado": estado,
                                                                        "detalle": detalle}


def _presupuestos_del_proyecto(presupuesto, numero: str) -> list:
    """The project filters of one budget that name this project, by its number or its id."""
    filtro = presupuesto.get("budgetFilter") if isinstance(presupuesto, dict) else None
    proyectos = filtro.get("projects") if isinstance(filtro, dict) else None
    return [p for p in (proyectos if isinstance(proyectos, list) else []) if numero and numero in str(p)]


def _cuota_en_us_east5(datos: dict, base_model: str) -> int | None:
    """The effective limit for the model in us-east5, 0 when the bucket has none (the API omits a zero quota), or None
    if the answer has no such bucket."""
    for limite in datos.get("consumerQuotaLimits") or []:
        for cubo in (limite.get("quotaBuckets") or []) if isinstance(limite, dict) else []:
            dimensiones = cubo.get("dimensions") or {}
            if dimensiones.get("base_model") == base_model and dimensiones.get("region") == "us-east5":
                efectivo = cubo.get("effectiveLimit")
                if efectivo is None:
                    return 0
                try:
                    return int(efectivo)
                except (TypeError, ValueError):
                    return None
    return None


def _quota_project_adc() -> str | None:
    """The quota project written in the Application Default Credentials file, if any. Only that field is returned:
    the file also holds a refresh token, and neither it nor the path ever leaves this function."""
    ruta = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") or str(
        Path.home() / ".config" / "gcloud" / "application_default_credentials.json")
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    valor = datos.get("quota_project_id") if isinstance(datos, dict) else None
    return valor if isinstance(valor, str) and valor else None


def _cuotas_vertex(proyecto: str, token: str, pedir_http) -> dict[str, dict[str, int | None]]:
    """The three quotas per model in us-east5, read-only from the Service Usage API. None per value not read."""
    salida: dict[str, dict[str, int | None]] = {}
    for modelo, base in CUOTA_BASE.items():
        salida[modelo] = {}
        for nombre, metrica in CUOTA_METRICAS.items():
            url = (f"https://serviceusage.googleapis.com/v1beta1/projects/{proyecto}/services/aiplatform.googleapis.com/"
                   f"consumerQuotaMetrics/aiplatform.googleapis.com%2F{metrica}?view=FULL")
            estado, datos = pedir_http(url, {"Authorization": f"Bearer {token}", "x-goog-user-project": proyecto})
            salida[modelo][nombre] = _cuota_en_us_east5(datos, base) if estado == 200 and datos is not None else None
    return salida


def google_cloud_cuentas(consultar, pedir_http=pedir, quota_adc=_quota_project_adc) -> list[dict]:
    """Google Cloud: the session, the project, billing with its currency, ADC and its quota project, the APIs, the
    budgets of the project, the service accounts and their user-managed keys, and the two models' quotas in us-east5.
    It stops when the session or the project is missing: every later answer would be about nothing."""
    if not consultar(["gcloud", "auth", "list", "--filter=status:ACTIVE", "--format=value(account)"]):
        return [_punto("google_cloud.sesion", "FALTA")]
    puntos = [_punto("google_cloud.sesion", "OK")]
    proyecto = consultar(["gcloud", "config", "get-value", "project"]) or ""
    if not PROYECTO.fullmatch(proyecto):
        return puntos + [_punto("google_cloud.proyecto", "FALTA")]
    estado = consultar(["gcloud", "projects", "describe", proyecto, "--format=value(lifecycleState)"])
    puntos.append(_punto("google_cloud.proyecto", "PENDIENTE" if estado is None else ("OK" if estado == "ACTIVE" else "FALTA")))
    facturacion, cuenta = _facturacion(consultar(
        ["gcloud", "billing", "projects", "describe", proyecto, "--format=json(billingAccountName,billingEnabled)"]))
    moneda = consultar(["gcloud", "billing", "accounts", "describe", cuenta, "--format=value(currencyCode)"]) if cuenta else None
    puntos.append(_punto("google_cloud.facturacion", "PENDIENTE" if facturacion is None else ("OK" if facturacion else "FALTA"),
                         {"moneda": moneda}))
    if consultar(["gcloud", "auth", "application-default", "print-access-token"]):
        cuota = (consultar(["gcloud", "auth", "application-default", "get-quota-project"]) or "").strip()
        if not PROYECTO.fullmatch(cuota):   # gcloud has no such subcommand in every version: the ADC file says it
            cuota = (quota_adc() or "").strip()
        valido = bool(PROYECTO.fullmatch(cuota))
        puntos.append(_punto("google_cloud.adc", "OK" if valido else "PENDIENTE",
                             {"token": True, "proyecto_de_cuota_valido": valido, "es_el_proyecto": cuota == proyecto if valido else None}))
    else:
        puntos.append(_punto("google_cloud.adc", "FALTA"))
    salida = consultar(["gcloud", "services", "list", "--enabled", f"--project={proyecto}", "--format=value(config.name)"])
    habilitadas = None if salida is None else set(salida.split())
    estado_vertex = "PENDIENTE" if habilitadas is None else ("OK" if VERTEX in habilitadas else "FALTA")
    puntos.append(_punto("google_cloud.api.aiplatform", estado_vertex, "sin lectura" if habilitadas is None else None))
    for api, nombre in APIS_ACTIVIDADES.items():
        if habilitadas is not None and api in habilitadas:
            puntos.append(_punto(f"google_cloud.api.{nombre}", "OK"))
        else:
            puntos.append(_punto(f"google_cloud.api.{nombre}", "PENDIENTE",
                                 "se habilita en la actividad 4-5" if habilitadas is not None else "sin lectura"))
    return puntos + _google_presupuestos_y_cuentas(consultar, proyecto, cuenta) + _google_cuotas(consultar, proyecto, pedir_http)


def _google_presupuestos_y_cuentas(consultar, proyecto: str, cuenta: str | None) -> list[dict]:
    """The budgets scoped to the project and the service accounts: user-managed keys on the lab accounts (none
    allowed) and the AI Studio ones counted apart, never consulted."""
    puntos = []
    numero = consultar(["gcloud", "projects", "describe", proyecto, "--format=value(projectNumber)"]) or ""
    datos = _lista(consultar(["gcloud", "billing", "budgets", "list", f"--billing-account={cuenta}", "--format=json"]) if cuenta else None)
    if datos is None:
        puntos.append(_punto("google_cloud.presupuestos", "PENDIENTE", {"motivo": "sin lectura"}))
    else:
        del_proyecto = sum(1 for b in datos if _presupuestos_del_proyecto(b, numero))
        puntos.append(_punto("google_cloud.presupuestos", "OK" if del_proyecto else "PENDIENTE",
                             {"del_proyecto": del_proyecto, "de_la_cuenta": len(datos)}))
    salida = consultar(["gcloud", "iam", "service-accounts", "list", f"--project={proyecto}", "--format=value(email)"])
    if salida is None:
        return puntos + [_punto("google_cloud.cuentas_de_servicio", "PENDIENTE", {"motivo": "sin lectura"})]
    correos = [c for c in salida.split() if "@" in c]
    ai = [c for c in correos if c.startswith("ais-gemini-key-")]
    lab = [c for c in correos if c not in ai]
    llaves, sin_lectura = 0, False
    for correo in lab:
        r = consultar(["gcloud", "iam", "service-accounts", "keys", "list", f"--iam-account={correo}", "--managed-by=user",
                       "--format=value(name)"])
        if r is None:
            sin_lectura = True
        else:
            llaves += sum(1 for linea in r.splitlines() if linea.strip())
    estado = "PENDIENTE" if sin_lectura else ("OK" if llaves == 0 else "FALTA")
    return puntos + [_punto("google_cloud.cuentas_de_servicio", estado,
                            {"del_lab": len(lab), "de_ai_studio_sin_tocar": len(ai), "llaves_de_usuario": llaves})]


def _google_cuotas(consultar, proyecto: str, pedir_http) -> list[dict]:
    """The Vertex AI quotas of the two models in us-east5: OK with a positive limit (or unlimited, -1) on all three,
    PENDIENTE while any reads 0 or could not be read."""
    token = consultar(["gcloud", "auth", "print-access-token"])
    puntos = []
    cuotas = _cuotas_vertex(proyecto, token, pedir_http) if token else {m: dict.fromkeys(CUOTA_METRICAS) for m in MODELOS}
    for modelo, valores in cuotas.items():
        llenas = all(v == -1 or (v is not None and v > 0) for v in valores.values())
        puntos.append(_punto(f"google_cloud.cuota.{modelo}", "OK" if llenas else "PENDIENTE", valores))
    return puntos


def _entero(texto: str | None) -> int | None:
    return int(texto) if texto and texto.strip().isdigit() else None


def azure_cuentas(consultar) -> list[dict]:
    """Azure, read-only: the session, every subscription's state, the default one, its offer and spending limit
    (through ARM: `az account show` does not carry them), its budgets, and the counts of resource groups and
    resources. Only counts and state names are reported; the subscription id is used in the ARM URLs, never shown."""
    datos = _lista(consultar(["az", "account", "list", "--all", "--refresh",
                              "--query", "[].{estado:state,principal:isDefault,id:id}", "-o", "json"]))
    if datos is None:
        return [_punto("azure.sesion", "FALTA")]
    puntos = [_punto("azure.sesion", "OK")]
    por_estado = dict(sorted(Counter(str(d.get("estado")) for d in datos if isinstance(d, dict)).items()))
    puntos.append(_punto("azure.suscripciones", "OK", {"total": len(datos), "por_estado": por_estado}))
    pred = next((d for d in datos if isinstance(d, dict) and d.get("principal") is True), None)
    if pred is None:
        return puntos + [_punto("azure.predeterminada", "FALTA")]
    puntos.append(_punto("azure.predeterminada", "OK", {"estado": pred.get("estado")}))
    sid = str(pred.get("id") or "")
    if GUID.fullmatch(sid):
        puntos += _azure_oferta(consultar, sid) + _azure_presupuestos(consultar, sid)
    else:
        puntos += [_punto("azure.oferta", "PENDIENTE", {"motivo": "suscripción no válida"}),
                   _punto("azure.presupuestos", "PENDIENTE", {"motivo": "suscripción no válida"})]
    return puntos + _azure_recursos(consultar)


def _azure_oferta(consultar, sid: str) -> list[dict]:
    politicas = (_objeto(consultar(["az", "rest", "--method", "get", "--url", f"{ARM}/subscriptions/{sid}?api-version=2022-12-01",
                                    "--output", "json"])) or {}).get("subscriptionPolicies")
    politicas = politicas if isinstance(politicas, dict) else {}
    oferta, limite = politicas.get("quotaId"), politicas.get("spendingLimit")
    valido = all(isinstance(x, str) and x for x in (oferta, limite))
    return [_punto("azure.oferta", "OK" if valido else "PENDIENTE",
                   {"oferta": oferta if valido else None, "limite_de_gasto": limite if valido else None})]


def _azure_presupuestos(consultar, sid: str) -> list[dict]:
    datos = _objeto(consultar(["az", "rest", "--method", "get", "--url",
                               f"{ARM}/subscriptions/{sid}/providers/Microsoft.Consumption/budgets?api-version=2023-05-01",
                               "--output", "json"]))
    valor = datos.get("value") if datos is not None else None
    if not isinstance(valor, list):
        return [_punto("azure.presupuestos", "PENDIENTE", {"motivo": "sin lectura"})]
    return [_punto("azure.presupuestos", "OK" if valor else "PENDIENTE", {"presupuestos": len(valor)})]


def _azure_recursos(consultar) -> list[dict]:
    grupos = _entero(consultar(["az", "group", "list", "--query", "length(@)", "--output", "tsv"]))
    recursos = _entero(consultar(["az", "resource", "list", "--query", "length(@)", "--output", "tsv"]))
    return [_punto("azure.recursos", "OK" if grupos is not None and recursos is not None else "PENDIENTE",
                   {"grupos_de_recursos": grupos, "recursos": recursos})]


def sondear_modelos(consultar, pedir_http=pedir) -> list[dict]:
    """One rawPredict call per model in us-east5, max_tokens 5: the only action that spends (thousandths of a cent).
    The HTTP status is translated and the body is never shown."""
    proyecto = consultar(["gcloud", "config", "get-value", "project"]) or ""
    token = consultar(["gcloud", "auth", "print-access-token"])
    puntos = []
    for modelo in MODELOS:
        if not PROYECTO.fullmatch(proyecto) or not token:
            puntos.append(_punto(f"models.{modelo}", "FALTA", {"motivo": "sin proyecto o sin token"}))
            continue
        url = (f"https://us-east5-aiplatform.googleapis.com/v1/projects/{proyecto}/locations/us-east5/publishers/"
               f"anthropic/models/{modelo}:rawPredict")
        codigo, _ = pedir_http(url, {"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                               json.dumps(SONDA).encode())
        estado, motivo = CODIGOS_SONDA.get(codigo, ("PENDIENTE", f"HTTP {codigo}"))
        puntos.append(_punto(f"models.{modelo}", estado, {"http": codigo, "motivo": motivo}))
    return puntos


def verificar_cuentas(consultar, pedir_http=pedir, sondear: bool = False, quota_adc=_quota_project_adc) -> dict:
    """The account and model report: its points and how many are in each state. The paid probe runs only if `sondear`."""
    puntos = google_cloud_cuentas(consultar, pedir_http, quota_adc) + azure_cuentas(consultar)
    puntos += sondear_modelos(consultar, pedir_http) if sondear else [
        _punto(f"models.{m}", "PENDIENTE", {"motivo": "no ejecutada (simulación; --si)"}) for m in MODELOS]
    return {"puntos": puntos, "resumen": {e: sum(p["estado"] == e for p in puntos) for e in ESTADOS}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ci", action="store_true", help="CI mode: no command line tool of any cloud runs")
    ap.add_argument("--cuentas", action="store_true",
                    help="account and model verification: one state per point (OK, FALTA, PENDIENTE)")
    ap.add_argument("--si", "--yes", action="store_true",
                    help="with --cuentas: run the paid model probe (a tiny call per model)")
    a = ap.parse_args(argv)
    if a.si and not a.cuentas:
        ap.error("--si goes with --cuentas: without it the script only reads")
    if a.cuentas:
        informe = verificar_cuentas(consultar, pedir, sondear=a.si)
        print(json.dumps(informe, indent=2, ensure_ascii=False))
        return 0 if informe["resumen"]["FALTA"] == 0 else 1
    return S20V.informar(*S20V.comprobar(a, V["python"], TRASPASO, 22, nubes))


if __name__ == "__main__":
    sys.exit(main())
