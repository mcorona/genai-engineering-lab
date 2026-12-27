# Week 22, activity 8: LegacyBridge on Azure, on paper. Validated and tested offline; never applied.
# One region: Container Apps (api, herramientas), two Container Apps jobs (worker, one run per question; cargador, by hand),
# PostgreSQL flexible server inside the network, Cosmos DB serverless, a storage queue, Claude Haiku 4.5 in Microsoft Foundry,
# Content Safety and Language, Key Vault for the database's key, and Azure Monitor.
# No password, account key or connection string exists here: every call uses a managed identity.

provider "azurerm" {
  features {}
  subscription_id = var.suscripcion
  tenant_id       = var.inquilino
  # The default registers dozens of providers in the subscription.
  resource_provider_registrations = "none"
  storage_use_azuread             = true
}

locals {
  etiquetas = { proyecto = "semana22" }

  # One identity per component, each with its own roles below.
  componentes = toset(["api", "worker", "herramientas", "cargador", "bd"])

  # Azure AI services reached by the worker. Each one has its own account, because each one is priced and limited apart.
  ia = {
    modelo = { kind = "AIServices", sku = "S0" }
    escudo = { kind = "ContentSafety", sku = "S0" }
    idioma = { kind = "TextAnalytics", sku = "S" }
  }

  # Private DNS zones: the public name of each service resolves to its private address inside the network.
  zonas = {
    bd        = "legacybridge.private.postgres.database.azure.com"
    estado    = "privatelink.documents.azure.com"
    cola      = "privatelink.queue.core.windows.net"
    boveda    = "privatelink.vaultcore.azure.net"
    cognitivo = "privatelink.cognitiveservices.azure.com"
    foundry   = "privatelink.services.ai.azure.com"
  }

  # Private endpoints: the resource, the part of it that is reached, and its zones.
  enlaces = {
    estado = { recurso = azurerm_cosmosdb_account.estado.id, parte = "Sql", zonas = ["estado"] }
    cola   = { recurso = azurerm_storage_account.cola.id, parte = "queue", zonas = ["cola"] }
    boveda = { recurso = azurerm_key_vault.boveda.id, parte = "vault", zonas = ["boveda"] }
    modelo = { recurso = azurerm_cognitive_account.ia["modelo"].id, parte = "account", zonas = ["cognitivo", "foundry"] }
    escudo = { recurso = azurerm_cognitive_account.ia["escudo"].id, parte = "account", zonas = ["cognitivo"] }
    idioma = { recurso = azurerm_cognitive_account.ia["idioma"].id, parte = "account", zonas = ["cognitivo"] }
  }

  # Where the containers may connect, by service tag, on 443. Anything else on the internet is denied.
  salidas = {
    AzureActiveDirectory        = 100 # tokens of the managed identities
    AzureMonitor                = 110 # logs and traces
    AzureContainerRegistry      = 120 # images; a private endpoint needs the Premium registry
    MicrosoftContainerRegistry  = 130 # what Container Apps itself runs
    "AzureFrontDoor.FirstParty" = 140 # a dependency of the previous one
    Storage                     = 150 # the layers of the images
  }

  # Role assignments on one resource each (Cosmos DB has its own kind, below).
  permisos = {
    "api-cola"        = ["api", azurerm_storage_account.cola.id, "Storage Queue Data Message Sender"]
    "worker-cola"     = ["worker", azurerm_storage_account.cola.id, "Storage Queue Data Message Processor"]
    "worker-escala"   = ["worker", azurerm_storage_account.cola.id, "Storage Queue Data Reader"]
    "worker-modelo"   = ["worker", azurerm_cognitive_account.ia["modelo"].id, "Cognitive Services User"]
    "worker-escudo"   = ["worker", azurerm_cognitive_account.ia["escudo"].id, "Cognitive Services User"]
    "worker-idioma"   = ["worker", azurerm_cognitive_account.ia["idioma"].id, "Cognitive Services User"]
    "worker-trazas"   = ["worker", azurerm_application_insights.trazas.id, "Monitoring Metrics Publisher"]
    "bd-llave"        = ["bd", azurerm_key_vault.boveda.id, "Key Vault Crypto Service Encryption User"]
    "api-imagen"      = ["api", azurerm_container_registry.imagenes.id, "AcrPull"]
    "worker-imagen"   = ["worker", azurerm_container_registry.imagenes.id, "AcrPull"]
    "tools-imagen"    = ["herramientas", azurerm_container_registry.imagenes.id, "AcrPull"]
    "cargador-imagen" = ["cargador", azurerm_container_registry.imagenes.id, "AcrPull"]
  }

  bd_host = azurerm_postgresql_flexible_server.bd.fqdn
}

resource "azurerm_resource_group" "s22" {
  name     = "legacybridge-azure"
  location = var.region
  tags     = local.etiquetas
}

resource "azurerm_user_assigned_identity" "componentes" {
  for_each            = local.componentes
  name                = "legacybridge-${each.key}"
  resource_group_name = azurerm_resource_group.s22.name
  location            = var.region
  tags                = local.etiquetas
}

resource "azurerm_role_assignment" "permisos" {
  for_each             = local.permisos
  principal_id         = azurerm_user_assigned_identity.componentes[each.value[0]].principal_id
  principal_type       = "ServicePrincipal"
  scope                = each.value[1]
  role_definition_name = each.value[2]
}

# ---------- Network: private addresses inside, and only the listed Azure services outside ----------

resource "azurerm_virtual_network" "red" {
  name                = "legacybridge"
  resource_group_name = azurerm_resource_group.s22.name
  location            = var.region
  address_space       = ["10.23.0.0/16"]
  tags                = local.etiquetas
}

resource "azurerm_subnet" "apps" {
  name                 = "apps"
  resource_group_name  = azurerm_resource_group.s22.name
  virtual_network_name = azurerm_virtual_network.red.name
  address_prefixes     = ["10.23.0.0/27"]
  delegation {
    name = "container-apps"
    service_delegation {
      name    = "Microsoft.App/environments"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action"]
    }
  }
}

resource "azurerm_subnet" "bd" {
  name                 = "bd"
  resource_group_name  = azurerm_resource_group.s22.name
  virtual_network_name = azurerm_virtual_network.red.name
  address_prefixes     = ["10.23.1.0/28"]
  delegation {
    name = "postgresql"
    service_delegation {
      name    = "Microsoft.DBforPostgreSQL/flexibleServers"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action"]
    }
  }
}

resource "azurerm_subnet" "enlaces" {
  name                 = "enlaces"
  resource_group_name  = azurerm_resource_group.s22.name
  virtual_network_name = azurerm_virtual_network.red.name
  address_prefixes     = ["10.23.2.0/27"]
}

resource "azurerm_network_security_group" "apps" {
  name                = "legacybridge-apps"
  resource_group_name = azurerm_resource_group.s22.name
  location            = var.region
  tags                = local.etiquetas
}

resource "azurerm_network_security_rule" "salida_permitida" {
  for_each                    = local.salidas
  name                        = "allow-${replace(each.key, ".", "-")}"
  resource_group_name         = azurerm_resource_group.s22.name
  network_security_group_name = azurerm_network_security_group.apps.name
  priority                    = each.value
  direction                   = "Outbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_address_prefix       = "VirtualNetwork"
  source_port_range           = "*"
  destination_address_prefix  = each.key
  destination_port_range      = "443"
}

resource "azurerm_network_security_rule" "salida_denegada" {
  name                        = "deny-internet"
  resource_group_name         = azurerm_resource_group.s22.name
  network_security_group_name = azurerm_network_security_group.apps.name
  priority                    = 4000
  direction                   = "Outbound"
  access                      = "Deny"
  protocol                    = "*"
  source_address_prefix       = "*"
  source_port_range           = "*"
  destination_address_prefix  = "Internet"
  destination_port_range      = "*"
}

resource "azurerm_subnet_network_security_group_association" "apps" {
  subnet_id                 = azurerm_subnet.apps.id
  network_security_group_id = azurerm_network_security_group.apps.id
}

resource "azurerm_private_dns_zone" "zonas" {
  for_each            = local.zonas
  name                = each.value
  resource_group_name = azurerm_resource_group.s22.name
  tags                = local.etiquetas
}

resource "azurerm_private_dns_zone_virtual_network_link" "zonas" {
  for_each            = local.zonas
  name                = "legacybridge-${each.key}"
  private_dns_zone_id = azurerm_private_dns_zone.zonas[each.key].id
  virtual_network_id  = azurerm_virtual_network.red.id
  tags                = local.etiquetas
}

resource "azurerm_private_endpoint" "enlaces" {
  for_each            = local.enlaces
  name                = "legacybridge-${each.key}"
  resource_group_name = azurerm_resource_group.s22.name
  location            = var.region
  subnet_id           = azurerm_subnet.enlaces.id
  tags                = local.etiquetas
  private_service_connection {
    name                           = each.key
    is_manual_connection           = false
    private_connection_resource_id = each.value.recurso
    subresource_names              = [each.value.parte]
  }
  private_dns_zone_group {
    name                 = "default"
    private_dns_zone_ids = [for z in each.value.zonas : azurerm_private_dns_zone.zonas[z].id]
  }
}

# ---------- The database's own key (the customer-managed key of the other two clouds) ----------

resource "azurerm_key_vault" "boveda" {
  name                          = "legacybridge-${var.sufijo}"
  resource_group_name           = azurerm_resource_group.s22.name
  location                      = var.region
  tenant_id                     = var.inquilino
  sku_name                      = "standard"
  rbac_authorization_enabled    = true
  public_network_access_enabled = false
  purge_protection_enabled      = true # PostgreSQL requires it for its key
  soft_delete_retention_days    = 7    # lab; production: 90
  tags                          = local.etiquetas
  network_acls {
    bypass         = "AzureServices"
    default_action = "Deny"
  }
}

resource "azurerm_key_vault_key" "bd" {
  name         = "postgresql"
  key_vault_id = azurerm_key_vault.boveda.id
  key_type     = "RSA"
  key_size     = 3072
  key_opts     = ["wrapKey", "unwrapKey"]
  tags         = local.etiquetas
  # The first version's date. From then on each version expires after a year, and a new one replaces it 30 days before.
  expiration_date = "2027-12-31T00:00:00Z"
  lifecycle {
    ignore_changes = [expiration_date]
  }
  rotation_policy {
    expire_after         = "P1Y"
    notify_before_expiry = "P60D"
    automatic {
      time_before_expiry = "P30D"
    }
  }
}

# ---------- PostgreSQL: inside the network, Microsoft Entra only, no password ----------

resource "azurerm_postgresql_flexible_server" "bd" {
  name                          = "legacybridge-${var.sufijo}"
  resource_group_name           = azurerm_resource_group.s22.name
  location                      = var.region
  version                       = "16"
  sku_name                      = "B_Standard_B1ms" # lab; Microsoft does not recommend Burstable for production
  storage_mb                    = 32768
  backup_retention_days         = 7
  public_network_access_enabled = false
  delegated_subnet_id           = azurerm_subnet.bd.id
  private_dns_zone_id           = azurerm_private_dns_zone.zonas["bd"].id
  tags                          = local.etiquetas
  authentication {
    active_directory_auth_enabled = true
    password_auth_enabled         = false
    tenant_id                     = var.inquilino
  }
  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.componentes["bd"].id]
  }
  customer_managed_key {
    key_vault_key_id                  = azurerm_key_vault_key.bd.versionless_id # so a rotation reaches the database
    primary_user_assigned_identity_id = azurerm_user_assigned_identity.componentes["bd"].id
  }
  depends_on = [azurerm_private_dns_zone_virtual_network_link.zonas, azurerm_role_assignment.permisos]
}

# The loader is the administrator, and only while it runs: it loads the data and creates the read-only role of herramientas.
resource "azurerm_postgresql_flexible_server_active_directory_administrator" "cargador" {
  server_name         = azurerm_postgresql_flexible_server.bd.name
  resource_group_name = azurerm_resource_group.s22.name
  tenant_id           = var.inquilino
  object_id           = azurerm_user_assigned_identity.componentes["cargador"].principal_id
  principal_name      = azurerm_user_assigned_identity.componentes["cargador"].name
  principal_type      = "ServicePrincipal"
}

# ---------- The state of each question: Cosmos DB serverless, with a time to live per item ----------

resource "azurerm_cosmosdb_account" "estado" {
  name                          = "legacybridge-${var.sufijo}"
  resource_group_name           = azurerm_resource_group.s22.name
  location                      = var.region
  offer_type                    = "Standard"
  kind                          = "GlobalDocumentDB"
  local_authentication_enabled  = false
  public_network_access_enabled = false
  minimal_tls_version           = "Tls12"
  tags                          = local.etiquetas
  capabilities {
    name = "EnableServerless"
  }
  consistency_policy {
    consistency_level = "Strong" # the conditional writes and the rate limit read what was just written
  }
  geo_location {
    location          = var.region
    failover_priority = 0
  }
}

resource "azurerm_cosmosdb_sql_database" "estado" {
  name                = "legacybridge"
  resource_group_name = azurerm_resource_group.s22.name
  account_name        = azurerm_cosmosdb_account.estado.name
}

resource "azurerm_cosmosdb_sql_container" "consultas" {
  name                = "consultas"
  resource_group_name = azurerm_resource_group.s22.name
  account_name        = azurerm_cosmosdb_account.estado.name
  database_name       = azurerm_cosmosdb_sql_database.estado.name
  partition_key_paths = ["/id"]
  default_ttl         = -1 # on, with the time each item states
}

resource "azurerm_cosmosdb_sql_role_assignment" "estado" {
  for_each            = toset(["api", "worker"])
  resource_group_name = azurerm_resource_group.s22.name
  account_name        = azurerm_cosmosdb_account.estado.name
  principal_id        = azurerm_user_assigned_identity.componentes[each.key].principal_id
  # The built-in data contributor: items only, never the account.
  role_definition_id = "${azurerm_cosmosdb_account.estado.id}/sqlRoleDefinitions/00000000-0000-0000-0000-000000000002"
  scope              = azurerm_cosmosdb_account.estado.id
}

# ---------- The queue between api and worker ----------

# The rule wants a queue_properties block, which azurerm 5 removed. The logs go through azurerm_monitor_diagnostic_setting.cola.
# nosemgrep: terraform.azure.security.storage.storage-queue-services-logging.storage-queue-services-logging -- approved by Manuel, 2026-12-26
resource "azurerm_storage_account" "cola" {
  name                            = "legacybridge${var.sufijo}"
  resource_group_name             = azurerm_resource_group.s22.name
  location                        = var.region
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  shared_access_key_enabled       = false
  public_network_access           = "Disabled"
  allow_nested_items_to_be_public = false
  min_tls_version                 = "TLS1_2"
  tags                            = local.etiquetas
}

resource "azurerm_storage_queue" "consultas" {
  name               = "consultas"
  storage_account_id = azurerm_storage_account.cola.id
}

resource "azurerm_monitor_diagnostic_setting" "cola" {
  name                       = "logs"
  target_resource_id         = "${azurerm_storage_account.cola.id}/queueServices/default"
  log_analytics_workspace_id = azurerm_log_analytics_workspace.registros.id
  dynamic "enabled_log" {
    for_each = toset(["StorageRead", "StorageWrite", "StorageDelete"])
    content {
      category = enabled_log.value
    }
  }
}

# ---------- The model and the two guardrail services ----------

resource "azurerm_cognitive_account" "ia" {
  for_each                      = local.ia
  name                          = "legacybridge-${each.key}-${var.sufijo}"
  resource_group_name           = azurerm_resource_group.s22.name
  location                      = var.region
  kind                          = each.value.kind
  sku_name                      = each.value.sku
  custom_subdomain_name         = "legacybridge-${each.key}-${var.sufijo}" # token access and private endpoints need it
  local_auth_enabled            = false
  public_network_access_enabled = false
  tags                          = local.etiquetas
  network_acls {
    default_action = "Deny"
  }
}

# Global Standard: Microsoft may process a request in any region. Its pages disagree on a US data zone for this model.
resource "azurerm_cognitive_deployment" "claude" {
  name                   = "claude-haiku-4-5"
  cognitive_account_id   = azurerm_cognitive_account.ia["modelo"].id
  version_upgrade_option = "NoAutoUpgrade"
  model {
    format  = "Anthropic"
    name    = "claude-haiku-4-5"
    version = var.version_modelo
  }
  sku {
    name     = "GlobalStandard"
    capacity = 1
  }
}

# ---------- Images, logs and traces ----------

resource "azurerm_container_registry" "imagenes" {
  name                = "legacybridge${var.sufijo}"
  resource_group_name = azurerm_resource_group.s22.name
  location            = var.region
  sku                 = "Basic" # a private endpoint needs Premium; the images hold public code
  admin_enabled       = false
  tags                = local.etiquetas
}

resource "azurerm_log_analytics_workspace" "registros" {
  name                         = "legacybridge"
  resource_group_name          = azurerm_resource_group.s22.name
  location                     = var.region
  sku                          = "PerGB2018"
  retention_in_days            = 30
  daily_quota_gb               = 0.1
  local_authentication_enabled = false
  tags                         = local.etiquetas
}

resource "azurerm_application_insights" "trazas" {
  name                         = "legacybridge"
  resource_group_name          = azurerm_resource_group.s22.name
  location                     = var.region
  workspace_id                 = azurerm_log_analytics_workspace.registros.id
  application_type             = "other"
  local_authentication_enabled = false
  tags                         = local.etiquetas
}

# ---------- Container Apps ----------

resource "azurerm_container_app_environment" "s22" {
  name                     = "legacybridge"
  resource_group_name      = azurerm_resource_group.s22.name
  location                 = var.region
  infrastructure_subnet_id = azurerm_subnet.apps.id
  logs_destination         = "azure-monitor" # through a diagnostic setting: the other way needs the workspace's key
  mutual_tls_enabled       = true
  tags                     = local.etiquetas
  workload_profile {
    name                  = "Consumption"
    workload_profile_type = "Consumption"
  }
  depends_on = [azurerm_subnet_network_security_group_association.apps, azurerm_network_security_rule.salida_denegada]
}

resource "azurerm_monitor_diagnostic_setting" "apps" {
  name                       = "logs"
  target_resource_id         = azurerm_container_app_environment.s22.id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.registros.id
  enabled_log {
    category_group = "allLogs"
  }
}

locals {
  # What every container receives. Names and addresses only: there is no secret to pass.
  entorno_comun = {
    PROVEEDOR_ESTADO = "cosmos"
    ESTADO_ENDPOINT  = azurerm_cosmosdb_account.estado.endpoint
    COLA_CUENTA      = azurerm_storage_account.cola.name
    COLA_NOMBRE      = azurerm_storage_queue.consultas.name
  }
  entornos = {
    api = merge(local.entorno_comun, { EMISOR_JWT = var.emisor_jwt, CLIENTE_JWT = var.cliente_jwt })
    worker = merge(local.entorno_comun, {
      PROVEEDOR_MODELO      = "foundry"
      PROVEEDOR_GUARDARRAIL = "azure"
      PROVEEDOR_TRAZAS      = "azure"
      MODELO_ENDPOINT       = "https://${azurerm_cognitive_account.ia["modelo"].custom_subdomain_name}.services.ai.azure.com/anthropic"
      MODELO_DESPLIEGUE     = azurerm_cognitive_deployment.claude.name
      ESCUDO_ENDPOINT       = azurerm_cognitive_account.ia["escudo"].endpoint
      IDIOMA_ENDPOINT       = azurerm_cognitive_account.ia["idioma"].endpoint
      HERRAMIENTAS_URL      = "https://legacybridge-herramientas.internal.${azurerm_container_app_environment.s22.default_domain}"
    })
    herramientas = { BD_HOST = local.bd_host }
    cargador     = { BD_HOST = local.bd_host }
  }
  # api answers from the internet; herramientas only inside the environment.
  servicios = { api = true, herramientas = false }
}

resource "azurerm_container_app" "servicios" {
  for_each                     = local.servicios
  name                         = "legacybridge-${each.key}"
  resource_group_name          = azurerm_resource_group.s22.name
  container_app_environment_id = azurerm_container_app_environment.s22.id
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"
  tags                         = local.etiquetas
  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.componentes[each.key].id]
  }
  registry {
    server   = azurerm_container_registry.imagenes.login_server
    identity = azurerm_user_assigned_identity.componentes[each.key].id
  }
  ingress {
    external_enabled           = each.value
    allow_insecure_connections = false
    target_port                = 8080
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }
  template {
    min_replicas = 0
    max_replicas = 2
    container {
      name   = each.key
      image  = var.imagenes[each.key]
      cpu    = 0.5
      memory = "1Gi"
      dynamic "env" {
        for_each = nonsensitive(toset(keys(local.entornos[each.key])))
        content {
          name  = env.value
          value = local.entornos[each.key][env.value]
        }
      }
    }
  }
  depends_on = [azurerm_role_assignment.permisos]
}

# One run per message, never retried: a second attempt would be a new paid run. Two at a time, as in the Google Cloud port.
resource "azurerm_container_app_job" "worker" {
  name                         = "legacybridge-worker"
  resource_group_name          = azurerm_resource_group.s22.name
  location                     = var.region
  container_app_environment_id = azurerm_container_app_environment.s22.id
  workload_profile_name        = "Consumption"
  replica_timeout_in_seconds   = 210
  replica_retry_limit          = 0
  tags                         = local.etiquetas
  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.componentes["worker"].id]
  }
  registry {
    server   = azurerm_container_registry.imagenes.login_server
    identity = azurerm_user_assigned_identity.componentes["worker"].id
  }
  event_trigger_config {
    parallelism              = 1
    replica_completion_count = 1
    scale {
      min_executions              = 0
      max_executions              = 2
      polling_interval_in_seconds = 10
      rules {
        name             = "consultas"
        custom_rule_type = "azure-queue"
        identity_id      = azurerm_user_assigned_identity.componentes["worker"].id
        metadata = {
          accountName = azurerm_storage_account.cola.name
          queueName   = azurerm_storage_queue.consultas.name
          queueLength = "1"
        }
      }
    }
  }
  template {
    container {
      name   = "worker"
      image  = var.imagenes.worker
      cpu    = 1
      memory = "2Gi"
      dynamic "env" {
        for_each = local.entornos.worker
        content {
          name  = env.key
          value = env.value
        }
      }
    }
  }
  depends_on = [azurerm_role_assignment.permisos]
}

resource "azurerm_container_app_job" "cargador" {
  name                         = "legacybridge-cargador"
  resource_group_name          = azurerm_resource_group.s22.name
  location                     = var.region
  container_app_environment_id = azurerm_container_app_environment.s22.id
  workload_profile_name        = "Consumption"
  replica_timeout_in_seconds   = 600
  replica_retry_limit          = 0
  tags                         = local.etiquetas
  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.componentes["cargador"].id]
  }
  registry {
    server   = azurerm_container_registry.imagenes.login_server
    identity = azurerm_user_assigned_identity.componentes["cargador"].id
  }
  manual_trigger_config {
    parallelism              = 1
    replica_completion_count = 1
  }
  template {
    container {
      name   = "cargador"
      image  = var.imagenes.cargador
      cpu    = 0.5
      memory = "1Gi"
      dynamic "env" {
        for_each = local.entornos.cargador
        content {
          name  = env.key
          value = env.value
        }
      }
    }
  }
  depends_on = [azurerm_role_assignment.permisos]
}

# ---------- Spend: alerts only. An Azure budget stops nothing, so the caps stay in the worker's code ----------

resource "azurerm_consumption_budget_resource_group" "s22" {
  name              = "legacybridge"
  resource_group_id = azurerm_resource_group.s22.id
  amount            = var.presupuesto_mensual
  time_grain        = "Monthly"
  time_period {
    start_date = var.inicio_presupuesto
  }
  dynamic "notification" {
    for_each = { "50" = "Actual", "90" = "Actual", "100" = "Forecasted" }
    content {
      operator       = "GreaterThanOrEqualTo"
      threshold      = notification.key
      threshold_type = notification.value
      contact_roles  = ["Owner"] # no address in the repository
    }
  }
}
