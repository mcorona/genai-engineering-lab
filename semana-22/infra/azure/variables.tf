# Week 22, activity 8: the inputs of the Azure design. Whatever names an account comes at run time; none of it is committed.

variable "suscripcion" {
  description = "Azure subscription id (never written to the repository)."
  type        = string
  nullable    = false
}

variable "inquilino" {
  description = "Microsoft Entra tenant id of the subscription (never written to the repository)."
  type        = string
  nullable    = false
}

variable "sufijo" {
  description = "Suffix for the names that are unique in all of Azure: 4 to 8 lowercase letters or digits."
  type        = string
  nullable    = false
  validation {
    condition     = can(regex("^[a-z0-9]{4,8}$", var.sufijo))
    error_message = "sufijo must be 4 to 8 lowercase letters or digits."
  }
}

variable "region" {
  description = "The one region: West US 3 lists the Burstable database tier, which East US 2 does not (read 2026-12-26)."
  type        = string
  default     = "westus3"
}

variable "imagenes" {
  description = "Container images by service, by digest, in this module's registry: <registry>/<name>@sha256:<digest>."
  type = object({
    api          = string
    worker       = string
    herramientas = string
    cargador     = string
  })
  nullable = false
  validation {
    condition     = alltrue([for i in values(var.imagenes) : can(regex("^[a-z0-9]+\\.azurecr\\.io/[a-z]+@sha256:[0-9a-f]{64}$", i))])
    error_message = "Each image must be in an Azure registry and named by digest, not by tag."
  }
}

variable "emisor_jwt" {
  description = "Issuer of the user's access token. It names the user directory, so a plan does not print it."
  type        = string
  nullable    = false
  sensitive   = true
}

variable "cliente_jwt" {
  description = "Application id the user's access token must carry."
  type        = string
  nullable    = false
  sensitive   = true
}

variable "version_modelo" {
  description = "Version of claude-haiku-4-5 to deploy: in Foundry, 2 is the one hosted on Azure and 1 on Anthropic's infrastructure."
  type        = string
  default     = "2"
  validation {
    condition     = contains(["1", "2"], var.version_modelo)
    error_message = "version_modelo must be 1 or 2."
  }
}

variable "presupuesto_mensual" {
  description = "Monthly budget of the resource group, in the billing currency. It sends alerts and stops nothing."
  type        = number
  default     = 200
}

variable "inicio_presupuesto" {
  description = "First day of the budget's first month, for example 2027-01-01T00:00:00Z."
  type        = string
  default     = "2027-01-01T00:00:00Z"
}
