# Week 22, activity 4: the inputs of the Google Cloud module (ADR 0024). Whatever names the account or an image
# digest comes at run time (desplegar.sh sets the first and writes a file with the second); none of it is committed.

variable "proyecto" {
  description = "Google Cloud project id of the week 12 project (never written to the repository)."
  type        = string
  nullable    = false
}

variable "numero_proyecto" {
  description = "Project number: it names the service agents that use the KMS key. desplegar.sh resolves it."
  type        = string
  nullable    = false
}

variable "region" {
  description = "The one region of the stack (ADR 0024 section 1)."
  type        = string
  default     = "us-central1"
}

# A service without an image is not deployed. This module creates the repository the images live in, so a session starts
# with none: desplegar.sh pushes them after the first apply and writes this variable's file for the second.
variable "imagenes" {
  description = "Container images by service, deployed by digest: us-central1-docker.pkg.dev/<project>/semana22/<name>@sha256:<digest>."
  type = object({
    api          = optional(string)
    worker       = optional(string)
    herramientas = optional(string)
    cargador     = optional(string)
  })
  default  = {}
  nullable = false
  validation {
    condition = alltrue([for i in values(var.imagenes) :
    can(regex("^us-central1-docker\\.pkg\\.dev/[a-z0-9-]+/semana22/[a-z]+@sha256:[0-9a-f]{64}$", i)) if i != null])
    error_message = "Each image must be in this project's semana22 repository and named by digest, not by tag."
  }
  validation {
    condition     = var.imagenes.worker == null || var.imagenes.herramientas != null
    error_message = "The worker calls the tools service: it cannot be deployed without the herramientas image."
  }
  validation {
    condition     = var.imagenes.api == null || var.imagenes.worker != null
    error_message = "The api sends each question to the worker: it cannot be deployed without the worker image."
  }
  validation {
    condition     = var.imagenes.api == null || (var.emisor_jwt != null && var.cliente_jwt != null)
    error_message = "The api checks the user's token: it cannot be deployed without emisor_jwt and cliente_jwt."
  }
}

# Who issues the user's token: the Cognito pool of semana-22/infra/cognito. Neither value is a secret, but both name the
# pool, so a plan does not print them. desplegar.sh reads them from the file that stack's deploy script writes.
variable "emisor_jwt" {
  description = "Issuer of the user's access token: https://cognito-idp.<aws region>.amazonaws.com/<pool id>."
  type        = string
  default     = null
  sensitive   = true
  validation {
    condition     = var.emisor_jwt == null || can(regex("^https://cognito-idp\\.[a-z0-9-]+\\.amazonaws\\.com/[a-z0-9-]+_[A-Za-z0-9]+$", var.emisor_jwt))
    error_message = "emisor_jwt must be the issuer URL of a Cognito user pool, without a trailing slash."
  }
}

variable "cliente_jwt" {
  description = "App client id the user's access token must carry in client_id."
  type        = string
  default     = null
  sensitive   = true
  validation {
    condition     = var.cliente_jwt == null || can(regex("^[A-Za-z0-9]{1,128}$", var.cliente_jwt))
    error_message = "cliente_jwt must be an app client id."
  }
}

variable "proveedor_modelo" {
  description = "Model adapter the worker selects: gemini (ADR 0024 section 5 while Claude has no quota) or vertex."
  type        = string
  default     = "gemini"
  validation {
    condition     = contains(["gemini", "vertex"], var.proveedor_modelo)
    error_message = "proveedor_modelo must be gemini or vertex."
  }
}
