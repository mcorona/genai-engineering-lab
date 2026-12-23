"""Week 22, preparation: readiness check that costs $0, changes nothing and prints no identifier.

    uv run --group semana22 python semana-22/preparar/verificar_entorno.py --ci
    uv run --group semana22 python semana-22/preparar/verificar_entorno.py

It runs the checks every week shares (`semana-20/preparar/verificar_entorno.py`) with this week's pins, hand-off and
week, and on the Mac it asks the command line tools, read-only:
- Google Cloud: the gcloud session, the active project, its billing, the enabled APIs, the week 12 and week 22 service
  accounts (present or deleted), whether the operator can be impersonated, and the budgets by name;
- Azure: whether the CLI has a session, and how many subscriptions are enabled;
- Terraform: the installed version against the pin.

Required on the Mac: the session, the project, its billing and the Vertex AI API. The rest is reported: the operator
account and the week's budget are created in activity 5, Terraform is first applied there, and Azure is optional.

What it does not do: read a price, a quota or a bill. Prices and quotas are activity 1's; each billing query needs
Manuel's OK.

The report holds only booleans, counts, versions and names this file already knows: never an email, a project, an
account, a subscription or a token. `null` means the query was refused or failed, which is not evidence of absence.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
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


def _objeto(texto: str | None) -> dict | None:
    """The JSON object a tool printed, or None if it printed anything else."""
    try:
        datos = json.loads(texto or "")
    except ValueError:
        return None
    return datos if isinstance(datos, dict) else None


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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ci", action="store_true", help="CI mode: no command line tool of any cloud runs")
    return S20V.informar(*S20V.comprobar(ap.parse_args(argv), V["python"], TRASPASO, 22, nubes))


if __name__ == "__main__":
    sys.exit(main())
