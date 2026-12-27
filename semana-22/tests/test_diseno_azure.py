"""Week 22, activity 8: the Azure design is pinned, checked in CI without credentials and complete ($0, offline).

The rules of the design itself are in semana-22/infra/azure/diseno.tftest.hcl, which Terraform runs on a mock provider. Here:
the pins agree, CI runs those rules, no secret argument reaches the module, and the diagram names the eleven boundaries.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

RAIZ = Path(__file__).absolute().parents[2]
MODULO = RAIZ / "semana-22" / "infra" / "azure"
DIAGRAMA = RAIZ / "semana-22" / "arquitectura" / "azure.mmd"
FLUJO = (RAIZ / ".github" / "workflows" / "eval-semana-22.yml").read_text(encoding="utf-8")
PRINCIPAL = (MODULO / "main.tf").read_text(encoding="utf-8")
PIN = json.loads((RAIZ / "semana-22" / "preparar" / "versiones.json").read_text(encoding="utf-8"))["proveedor_azurerm"]


def test_el_proveedor_esta_fijado_igual_en_los_tres_lugares():
    declarado = (MODULO / "versions.tf").read_text(encoding="utf-8")
    candado = (MODULO / ".terraform.lock.hcl").read_text(encoding="utf-8")
    assert re.search(rf'source\s+= "hashicorp/azurerm"\n\s+version = "= {re.escape(PIN["version"])}"', declarado)
    assert re.findall(r'^provider "([^"]+)"', candado, re.M) == ["registry.terraform.io/hashicorp/azurerm"]
    assert set(PIN["sha256"]) == {"linux_amd64", "darwin_arm64"}
    assert [s for s in PIN["sha256"].values() if f'"zh:{s}"' not in candado] == []


def test_ci_valida_el_modulo_y_corre_sus_reglas_sin_credenciales():
    paso = FLUJO.split("working-directory: semana-22/infra/azure\n")[1]
    ordenes = ["fmt -check -recursive", "init -backend=false -input=false -lockfile=readonly", "validate -no-color",
               "test -no-color"]
    posiciones = [paso.find(o) for o in ordenes]
    assert -1 not in posiciones and posiciones == sorted(posiciones)
    assert "terraform apply" not in FLUJO


def test_el_modulo_no_usa_ningun_argumento_que_lleve_un_secreto():
    prohibidos = ("administrator_password", "admin_password", "client_secret", "primary_access_key", "primary_key",
                  "connection_string", "primary_shared_key", "password_secret_name", "azurerm_key_vault_secret")
    assert [p for p in prohibidos if p in PRINCIPAL] == []


def test_las_reglas_corren_solo_con_el_proveedor_simulado():
    reglas = (MODULO / "diseno.tftest.hcl").read_text(encoding="utf-8")
    assert 'mock_provider "azurerm"' in reglas and not re.search(r'^provider "', reglas, re.M)


def test_el_diagrama_nombra_las_once_fronteras_y_cada_servicio_del_modulo():
    texto = DIAGRAMA.read_text(encoding="utf-8")
    assert DIAGRAMA.with_suffix(".svg").exists()
    assert [f"F{n}" for n in range(1, 12) if not re.search(rf"\bF{n}\b", texto)] == []
    for servicio in ("Container Apps", "PostgreSQL", "Cosmos DB", "Storage queue", "Claude Haiku 4.5", "Prompt Shields",
                     "Azure Language", "Key Vault", "Application Insights", "Container Registry", "Private endpoints"):
        assert servicio in texto, servicio
