"""Week 22, activity 5: read-only checks of what is deployed on Google Cloud ($0, no model; comprobar: to check).

    python semana-22/infra/comprobar.py [--cuenta-facturacion <billing-account>]

The plan check reads what Terraform means to do; this reads what exists: the database has no public address, requires a
client certificate and admits IAM users; no service account of the lab has a user-managed key; the default Compute Engine
account has no role; the `semana22` budget covers this project alone; the last loader execution's own report; and each
Cloud Run service is ready, runs as its own account, and admits one caller alone. What cannot be read does not pass. The labels are not read here: verificar_plan.py checks them on a plan.
No project id, project number or billing account appears in the report.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Callable

_spec = importlib.util.spec_from_file_location("inventario_s22_comprobar", Path(__file__).with_name("inventario.py"))
INV = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(INV)

INSTANCIA, TRABAJO, PRESUPUESTO = "semana22-bd", "semana22-cargador", "semana22"
BANDERA_IAM = {"name": "cloudsql.iam_authentication", "value": "on"}
UMBRALES = {(0.5, "CURRENT_SPEND"), (0.9, "CURRENT_SPEND"), (1.0, "CURRENT_SPEND"), (1.0, "FORECASTED_SPEND")}
FILTRO_CARGADOR = ('resource.type="cloud_run_job" AND labels."run.googleapis.com/execution_name"="{}" '
                   'AND jsonPayload.cargador:*')
# Service, the account that calls it, and its ingress.
SERVICIOS = (("api", "gateway", "all"), ("worker", "tareas", "internal"), ("herramientas", "worker", "all"))
# Accounts that exist in every deployment: if the list lacks them, it was not measured.
SIEMPRE = {"semana22-operador", "semana22-cargador"}


class Lector:
    """What gcloud answers about one project; None when it could not be read."""

    def __init__(self, consultar: Callable, proyecto: str):
        self._consultar, self.proyecto = consultar, proyecto

    def lineas(self, orden: str, *banderas: str, formato: str) -> list[str] | None:
        return self._consultar(["gcloud", *orden.split(), *banderas, f"--project={self.proyecto}", f"--format={formato}"])

    def json(self, orden: str, *banderas: str, tipo: type = dict):
        return INV._json(self.lineas(orden, *banderas, formato="json"), tipo)


def _campo(datos: dict, *ruta: str):
    """The value at the end of the path; None as soon as a step is missing or empty."""
    for nombre in ruta:
        datos = (datos or {}).get(nombre)
    return datos


def _es_de_computo(miembro: str) -> bool:
    """The default Compute Engine account, <project number>-compute."""
    return miembro.split("@", 1)[0].endswith("-compute")


def base_de_datos(lector: Lector, _cuenta: str | None) -> dict | None:
    instancia = lector.json(f"sql instances describe {INSTANCIA}")
    if instancia is None:
        return None
    red = _campo(instancia, "settings", "ipConfiguration")
    publicas = [d for d in _campo(instancia, "ipAddresses") or [] if d.get("type") != "PRIVATE"]
    partes = {"sin_direccion_publica": _campo(red, "ipv4Enabled") is False and not publicas,
              "private_service_connect": _campo(red, "pscConfig", "pscEnabled") is True,
              "exige_certificado": _campo(red, "sslMode") == "TRUSTED_CLIENT_CERTIFICATE_REQUIRED",
              "llave_propia": bool(_campo(instancia, "diskEncryptionConfiguration", "kmsKeyName")),
              "usuarios_iam": BANDERA_IAM in (_campo(instancia, "settings", "databaseFlags") or [])}
    return {"ok": all(partes.values()), **partes}


def llaves_de_cuentas(lector: Lector, _cuenta: str | None) -> dict | None:
    """User-managed keys of the lab's accounts and of the default Compute Engine one. The others are not this lab's."""
    correos = lector.lineas("iam service-accounts list", formato="value(email)")
    if correos is None:
        return None
    revisadas = [c for c in correos if c.startswith(INV.PREFIJO) or _es_de_computo(c)]
    llaves = [lector.lineas("iam service-accounts keys list", f"--iam-account={c}", "--managed-by=user",
                            formato="value(name)") for c in revisadas]
    if None in llaves:
        return None
    estan = SIEMPRE <= {c.split("@", 1)[0] for c in revisadas}
    return {"ok": estan and not any(llaves), "cuentas_revisadas": len(revisadas), "llaves": sum(map(len, llaves))}


def cuenta_de_computo(lector: Lector, _cuenta: str | None) -> dict | None:
    politica = lector.json(f"projects get-iam-policy {lector.proyecto}")
    if politica is None:
        return None
    roles = [e["role"] for e in politica.get("bindings") or []
             if any(map(_es_de_computo, e.get("members") or []))]
    return {"ok": not roles, "roles": roles}


def presupuesto(lector: Lector, cuenta: str | None) -> dict | None:
    numero = lector.lineas(f"projects describe {lector.proyecto}", formato="value(projectNumber)")
    presupuestos = lector.json("billing budgets list", f"--billing-account={cuenta}", tipo=list) if cuenta else None
    if not numero or presupuestos is None:
        return None
    propios = [b for b in presupuestos if b.get("displayName") == PRESUPUESTO]
    if len(propios) != 1:
        return {"ok": False, "encontrados": len(propios)}
    [uno] = propios
    umbrales = {(r.get("thresholdPercent"), r.get("spendBasis", "CURRENT_SPEND")) for r in uno.get("thresholdRules") or []}
    partes = {"solo_este_proyecto": _campo(uno, "budgetFilter", "projects") == [f"projects/{numero[0]}"],
              "alertas": umbrales == UMBRALES}
    return {"ok": all(partes.values()), **partes, "monto": _campo(uno, "amount", "specifiedAmount")}


def cargador(lector: Lector, _cuenta: str | None) -> dict | None:
    """The report the job writes after checking its own load. Only its last execution's: the log outlives a teardown, and
    a report of an earlier session must not pass for this one's."""
    ejecuciones = lector.json("run jobs executions list", f"--job={TRABAJO}", f"--region={INV.REGION}",
                              "--sort-by=~metadata.creationTimestamp", "--limit=1", tipo=list)
    if ejecuciones is None:
        return None
    if not ejecuciones or _campo(ejecuciones[0], "status", "succeededCount") != 1:
        return {"ok": False, "ultima_ejecucion": "fallida o en curso" if ejecuciones else "ninguna"}
    entradas = lector.json("logging read", FILTRO_CARGADOR.format(_campo(ejecuciones[0], "metadata", "name")), "--limit=1",
                           "--freshness=1d", tipo=list)
    if entradas is None:
        return None
    informe = entradas[0]["jsonPayload"]["cargador"] if entradas else {}
    return {"ok": informe.get("ok") is True, "informe": informe}


def _miembro(lector: Lector, nombre: str) -> str:
    return f"{INV.PREFIJO}-{nombre}@{lector.proyecto}.iam.gserviceaccount.com"


def _servicio(lector: Lector, nombre: str, quien: str, entrada: str) -> dict | None:
    donde = (f"{INV.PREFIJO}-{nombre}", f"--region={INV.REGION}")
    servicio = lector.json("run services describe", *donde)
    politica = lector.json("run services get-iam-policy", *donde)
    if servicio is None or politica is None:
        return None
    corre = _campo(servicio, "spec", "template", "spec") or {}
    condiciones = {c.get("type"): c.get("status") for c in _campo(servicio, "status", "conditions") or []}
    partes = {"listo": condiciones.get("Ready") == "True",
              "cuenta_propia": corre.get("serviceAccountName") == _miembro(lector, nombre),
              "imagen_por_digest": all("@sha256:" in c.get("image", "") for c in corre.get("containers") or [{}]),
              "entrada": _campo(servicio, "metadata", "annotations", "run.googleapis.com/ingress") == entrada,
              # The whole policy, not only the invoker role: any other binding is one this module did not write.
              "un_solo_invocador": [(e.get("role"), e.get("members")) for e in politica.get("bindings") or []] == [
                  ("roles/run.invoker", [f"serviceAccount:{_miembro(lector, quien)}"])]}
    return {"ok": all(partes.values()), **partes}


def servicios(lector: Lector, _cuenta: str | None) -> dict | None:
    """Each service, the one account that may call it and its ingress (ADR 0024 section 4)."""
    leidos = {n: _servicio(lector, n, quien, entrada) for n, quien, entrada in SERVICIOS}
    if None in leidos.values():
        return None
    return {"ok": all(r["ok"] for r in leidos.values()), **leidos}


COMPROBACIONES = {f.__name__: f for f in (base_de_datos, llaves_de_cuentas, cuenta_de_computo, presupuesto, cargador,
                                          servicios)}


def comprobar(consultar: Callable, proyecto: str, cuenta: str | None) -> dict:
    lector = Lector(consultar, proyecto)
    hechas = {n: f(lector, cuenta) or {"ok": False, "medido": False} for n, f in COMPROBACIONES.items()}
    informe = {"ok": all(r["ok"] for r in hechas.values()), "comprobaciones": hechas}
    return json.loads(INV.sanear(json.dumps(informe), proyecto))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cuenta-facturacion", "--billing-account", default=os.environ.get("S22_CUENTA_FACTURACION"),
                    help="billing account that holds the budget")
    a = ap.parse_args(argv)
    proyecto = INV.proyecto_activo(INV.consultar)
    if proyecto is None:
        print("no active Google Cloud project with a project id format", file=sys.stderr)
        return 1
    informe = comprobar(INV.consultar, proyecto, a.cuenta_facturacion)
    print(json.dumps(informe, indent=2, ensure_ascii=False))
    return 0 if informe["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
