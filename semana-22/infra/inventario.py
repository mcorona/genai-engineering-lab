"""Week 22, activity 4: read-only inventory of every resource type the Google Cloud module creates ($0, no model).

    python semana-22/infra/inventario.py [--cuenta-facturacion <billing-account>] [--con-desplegado]

Every category is queried through gcloud with prompts and API enabling disabled. A category that cannot be read is
reported in `no_medido`, never as 0, and then "quedan" is "revisar". Output is JSON with counts, the expected leftovers
(see `permitidos`) and the unexpected ones by name. No project id, project number or billing account appears in the
report: they are replaced by `<project>`.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import date
from typing import Callable

REGION = "us-central1"
PREFIJO = "semana22"
OPERADOR = "semana22-operador"
ESPERA_S = 60
DLP = "https://dlp.googleapis.com/v2"
SIN_PREGUNTAS = {"CLOUDSDK_CORE_DISABLE_PROMPTS": "1", "CLOUDSDK_CORE_SHOULD_PROMPT_TO_ENABLE_API": "false"}
# The APIs of locals.tf (a test holds them equal).
APIS = ("run.googleapis.com", "sqladmin.googleapis.com", "firestore.googleapis.com", "cloudtasks.googleapis.com",
        "apigateway.googleapis.com", "servicecontrol.googleapis.com", "modelarmor.googleapis.com",
        "dlp.googleapis.com", "secretmanager.googleapis.com", "cloudkms.googleapis.com",
        "artifactregistry.googleapis.com", "telemetry.googleapis.com", "logging.googleapis.com",
        "monitoring.googleapis.com", "aiplatform.googleapis.com", "compute.googleapis.com", "dns.googleapis.com",
        "iamcredentials.googleapis.com", "cloudresourcemanager.googleapis.com", "servicemanagement.googleapis.com",
        "cloudtrace.googleapis.com")
PROYECTO = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]")
NUMERO = re.compile(r"(?<![0-9])\d{12}(?![0-9])")

Lineas = list[str] | None      # None: gcloud could not read it, which is not evidence of absence


def consultar(orden: list[str], entrada: str = "") -> Lineas:
    """The non-empty output lines of a read-only command; None if the tool failed or does not answer. Its error text is
    dropped: it can name the account. `entrada` is its standard input: a credential goes there, never in `orden`."""
    try:
        r = subprocess.run(orden, env={**os.environ, **SIN_PREGUNTAS}, input=entrada, capture_output=True,
                           encoding="utf-8", errors="replace", timeout=ESPERA_S)
    except (OSError, subprocess.TimeoutExpired):
        return None
    lineas = [x.strip() for x in r.stdout.splitlines()]
    if r.returncode != 0 or (lineas and not any(lineas)):      # only blank lines: resources without the field asked for
        return None
    return [x for x in lineas if x]


def sanear(valor: str, proyecto: str) -> str:
    """No project id or project number reaches the report."""
    return NUMERO.sub("<project>", valor.replace(proyecto, "<project>"))


def _es_nuestro(nombre: str) -> bool:
    return nombre.startswith(PREFIJO)


def _filtrar(lineas: Lineas, criterio=_es_nuestro) -> Lineas:
    """The resources that meet `criterio`, by their short name: gcloud answers some lists with the full resource name
    (projects/.../queues/consultas), and comparing that one would count a leftover as zero."""
    return None if lineas is None else [x for x in (linea.rsplit("/", 1)[-1] for linea in lineas) if criterio(x)]


def _json(lineas: Lineas, tipo: type):
    try:
        datos = json.loads("\n".join(lineas or []))
    except ValueError:
        return None
    return datos if isinstance(datos, tipo) else None


def _si_hay(padres: Lineas, leer: Callable[[], Lineas]) -> Lineas:
    """What `leer` answers when there is a parent to ask about: without one, gcloud fails instead of answering []."""
    return leer() if padres else padres


def _por_cada(padres: Lineas, leer: Callable[[str], Lineas]) -> Lineas:
    """`parent:child` for the children of every parent; None as soon as something could not be read."""
    if padres is None:
        return None
    salida = []
    for padre in padres:
        hijos = leer(padre)
        if hijos is None:
            return None
        salida += [f"{padre}:{hijo}" for hijo in hijos]
    return salida


EN_REGION, EN_LUGAR, GLOBAL = f"--region={REGION}", f"--location={REGION}", "--location=global"
REGIONES = f"--regions={REGION}"      # the compute lists take a list of regions
# Categories one list command answers: category -> (command, flags of its place, which names count).
LISTAS: dict[str, tuple] = {
    "anillos_kms": ("kms keyrings list", (EN_LUGAR,), _es_nuestro),
    "redes": ("compute networks list", (), _es_nuestro),
    "subredes": ("compute networks subnets list", (REGIONES,), _es_nuestro),
    "rutas": ("compute routes list", (), _es_nuestro),
    "firewalls": ("compute firewall-rules list", (), _es_nuestro),
    "direcciones": ("compute addresses list", (REGIONES,), _es_nuestro),
    "reglas_reenvio": ("compute forwarding-rules list", (REGIONES,), _es_nuestro),
    "zonas_dns": ("dns managed-zones list", (), _es_nuestro),
    "instancias_sql": ("sql instances list", (), _es_nuestro),
    "bases_firestore": ("firestore databases list", (), lambda x: x == "(default)"),
    "colas_tareas": ("tasks queues list", (EN_LUGAR,), lambda x: x.startswith("consultas-")),
    "secretos": ("secrets list", (), _es_nuestro),
    "repositorios_artefacto": ("artifacts repositories list", (EN_LUGAR,), _es_nuestro),
    "servicios_cloud_run": ("run services list", (EN_REGION,), _es_nuestro),
    "trabajos_cloud_run": ("run jobs list", (EN_REGION,), _es_nuestro),
    "apis_gateway": ("api-gateway apis list", (), _es_nuestro),
    "gateways": ("api-gateway gateways list", (EN_LUGAR,), _es_nuestro),
    "plantillas_model_armor": ("model-armor templates list", (EN_LUGAR,), _es_nuestro),
}


class Lector:
    """The categories of one project, each read on demand through `consultar`."""

    def __init__(self, consultar: Callable[[list[str]], Lineas], proyecto: str, cuenta: str | None):
        self._consultar, self.proyecto, self.cuenta = consultar, proyecto, cuenta

    def _gcloud(self, orden: str, *banderas: str, formato: str = "value(name)") -> Lineas:
        return self._consultar(["gcloud", *orden.split(), *banderas, f"--project={self.proyecto}",
                                f"--format={formato}"])

    def lista(self, categoria: str) -> Lineas:
        orden, lugar, criterio = LISTAS[categoria]
        return _filtrar(self._gcloud(orden, *lugar), criterio)

    def _dlp(self, coleccion: str) -> Lineas:
        """From the API itself: gcloud has no command for these templates."""
        token = self._consultar(["gcloud", "auth", "print-access-token"])
        if not token:
            return None
        datos = _json(self._consultar(
            ["curl", "--silent", "--fail", "--header", "@-", f"{DLP}/projects/{self.proyecto}/locations/{REGION}/{coleccion}"],
            entrada=f"Authorization: Bearer {token[0]}\nx-goog-user-project: {self.proyecto}\n"), dict)
        return _filtrar(None if datos is None else [t["name"] for t in datos.get(coleccion, [])])

    def plantillas_inspeccion(self) -> Lineas:
        return self._dlp("inspectTemplates")

    def plantillas_anonimizacion(self) -> Lineas:
        return self._dlp("deidentifyTemplates")

    def depositos_logs(self) -> Lineas:
        """As JSON: `value(name)` prints the place of a log bucket, not its name (seen live 2026-12-23)."""
        datos = _json(self._gcloud("logging buckets list", GLOBAL, formato="json"), list)
        return _filtrar(None if datos is None else [d["name"] for d in datos], lambda x: x == "_Default" or _es_nuestro(x))

    def _politica(self, orden: str, *banderas: str) -> dict | None:
        return _json(self._gcloud(orden, *banderas, formato="json"), dict)

    def _miembros(self, politica: dict | None, prefijos=(PREFIJO, "service-")) -> Lineas:
        """The service accounts of an IAM policy as `role:account`, by the local part of their email: the module's own
        and Google's service agents. Any other member is not the module's."""
        if politica is None:
            return None
        pares = [(enlace.get("role"), m.removeprefix("serviceAccount:").split("@", 1)[0])
                 for enlace in politica.get("bindings") or [] for m in enlace.get("members") or []]
        return [f"{rol}:{cuenta}" for rol, cuenta in pares if cuenta.startswith(prefijos)]

    def servicios(self) -> Lineas:
        return _filtrar(self._gcloud("services list --enabled", formato="value(config.name)"), lambda x: x in APIS)

    def llaves(self) -> Lineas:
        return _por_cada(self.lista("anillos_kms"),
                         lambda anillo: _filtrar(self._gcloud("kms keys list", EN_LUGAR, f"--keyring={anillo}")))

    def _de_cada_llave(self, leer: Callable[[str, tuple[str, str]], Lineas]) -> Lineas:
        """What `leer` answers for each `ring:key`: it gets the key's name and the flags of its place."""
        def de_una(par: str) -> Lineas:
            anillo, llave = par.split(":")
            return leer(llave, (f"--keyring={anillo}", EN_LUGAR))
        return _por_cada(self.llaves(), de_una)

    def enlaces_llave(self) -> Lineas:
        return self._de_cada_llave(
            lambda llave, lugar: self._miembros(self._politica(f"kms keys get-iam-policy {llave}", *lugar)))

    def versiones_activas(self) -> Lineas:
        """The key versions still enabled. The names of rings and keys stay for ever at no cost; a live version bills."""
        return self._de_cada_llave(lambda llave, lugar: _filtrar(
            self._gcloud("kms keys versions list", f"--key={llave}", *lugar, "--filter=state=ENABLED"), lambda _: True))

    def _correos(self) -> Lineas:
        return self._gcloud("iam service-accounts list", formato="value(email)")

    def cuentas(self) -> Lineas:
        correos = self._correos()
        return _filtrar(None if correos is None else [c.split("@", 1)[0] for c in correos])

    def enlaces(self) -> Lineas:
        # Google's agents keep their own project role after a teardown: only the module's accounts count here.
        return self._miembros(self._politica(f"projects get-iam-policy {self.proyecto}"), prefijos=(PREFIJO,))

    def enlaces_cuenta(self) -> Lineas:
        return _por_cada(self.cuentas(), lambda c: self._miembros(self._politica(
            f"iam service-accounts get-iam-policy {c}@{self.proyecto}.iam.gserviceaccount.com")))

    def registros(self) -> Lineas:
        return _por_cada(self.lista("zonas_dns"), lambda z: self._gcloud("dns record-sets list", f"--zone={z}"))

    def usuarios_sql(self) -> Lineas:
        return _por_cada(self.lista("instancias_sql"), lambda i: self._gcloud("sql users list", f"--instance={i}"))

    def enlaces_secreto(self) -> Lineas:
        return _por_cada(self.lista("secretos"),
                         lambda s: self._miembros(self._politica(f"secrets get-iam-policy {s}")))

    def enlaces_run(self) -> Lineas:
        return _por_cada(self.lista("servicios_cloud_run"), lambda s: self._miembros(
            self._politica(f"run services get-iam-policy {s}", EN_REGION)))

    def configs_gateway(self) -> Lineas:
        return _si_hay(self.lista("apis_gateway"),
                       lambda: _filtrar(self._gcloud("api-gateway api-configs list", "--api=semana22")))

    def auditoria(self) -> Lineas:
        politica = self._politica(f"projects get-iam-policy {self.proyecto}")
        if politica is None:
            return None
        return [f"{a['service']}:{c.get('logType')}" for a in politica.get("auditConfigs") or []
                if a.get("service") == "aiplatform.googleapis.com" for c in a.get("auditLogConfigs") or []]

    def presupuestos(self) -> Lineas:
        if not self.cuenta:
            return None
        datos = _json(self._consultar(["gcloud", "billing", "budgets", "list", f"--billing-account={self.cuenta}",
                                       "--format=json"]), list)
        return _filtrar(None if datos is None else [str(b.get("displayName", "")) for b in datos])


COMPUESTAS = {
    "servicios_habilitados": Lector.servicios, "llaves_kms": Lector.llaves, "enlaces_iam_llave": Lector.enlaces_llave,
    "versiones_kms_activas": Lector.versiones_activas,
    "cuentas_de_servicio": Lector.cuentas, "enlaces_iam": Lector.enlaces, "enlaces_iam_cuenta": Lector.enlaces_cuenta,
    "registros_dns": Lector.registros, "usuarios_sql": Lector.usuarios_sql,
    "enlaces_iam_secreto": Lector.enlaces_secreto, "enlaces_iam_run": Lector.enlaces_run,
    "plantillas_dlp_inspeccion": Lector.plantillas_inspeccion,
    "plantillas_dlp_anonimizacion": Lector.plantillas_anonimizacion, "bucket_logs": Lector.depositos_logs,
    "configs_gateway": Lector.configs_gateway, "auditoria_iam": Lector.auditoria, "presupuestos": Lector.presupuestos,
}
CATEGORIAS = (*LISTAS, *COMPUESTAS)
TIPOS_CUBIERTOS = {
    "google_project_service": "servicios_habilitados", "google_kms_key_ring": "anillos_kms",
    "google_kms_crypto_key": "llaves_kms", "google_kms_crypto_key_iam_member": "enlaces_iam_llave",
    "google_service_account": "cuentas_de_servicio", "google_project_iam_member": "enlaces_iam",
    "google_service_account_iam_member": "enlaces_iam_cuenta", "google_compute_network": "redes",
    "google_compute_subnetwork": "subredes", "google_compute_route": "rutas", "google_compute_firewall": "firewalls",
    "google_compute_address": "direcciones", "google_compute_forwarding_rule": "reglas_reenvio",
    "google_dns_managed_zone": "zonas_dns", "google_dns_record_set": "registros_dns",
    "google_sql_database_instance": "instancias_sql", "google_sql_user": "usuarios_sql",
    "google_firestore_database": "bases_firestore", "google_firestore_field": "bases_firestore",
    "google_cloud_tasks_queue": "colas_tareas", "google_secret_manager_secret": "secretos",
    "google_secret_manager_secret_iam_member": "enlaces_iam_secreto",
    "google_artifact_registry_repository": "repositorios_artefacto",
    "google_cloud_run_v2_service": "servicios_cloud_run", "google_cloud_run_v2_job": "trabajos_cloud_run",
    "google_cloud_run_v2_service_iam_member": "enlaces_iam_run",
    "google_data_loss_prevention_inspect_template": "plantillas_dlp_inspeccion",
    "google_data_loss_prevention_deidentify_template": "plantillas_dlp_anonimizacion",
    "google_model_armor_template": "plantillas_model_armor", "google_logging_project_bucket_config": "bucket_logs",
    "google_project_iam_audit_config": "auditoria_iam",
}


def permitidos(con_desplegado: bool) -> dict[str, str]:
    """The names each category may still hold, as a regular expression for the whole name. After a teardown, only what
    outlives a session at no cost: its KMS ring and key without a live version (`versiones_kms_activas` has no rule), the
    project's shared `_Default` log bucket, the enabled APIs (the project used some before), the budget, and the operator
    account with its roles until operador.sh --borrar. While deployed, everything."""
    if con_desplegado:
        return dict.fromkeys(CATEGORIAS, ".*")
    sesion = rf"{PREFIJO}-\d{{14}}"
    return {"anillos_kms": sesion, "llaves_kms": f"{sesion}:{PREFIJO}", "bucket_logs": "_Default",
            "servicios_habilitados": ".*", "presupuestos": PREFIJO, "cuentas_de_servicio": OPERADOR,
            "enlaces_iam": f".*:{OPERADOR}"}


def _medir(lector: Lector) -> tuple[dict[str, list[str]], list[str]]:
    """(the names found by category, the categories that could not be read)."""
    leidas = {c: lector.lista(c) for c in LISTAS} | {c: leer(lector) for c, leer in COMPUESTAS.items()}
    return ({c: [sanear(x, lector.proyecto) for x in nombres] for c, nombres in leidas.items() if nombres is not None},
            [c for c, nombres in leidas.items() if nombres is None])


def _juzgar(medido: dict[str, list[str]], reglas: dict[str, str]) -> tuple[dict, dict]:
    """(expected, unexpected) names by category, only the categories that hold something. No rule: all unexpected."""
    esperados, inesperados = {}, {}
    for categoria, nombres in medido.items():
        for nombre in nombres:
            permitido = categoria in reglas and re.fullmatch(reglas[categoria], nombre)
            (esperados if permitido else inesperados).setdefault(categoria, []).append(nombre)
    return esperados, inesperados


def inventario(consultar, proyecto: str, cuenta: str | None = None, con_desplegado: bool = False) -> dict:
    medido, no_medido = _medir(Lector(consultar, proyecto, cuenta))
    esperados, inesperados = _juzgar(medido, permitidos(con_desplegado))
    return {"fecha": date.today().isoformat(), "region": REGION, "con_desplegado": con_desplegado,
            "por_categoria": {c: len(nombres) for c, nombres in medido.items()},
            "total": sum(map(len, medido.values())), "esperados": esperados, "inesperados": inesperados,
            "no_medido": no_medido, "quedan": "revisar" if inesperados or no_medido else "nada"}


def proyecto_activo(consultar) -> str | None:
    """The configured project, if it has a project id's format (which also keeps an option out of argv)."""
    salida = consultar(["gcloud", "config", "get-value", "project"])
    return salida[0] if salida and PROYECTO.fullmatch(salida[0]) else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cuenta-facturacion", "--billing-account", default=os.environ.get("S22_CUENTA_FACTURACION"),
                    help="billing account for the budget category")
    ap.add_argument("--con-desplegado", "--with-deployed", action="store_true",
                    help="while deployed: every category is expected")
    a = ap.parse_args(argv)
    proyecto = proyecto_activo(consultar)
    if proyecto is None:
        print("no active Google Cloud project with a project id format", file=sys.stderr)
        return 1
    informe = inventario(consultar, proyecto, a.cuenta_facturacion, a.con_desplegado)
    print(json.dumps(informe, indent=2, ensure_ascii=False))
    return 0 if informe["quedan"] == "nada" else 1


if __name__ == "__main__":
    sys.exit(main())
