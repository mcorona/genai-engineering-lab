# Week 22, activity 4: shared names and the two labels every labelable resource carries (proyecto and componente).

locals {
  proyecto_label = "semana22"

  # Every component of the design; each labelable resource takes the map of its component.
  etiquetas = {
    for c in [
      "red", "datos", "llaves", "secretos", "api", "worker", "herramientas", "cargador", "tareas", "gateway",
      "guardrail", "imagenes", "observabilidad", "presupuesto",
    ] : c => { proyecto = local.proyecto_label, componente = c }
  }

  # The runtime accounts of ADR 0024 section 4 and the API Gateway's, least privilege; every Cloud Run service names its
  # own. semana22-operador runs this module, so operador.sh creates it before the first plan.
  cuentas = {
    "semana22-api"          = "LegacyBridge API on Cloud Run: Cognito JWT check, Firestore, rate limit, Cloud Tasks enqueue"
    "semana22-worker"       = "LegacyBridge agent worker on Cloud Run: model calls, guardrail, state store, traces"
    "semana22-herramientas" = "LegacyBridge read-only SQL tools on Cloud Run, inside the VPC"
    "semana22-tareas"       = "Cloud Tasks OIDC identity that invokes the worker; no other role"
    "semana22-cargador"     = "One-shot loader job: Cloud SQL and the postgres password secret"
    "semana22-gateway"      = "API Gateway's identity towards the api service; no project role"
  }

  # Project-level roles of each runtime account (ADR 0024 section 4). Resource-level bindings are on their resources.
  iam_proyecto = {
    "api-datastore"     = ["semana22-api", "roles/datastore.user"]
    "api-cola"          = ["semana22-api", "roles/cloudtasks.enqueuer"]
    "worker-aiplatform" = ["semana22-worker", "roles/aiplatform.user"]
    "worker-datastore"  = ["semana22-worker", "roles/datastore.user"]
    "worker-armor"      = ["semana22-worker", "roles/modelarmor.user"]
    "worker-trazas"     = ["semana22-worker", "roles/telemetry.writer"]
    "worker-cuota"      = ["semana22-worker", "roles/serviceusage.serviceUsageConsumer"]
    "tools-cloudsql"    = ["semana22-herramientas", "roles/cloudsql.client"]
    "tools-instancia"   = ["semana22-herramientas", "roles/cloudsql.instanceUser"]
    "cargador-cloudsql" = ["semana22-cargador", "roles/cloudsql.client"]
  }

  # The APIs this module enables (ADR 0024 sections 1 and 9). They stay enabled after a teardown.
  apis = [
    "run.googleapis.com",
    "sqladmin.googleapis.com",
    "firestore.googleapis.com",
    "cloudtasks.googleapis.com",
    "apigateway.googleapis.com",
    "servicecontrol.googleapis.com",
    "servicemanagement.googleapis.com",
    "modelarmor.googleapis.com",
    "dlp.googleapis.com",
    "secretmanager.googleapis.com",
    "cloudkms.googleapis.com",
    "artifactregistry.googleapis.com",
    "telemetry.googleapis.com",
    "cloudtrace.googleapis.com",
    "logging.googleapis.com",
    "monitoring.googleapis.com",
    "aiplatform.googleapis.com",
    "compute.googleapis.com",
    "dns.googleapis.com",
    "iamcredentials.googleapis.com",
    "cloudresourcemanager.googleapis.com",
  ]
}
