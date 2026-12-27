# Week 22, activity 8: the rules of the Azure design, checked on an offline plan (diseno: design). `terraform test` uses a mock
# provider: no credentials, no network and no cost. A mock does not show the errors that only Azure's API returns.

mock_provider "azurerm" {
  mock_resource "azurerm_resource_group" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg" }
  }
  mock_resource "azurerm_user_assigned_identity" {
    defaults = {
      id           = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.ManagedIdentity/userAssignedIdentities/id"
      principal_id = "00000000-0000-0000-0000-000000000001"
    }
  }
  mock_resource "azurerm_virtual_network" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.Network/virtualNetworks/red" }
  }
  mock_resource "azurerm_subnet" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.Network/virtualNetworks/red/subnets/s" }
  }
  mock_resource "azurerm_network_security_group" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.Network/networkSecurityGroups/nsg" }
  }
  mock_resource "azurerm_private_dns_zone" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.Network/privateDnsZones/z.example" }
  }
  mock_resource "azurerm_key_vault" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.KeyVault/vaults/kv" }
  }
  mock_resource "azurerm_key_vault_key" {
    defaults = {
      id             = "https://kv.vault.azure.net/keys/postgresql/00000000000000000000000000000000"
      versionless_id = "https://kv.vault.azure.net/keys/postgresql"
    }
  }
  mock_resource "azurerm_postgresql_flexible_server" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.DBforPostgreSQL/flexibleServers/bd" }
  }
  mock_resource "azurerm_cosmosdb_account" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.DocumentDB/databaseAccounts/estado" }
  }
  mock_resource "azurerm_storage_account" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.Storage/storageAccounts/cola" }
  }
  mock_resource "azurerm_cognitive_account" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.CognitiveServices/accounts/ia" }
  }
  mock_resource "azurerm_container_registry" {
    defaults = {
      id           = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.ContainerRegistry/registries/acr"
      login_server = "offline.azurecr.io"
    }
  }
  mock_resource "azurerm_log_analytics_workspace" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.OperationalInsights/workspaces/w" }
  }
  mock_resource "azurerm_application_insights" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.Insights/components/t" }
  }
  mock_resource "azurerm_container_app_environment" {
    defaults = { id = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg/providers/Microsoft.App/managedEnvironments/e" }
  }
}

variables {
  suscripcion = "00000000-0000-0000-0000-000000000000"
  inquilino   = "00000000-0000-0000-0000-000000000000"
  sufijo      = "offline"
  emisor_jwt  = "https://issuer.example"
  cliente_jwt = "offline"
  imagenes = {
    api          = "offline.azurecr.io/api@sha256:0000000000000000000000000000000000000000000000000000000000000000"
    worker       = "offline.azurecr.io/worker@sha256:0000000000000000000000000000000000000000000000000000000000000000"
    herramientas = "offline.azurecr.io/herramientas@sha256:0000000000000000000000000000000000000000000000000000000000000000"
    cargador     = "offline.azurecr.io/cargador@sha256:0000000000000000000000000000000000000000000000000000000000000000"
  }
}

# `apply` on a mock provider creates nothing: it gives values to what a plan leaves unknown.
run "ningun_servicio_de_datos_es_publico" {
  command = apply
  assert {
    condition = alltrue([
      !azurerm_postgresql_flexible_server.bd.public_network_access_enabled,
      !azurerm_cosmosdb_account.estado.public_network_access_enabled,
      azurerm_storage_account.cola.public_network_access == "Disabled",
      !azurerm_key_vault.boveda.public_network_access_enabled,
    ])
    error_message = "A data service accepts connections from the internet."
  }
  assert {
    condition     = alltrue([for c in azurerm_cognitive_account.ia : !c.public_network_access_enabled])
    error_message = "An AI service accepts connections from the internet."
  }
  assert {
    condition     = toset(keys(azurerm_private_endpoint.enlaces)) == toset(["estado", "cola", "boveda", "modelo", "escudo", "idioma"])
    error_message = "A closed service has no private endpoint."
  }
}

run "no_hay_llaves_ni_contrasenas" {
  command = apply
  assert {
    condition = alltrue([
      !azurerm_postgresql_flexible_server.bd.authentication[0].password_auth_enabled,
      azurerm_postgresql_flexible_server.bd.authentication[0].active_directory_auth_enabled,
      !azurerm_cosmosdb_account.estado.local_authentication_enabled,
      !azurerm_storage_account.cola.shared_access_key_enabled,
      !azurerm_container_registry.imagenes.admin_enabled,
      !azurerm_application_insights.trazas.local_authentication_enabled,
      !azurerm_log_analytics_workspace.registros.local_authentication_enabled,
    ])
    error_message = "A service accepts a password or a key."
  }
  assert {
    condition     = alltrue([for c in azurerm_cognitive_account.ia : !c.local_auth_enabled])
    error_message = "An AI service accepts a key."
  }
}

run "solo_la_api_responde_a_internet" {
  command = apply
  assert {
    condition = (azurerm_container_app.servicios["api"].ingress[0].external_enabled
    && !azurerm_container_app.servicios["herramientas"].ingress[0].external_enabled)
    error_message = "Only the api may have external ingress."
  }
  assert {
    condition     = alltrue([for s in azurerm_container_app.servicios : !s.ingress[0].allow_insecure_connections])
    error_message = "A service accepts plain HTTP."
  }
}

run "la_salida_a_internet_se_niega_despues_de_las_excepciones" {
  command = apply
  assert {
    condition = (azurerm_network_security_rule.salida_denegada.access == "Deny"
      && azurerm_network_security_rule.salida_denegada.destination_address_prefix == "Internet"
    && alltrue([for r in azurerm_network_security_rule.salida_permitida : r.priority < azurerm_network_security_rule.salida_denegada.priority]))
    error_message = "The internet must be denied, after the listed exceptions."
  }
  assert {
    condition     = alltrue([for r in azurerm_network_security_rule.salida_permitida : !contains(["*", "Internet", "AzureCloud"], r.destination_address_prefix)])
    error_message = "An exception is too wide."
  }
}

run "una_pregunta_es_una_sola_corrida" {
  command = apply
  assert {
    condition = (azurerm_container_app_job.worker.replica_retry_limit == 0
    && azurerm_container_app_job.worker.event_trigger_config[0].scale[0].max_executions == 2)
    error_message = "A question must run once, with at most two at a time."
  }
}

run "permisos_minimos" {
  command = apply
  assert {
    condition = length(setintersection(toset([for p in azurerm_role_assignment.permisos : p.role_definition_name]),
    toset(["Owner", "Contributor", "User Access Administrator"]))) == 0
    error_message = "A component has a broad role."
  }
  assert {
    condition     = alltrue([for p in azurerm_role_assignment.permisos : p.scope != azurerm_resource_group.s22.id])
    error_message = "A role covers the whole resource group."
  }
  assert {
    condition     = toset([for k, p in local.permisos : k if p[0] == "herramientas"]) == toset(["tools-imagen"])
    error_message = "herramientas only pulls its image: its access to the data is a database role."
  }
}

run "la_llave_de_la_base_es_propia" {
  command = apply
  assert {
    condition     = length(azurerm_postgresql_flexible_server.bd.customer_managed_key) == 1 && azurerm_key_vault.boveda.purge_protection_enabled
    error_message = "The database needs its own key, in a vault with purge protection."
  }
  assert {
    condition     = azurerm_key_vault_key.bd.rotation_policy[0].automatic[0].time_before_expiry == "P30D"
    error_message = "The key must rotate before it expires: the database stops if its key does."
  }
}

run "los_accesos_a_la_cola_se_registran" {
  command = apply
  assert {
    condition     = toset([for l in azurerm_monitor_diagnostic_setting.cola.enabled_log : l.category]) == toset(["StorageRead", "StorageWrite", "StorageDelete"])
    error_message = "Reads, writes and deletions of the queue must be logged."
  }
}

run "una_imagen_con_etiqueta_se_rechaza" {
  command = plan
  variables {
    imagenes = {
      api          = "offline.azurecr.io/api:latest"
      worker       = "offline.azurecr.io/worker@sha256:0000000000000000000000000000000000000000000000000000000000000000"
      herramientas = "offline.azurecr.io/herramientas@sha256:0000000000000000000000000000000000000000000000000000000000000000"
      cargador     = "offline.azurecr.io/cargador@sha256:0000000000000000000000000000000000000000000000000000000000000000"
    }
  }
  expect_failures = [var.imagenes]
}
