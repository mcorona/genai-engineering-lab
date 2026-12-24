# Week 22, activity 4: the inputs of the Google Cloud module (ADR 0024). Whatever names the account or an image
# digest comes at run time (lab.tfvars, ignored by git or -var flags); none of it is committed.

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

variable "cuenta_facturacion" {
  description = "Billing account id (XXXXXX-XXXXXX-XXXXXX) for the budget; never written to the repository."
  type        = string
  nullable    = false
  sensitive   = true # a plan prints it otherwise
}

variable "region" {
  description = "The one region of the stack (ADR 0024 section 1)."
  type        = string
  default     = "us-central1"
}

variable "imagenes" {
  description = "Container images by service, deployed by digest: us-central1-docker.pkg.dev/<project>/semana22/<name>@sha256:<digest>."
  type = object({
    api          = string
    worker       = string
    herramientas = string
    cargador     = string
  })
  validation {
    condition = alltrue([for i in values(var.imagenes) :
    can(regex("^us-central1-docker\\.pkg\\.dev/[a-z0-9-]+/semana22/[a-z]+@sha256:[0-9a-f]{64}$", i))])
    error_message = "Each image must be in this project's semana22 repository and named by digest, not by tag."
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

variable "presupuesto_mxn" {
  description = "The project budget's amount in the billing account's currency (MXN), proposed in ADR 0024 section 8."
  type        = number
  default     = 200
}
