"""Week 22, activity 4: the offline plan check (no credentials, no cloud). Reads `terraform show -json` output.

    python semana-22/infra/verificar_plan.py plan.json --schema tf_schema.json

It fails (exit 1) on the guarantees ADR 0024 makes that a plan can already show:
- a Cloud SQL instance with a public IPv4 address or authorized networks (the database has no public address);
- a user-managed service account key, or a password written through Terraform into a SQL user;
- a storage bucket without uniform bucket-level access;
- a labelable resource without the `proyecto` = semana22 and `componente` labels (the provider schema says which
  resources carry `labels`; the SQL instance carries them in `settings.user_labels`).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROYECTO = "semana22"
SQL = "google_sql_database_instance"


def recursos(plan: dict) -> list[dict]:
    """Every planned resource, including those of child modules."""
    encontrados: list[dict] = []

    def recorrer(modulo: dict | None) -> None:
        if not modulo:
            return
        encontrados.extend(modulo.get("resources") or [])
        for hijo in modulo.get("child_modules") or []:
            recorrer(hijo)

    recorrer((plan.get("planned_values") or {}).get("root_module"))
    return encontrados


def _primero(bloques: list[dict] | None) -> dict:
    """The one block of a nested block type, which a plan shows as a list; {} when it is not set."""
    return next(iter(bloques or []), {})


def _sql_publico(valores: dict) -> bool:
    ajustes = _primero(valores.get("settings"))
    red = _primero(ajustes.get("ip_configuration"))
    return red.get("ipv4_enabled") is True or bool(red.get("authorized_networks"))


def _etiquetas(valores: dict) -> dict:
    etiquetas = valores.get("labels")
    if isinstance(etiquetas, dict):
        return etiquetas
    # A Cloud SQL instance carries its labels inside settings.user_labels.
    return _primero(valores.get("settings")).get("user_labels") or {}


def _atributos(bloque: dict, *ruta: str) -> dict:
    """The attributes of a schema block, or of the nested block the path names; empty if there is no such block."""
    for nombre in ruta:
        bloque = bloque.get("block_types", {}).get(nombre, {}).get("block", {})
    return bloque.get("attributes", {})


def tipos_etiquetables(esquema: dict) -> set[str]:
    """Resource types whose provider schema has a `labels` attribute, plus the SQL instance (settings.user_labels)."""
    bloques = {tipo: recurso["block"] for proveedor in esquema["provider_schemas"].values()
               for tipo, recurso in proveedor.get("resource_schemas", {}).items()}
    return {tipo for tipo, bloque in bloques.items()
            if "labels" in _atributos(bloque) or "user_labels" in _atributos(bloque, "settings")}


def _sin_etiquetas(valores: dict) -> bool:
    etiquetas = _etiquetas(valores)
    return etiquetas.get("proyecto") != PROYECTO or not etiquetas.get("componente")


# Resource type -> (what is wrong with its planned values, how the defect reads).
PROHIBIDO = {
    SQL: (_sql_publico, "public database address (ipv4_enabled or authorized_networks)"),
    "google_service_account_key": (lambda _: True, "user-managed service account key"),
    "google_sql_user": (lambda v: bool(v.get("password")), "password written through Terraform"),
    "google_storage_bucket": (lambda v: v.get("uniform_bucket_level_access") is not True,
                              "storage bucket without uniform bucket-level access"),
}


def defectos(plan: dict, *, etiquetables: set[str]) -> list[str]:
    """The plan's defects: empty when the guarantees hold. A plan without resources proves nothing, so it is one."""
    planeados = recursos(plan)
    if not planeados:
        return ["the plan has no resources"]
    fallos = []
    for r in planeados:
        tipo, valores = r["type"], r.get("values") or {}
        revisiones = [PROHIBIDO[tipo]] if tipo in PROHIBIDO else []
        if tipo in etiquetables:
            revisiones.append((_sin_etiquetas, "missing proyecto/componente labels"))
        fallos += [f"{r['address']}: {texto}" for esta_mal, texto in revisiones if esta_mal(valores)]
    return fallos


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("plan", help="the JSON of `terraform show -json plan.bin`")
    ap.add_argument("--schema", required=True, help="the JSON of `terraform providers schema -json` (which types carry labels)")
    a = ap.parse_args(argv)
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    fallos = defectos(plan, etiquetables=tipos_etiquetables(json.loads(Path(a.schema).read_text(encoding="utf-8"))))
    if fallos:
        for fallo in fallos:
            print(f"defect: {fallo}", file=sys.stderr)
        return 1
    print(f"plan ok: {len(recursos(plan))} resources, the plan's guards hold")
    return 0


if __name__ == "__main__":
    sys.exit(main())
