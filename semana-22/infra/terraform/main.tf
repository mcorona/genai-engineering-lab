# Week 22, activity 4: the Google Cloud module of LegacyBridge on the second cloud (ADR 0024).
# One region (us-central1): Cloud Run api, worker, herramientas and the cargador job; Cloud SQL PostgreSQL with
# Private Service Connect; Firestore; Cloud Tasks; API Gateway; Model Armor; Secret Manager; Cloud KMS; Artifact
# Registry; Cloud Logging and Cloud Trace. The state and the image digests stay on the Mac, outside the repository.
# Cloud Tasks and Artifact Registry keep Google's default encryption: the first's key is one setting for the whole region,
# which this module cannot manage and which each teardown would leave on a dead key; the second holds public code.

provider "google" {
  project = var.proyecto
  region  = var.region
}

# ---------- APIs enabled by this module ----------

resource "google_project_service" "apis" {
  for_each                   = toset(local.apis)
  project                    = var.proyecto
  service                    = each.value
  disable_dependent_services = false
  disable_on_destroy         = false # the project used some of them before (Vertex AI); an enabled API costs nothing
}

# ---------- The session: a suffix for the names Google Cloud does not give back at once ----------
# A deleted KMS key's name can never be used again, and a deleted queue's only after 3 days. The suffix is the time of
# the first apply; it stays in the state while the session lives, and each teardown starts a new one.

resource "terraform_data" "sesion" {
  input = formatdate("YYYYMMDDhhmmss", timestamp())
  lifecycle {
    ignore_changes = [input]
  }
}

# ---------- Cloud KMS: the project key (CMEK on Cloud SQL and Secret Manager) ----------
# One key ring per session; destroying the key schedules the deletion of its versions, which is what bills.

resource "google_kms_key_ring" "semana22" {
  project    = var.proyecto
  name       = "semana22-${terraform_data.sesion.output}"
  location   = var.region
  depends_on = [google_project_service.apis]
}

resource "google_kms_crypto_key" "semana22" {
  name                       = "semana22"
  key_ring                   = google_kms_key_ring.semana22.id
  purpose                    = "ENCRYPT_DECRYPT"
  destroy_scheduled_duration = "86400s" # lab: 24 h; production: 30 days (ADR 0024 section 7)
  labels                     = local.etiquetas["llaves"]
}

# Each service encrypts with the key through its own agent, and only those two agents may use it. operador.sh
# --agentes creates the agents once: the pinned provider has no resource for them.
resource "google_kms_crypto_key_iam_member" "agentes" {
  for_each      = toset(["gcp-sa-cloud-sql", "gcp-sa-secretmanager"])
  crypto_key_id = google_kms_crypto_key.semana22.id
  role          = "roles/cloudkms.cryptoKeyEncrypterDecrypter"
  member        = "serviceAccount:service-${var.numero_proyecto}@${each.value}.iam.gserviceaccount.com"
}

# ---------- Service accounts and least privilege ----------

resource "google_service_account" "cuentas" {
  for_each     = local.cuentas
  project      = var.proyecto
  account_id   = each.key
  display_name = each.key
  description  = each.value
  depends_on   = [google_project_service.apis]
}

resource "google_project_iam_member" "proyecto" {
  for_each = local.iam_proyecto
  project  = var.proyecto
  role     = each.value[1]
  member   = "serviceAccount:${google_service_account.cuentas[each.value[0]].email}"
}

resource "google_service_account_iam_member" "api_usa_tareas" {
  service_account_id = google_service_account.cuentas["semana22-tareas"].name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.cuentas["semana22-api"].email}"
}

# ---------- Network: semana22-red (no default route, no NAT, only private.googleapis.com and the PSC endpoint) ----------

resource "google_compute_network" "semana22" {
  project                         = var.proyecto
  name                            = "semana22-red"
  auto_create_subnetworks         = false
  routing_mode                    = "REGIONAL"
  delete_default_routes_on_create = true
  depends_on                      = [google_project_service.apis]
}

resource "google_compute_subnetwork" "semana22" {
  project                  = var.proyecto
  name                     = "semana22-red"
  region                   = var.region
  network                  = google_compute_network.semana22.id
  ip_cidr_range            = "10.22.0.0/24"
  private_ip_google_access = true
}

resource "google_compute_route" "private_googleapis" {
  project          = var.proyecto
  name             = "semana22-private-googleapis"
  network          = google_compute_network.semana22.name
  dest_range       = "199.36.153.8/30"
  next_hop_gateway = "default-internet-gateway"
  priority         = 1000
  description      = "private.googleapis.com on 443: the Cloud SQL Admin API the connector calls"
}

resource "google_compute_firewall" "egress_denegado" {
  project            = var.proyecto
  name               = "semana22-deny-egress"
  network            = google_compute_network.semana22.name
  direction          = "EGRESS"
  priority           = 65534
  destination_ranges = ["0.0.0.0/0"]
  deny {
    protocol = "all"
  }
}

resource "google_compute_firewall" "egress_googleapis" {
  project            = var.proyecto
  name               = "semana22-allow-googleapis"
  network            = google_compute_network.semana22.name
  direction          = "EGRESS"
  priority           = 1000
  destination_ranges = ["199.36.153.8/30"]
  allow {
    protocol = "tcp"
    ports    = ["443"]
  }
}

resource "google_compute_firewall" "egress_psc" {
  project            = var.proyecto
  name               = "semana22-allow-psc"
  network            = google_compute_network.semana22.name
  direction          = "EGRESS"
  priority           = 1000
  destination_ranges = ["${google_compute_address.psc.address}/32"]
  allow {
    protocol = "tcp"
    ports    = ["3307"] # the port the Cloud SQL connector dials, not PostgreSQL's 5432
  }
}

# ---------- Cloud SQL for PostgreSQL: no public IP, Private Service Connect, CMEK ----------

resource "google_sql_database_instance" "bd" {
  project             = var.proyecto
  name                = "semana22-bd"
  region              = var.region
  database_version    = "POSTGRES_16"
  encryption_key_name = google_kms_crypto_key.semana22.id
  deletion_protection = false # lab; production: true
  settings {
    tier              = "db-f1-micro"
    edition           = "ENTERPRISE"
    availability_type = "ZONAL"
    disk_type         = "PD_SSD"
    disk_size         = 10
    disk_autoresize   = false
    user_labels       = local.etiquetas["datos"]
    # Without this flag no IAM user can log in.
    database_flags {
      name  = "cloudsql.iam_authentication"
      value = "on"
    }
    backup_configuration {
      enabled                        = false # lab; production: on and point-in-time recovery
      point_in_time_recovery_enabled = false
    }
    ip_configuration {
      ipv4_enabled = false
      ssl_mode     = "TRUSTED_CLIENT_CERTIFICATE_REQUIRED" # the Cloud SQL connector always presents one
      psc_config {
        psc_enabled               = true
        allowed_consumer_projects = [var.proyecto]
      }
    }
  }
  depends_on = [google_project_service.apis, google_kms_crypto_key_iam_member.agentes]
}

# The read-only IAM database user of the tools service; its name is the service account's email without the suffix.
resource "google_sql_user" "herramientas" {
  project  = var.proyecto
  instance = google_sql_database_instance.bd.name
  name     = trimsuffix(google_service_account.cuentas["semana22-herramientas"].email, ".gserviceaccount.com")
  type     = "CLOUD_IAM_SERVICE_ACCOUNT"
}

resource "google_compute_address" "psc" {
  project      = var.proyecto
  name         = "semana22-psc"
  region       = var.region
  subnetwork   = google_compute_subnetwork.semana22.id
  address_type = "INTERNAL"
  purpose      = "GCE_ENDPOINT" # a regional endpoint's address; PRIVATE_SERVICE_CONNECT is for the global ones
  labels       = local.etiquetas["red"]
  depends_on   = [google_project_service.apis]
}

resource "google_compute_forwarding_rule" "psc" {
  project               = var.proyecto
  name                  = "semana22-psc"
  region                = var.region
  network               = google_compute_network.semana22.id
  subnetwork            = google_compute_subnetwork.semana22.id
  ip_address            = google_compute_address.psc.self_link # an endpoint takes the resource, not its number
  load_balancing_scheme = ""
  target                = google_sql_database_instance.bd.psc_service_attachment_link
  labels                = local.etiquetas["red"]
}

# The connector asks for the instance's own name (<id>.<id>.us-central1.sql.goog.), so the zone is that name.
resource "google_dns_managed_zone" "interna" {
  project     = var.proyecto
  name        = "semana22-internal"
  dns_name    = google_sql_database_instance.bd.dns_name
  visibility  = "private"
  description = "Internal DNS zone for the Cloud SQL Private Service Connect endpoint"
  labels      = local.etiquetas["red"]
  private_visibility_config {
    networks {
      network_url = google_compute_network.semana22.id
    }
  }
  depends_on = [google_project_service.apis]
}

resource "google_dns_record_set" "bd" {
  project      = var.proyecto
  managed_zone = google_dns_managed_zone.interna.name
  name         = google_sql_database_instance.bd.dns_name
  type         = "A"
  ttl          = 300
  rrdatas      = [google_compute_address.psc.address]
}

# Inside the VPC, every *.googleapis.com name resolves to private.googleapis.com, the only range with a route: the public
# answer for sqladmin.googleapis.com would be an address the network cannot reach.
resource "google_dns_managed_zone" "googleapis" {
  project     = var.proyecto
  name        = "semana22-googleapis"
  dns_name    = "googleapis.com."
  visibility  = "private"
  description = "Google APIs through private.googleapis.com"
  labels      = local.etiquetas["red"]
  private_visibility_config {
    networks {
      network_url = google_compute_network.semana22.id
    }
  }
  depends_on = [google_project_service.apis]
}

resource "google_dns_record_set" "googleapis_a" {
  project      = var.proyecto
  managed_zone = google_dns_managed_zone.googleapis.name
  name         = "private.googleapis.com."
  type         = "A"
  ttl          = 300
  rrdatas      = ["199.36.153.8", "199.36.153.9", "199.36.153.10", "199.36.153.11"]
}

resource "google_dns_record_set" "googleapis_cname" {
  project      = var.proyecto
  managed_zone = google_dns_managed_zone.googleapis.name
  name         = "*.googleapis.com."
  type         = "CNAME"
  ttl          = 300
  rrdatas      = ["private.googleapis.com."]
}

# ---------- Firestore: state store with TTL on expira ----------
# Google's default encryption: CMEK on Firestore needs an access request this project does not have (the API refused it
# live on 2026-12-23). Accepted by Manuel for the lab; in production, request the access before deploying.

resource "google_firestore_database" "default" {
  project         = var.proyecto
  name            = "(default)"
  location_id     = var.region
  type            = "FIRESTORE_NATIVE"
  deletion_policy = "DELETE"
  depends_on      = [google_project_service.apis]
}

resource "google_firestore_field" "ttl_expira" {
  project    = var.proyecto
  database   = google_firestore_database.default.name
  collection = "consultas"
  field      = "expira"
  ttl_config {}
}

# ---------- Cloud Tasks: one attempt (a retry would be a new paid run), concurrency 2 ----------

resource "google_cloud_tasks_queue" "consultas" {
  project  = var.proyecto
  name     = "consultas-${terraform_data.sesion.output}"
  location = var.region
  rate_limits {
    max_concurrent_dispatches = 2
    max_dispatches_per_second = 0.066
  }
  retry_config {
    max_attempts = 1
  }
  depends_on = [google_project_service.apis]
}

# ---------- Secret Manager: the Cloud SQL postgres password, filled by desplegar.sh (never in state) ----------

resource "google_secret_manager_secret" "bd_admin" {
  project   = var.proyecto
  secret_id = "semana22-bd-admin"
  labels    = local.etiquetas["secretos"]
  replication {
    user_managed {
      replicas {
        location = var.region
        customer_managed_encryption {
          kms_key_name = google_kms_crypto_key.semana22.id
        }
      }
    }
  }
  depends_on = [google_project_service.apis, google_kms_crypto_key_iam_member.agentes]
}

resource "google_secret_manager_secret_iam_member" "cargador" {
  project   = var.proyecto
  secret_id = google_secret_manager_secret.bd_admin.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.cuentas["semana22-cargador"].email}"
}

# ---------- Artifact Registry: container images deployed by digest ----------

resource "google_artifact_registry_repository" "semana22" {
  project       = var.proyecto
  location      = var.region
  repository_id = "semana22"
  format        = "DOCKER"
  description   = "LegacyBridge container images on Google Cloud"
  labels        = local.etiquetas["imagenes"]
  depends_on    = [google_project_service.apis]
}

# ---------- Cloud Run: api, worker, herramientas and the one-shot cargador job (each one, once its image exists) ----------

resource "google_cloud_run_v2_service" "api" {
  count    = var.imagenes.api == null ? 0 : 1
  project  = var.proyecto
  name     = "semana22-api"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL" # the URL is not public: only API Gateway's account has roles/run.invoker
  labels   = local.etiquetas["api"]

  deletion_protection = false # the provider's default would stop the teardown of each session
  template {
    service_account = google_service_account.cuentas["semana22-api"].email
    containers {
      image = var.imagenes.api
      ports {
        container_port = 8080
      }
      resources {
        cpu_idle = true # billed only while it answers; with limits set, the provider's default bills idle instances too
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }
      env {
        name  = "PROYECTO"
        value = var.proyecto
      }
      env {
        name  = "REGION"
        value = var.region
      }
      env {
        name  = "PROVEEDOR_ESTADO"
        value = "firestore"
      }
      env {
        name  = "VENCIMIENTO_EN_CURSO_S"
        value = "210" # the GET safety net of ADR 0024 section 3
      }
      env {
        name  = "COLA_TAREAS"
        value = google_cloud_tasks_queue.consultas.name
      }
      env {
        name  = "URL_WORKER"
        value = google_cloud_run_v2_service.worker[0].uri
      }
      env {
        name  = "CUENTA_TAREAS"
        value = google_service_account.cuentas["semana22-tareas"].email # Cloud Tasks signs with it towards the worker
      }
      env {
        name  = "EMISOR_JWT"
        value = var.emisor_jwt
      }
      env {
        name  = "CLIENTE_JWT"
        value = var.cliente_jwt
      }
    }
  }
  depends_on = [google_project_service.apis]
}

resource "google_cloud_run_v2_service" "worker" {
  count    = var.imagenes.worker == null ? 0 : 1
  project  = var.proyecto
  name     = "semana22-worker"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_INTERNAL_ONLY"
  labels   = local.etiquetas["worker"]

  deletion_protection = false
  template {
    service_account                  = google_service_account.cuentas["semana22-worker"].email
    timeout                          = "120s"
    max_instance_request_concurrency = 1
    containers {
      image = var.imagenes.worker
      ports {
        container_port = 8080
      }
      resources {
        cpu_idle = true # the traces are sent before the request ends
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }
      env {
        name  = "PROYECTO"
        value = var.proyecto
      }
      env {
        name  = "REGION"
        value = var.region
      }
      env {
        name  = "PLAZO_BUCLE_S"
        value = "98"
      }
      env {
        name  = "CACHE_PROMPT"
        value = "off"
      }
      env {
        name  = "RUTEO"
        value = "off"
      }
      env {
        name  = "PRESUPUESTO_TAREA"
        value = "techo_semana20"
      }
      env {
        name  = "PROVEEDOR_MODELO"
        value = var.proveedor_modelo
      }
      env {
        name  = "PROVEEDOR_GUARDARRAIL"
        value = "modelarmor"
      }
      env {
        name  = "PROVEEDOR_ESTADO"
        value = "firestore"
      }
      env {
        name  = "PROVEEDOR_TRAZAS"
        value = "gcp"
      }
      env {
        name  = "URL_HERRAMIENTAS"
        value = google_cloud_run_v2_service.herramientas[0].uri
      }
      env {
        name  = "PLANTILLA_GUARDARRAIL"
        value = google_model_armor_template.semana22.id # the full resource name, which the client asks for
      }
    }
  }
  depends_on = [google_project_service.apis]
}

resource "google_cloud_run_v2_service" "herramientas" {
  count    = var.imagenes.herramientas == null ? 0 : 1
  project  = var.proyecto
  name     = "semana22-herramientas"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL" # the worker is outside the VPC; only its account has roles/run.invoker
  labels   = local.etiquetas["herramientas"]

  deletion_protection = false
  template {
    service_account                  = google_service_account.cuentas["semana22-herramientas"].email
    timeout                          = "60s"
    max_instance_request_concurrency = 1
    containers {
      image = var.imagenes.herramientas
      ports {
        container_port = 8080
      }
      resources {
        cpu_idle = true # the database connector refreshes on use ("lazy"), not in the background
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }
      env {
        name  = "PROYECTO"
        value = var.proyecto
      }
      env {
        name  = "REGION"
        value = var.region
      }
      env {
        name  = "INSTANCIA_CLOUD_SQL"
        value = "${var.proyecto}:${var.region}:${google_sql_database_instance.bd.name}"
      }
      env {
        name  = "USUARIO_BD"
        value = google_sql_user.herramientas.name
      }
    }
    vpc_access {
      egress = "ALL_TRAFFIC"
      network_interfaces {
        network    = google_compute_network.semana22.id
        subnetwork = google_compute_subnetwork.semana22.id
      }
    }
  }
  depends_on = [google_project_service.apis]
}

resource "google_cloud_run_v2_job" "cargador" {
  count    = var.imagenes.cargador == null ? 0 : 1
  project  = var.proyecto
  name     = "semana22-cargador"
  location = var.region
  labels   = local.etiquetas["cargador"]

  deletion_protection = false
  template {
    task_count = 1
    template {
      service_account = google_service_account.cuentas["semana22-cargador"].email
      timeout         = "600s"
      max_retries     = 0
      containers {
        image = var.imagenes.cargador
        resources {
          limits = {
            cpu    = "1"
            memory = "512Mi"
          }
        }
        volume_mounts {
          name       = "bd-admin"
          mount_path = "/run/secrets/bd-admin"
        }
        env {
          name  = "INSTANCIA_CLOUD_SQL"
          value = "${var.proyecto}:${var.region}:${google_sql_database_instance.bd.name}"
        }
        env {
          name  = "USUARIO_LECTOR" # the loader gives it copilot_ro
          value = google_sql_user.herramientas.name
        }
        env {
          name  = "PROVEEDOR_SECRETOS"
          value = "archivo"
        }
        env {
          name  = "RUTA_SECRETO_BD"
          value = "/run/secrets/bd-admin/password"
        }
      }
      volumes {
        name = "bd-admin"
        secret {
          secret = google_secret_manager_secret.bd_admin.secret_id
          items {
            version = "latest"
            path    = "password"
          }
        }
      }
      vpc_access {
        egress = "ALL_TRAFFIC"
        network_interfaces {
          network    = google_compute_network.semana22.id
          subnetwork = google_compute_subnetwork.semana22.id
        }
      }
    }
  }
  depends_on = [google_project_service.apis]
}

# ---------- Run invoker bindings (resource-level, least privilege) ----------

# API Gateway signs its calls with the account its config names (desplegar.sh); this is that account's only role.
resource "google_cloud_run_v2_service_iam_member" "api_gateway" {
  count    = var.imagenes.api == null ? 0 : 1
  project  = var.proyecto
  location = var.region
  name     = google_cloud_run_v2_service.api[0].name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.cuentas["semana22-gateway"].email}"
}

resource "google_cloud_run_v2_service_iam_member" "worker_tareas" {
  count    = var.imagenes.worker == null ? 0 : 1
  project  = var.proyecto
  location = var.region
  name     = google_cloud_run_v2_service.worker[0].name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.cuentas["semana22-tareas"].email}"
}

resource "google_cloud_run_v2_service_iam_member" "herramientas_worker" {
  count    = var.imagenes.herramientas == null ? 0 : 1
  project  = var.proyecto
  location = var.region
  name     = google_cloud_run_v2_service.herramientas[0].name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.cuentas["semana22-worker"].email}"
}

# ---------- API Gateway: front door without JWT validation (the api service verifies the Cognito token) ----------
# The pinned google provider 8.12.0 does not offer API Gateway resources. desplegar.sh creates the API, its config
# from openapi.yaml.tftpl (deadline 15 s; jwt_audience = the api service URL; signed by semana22-gateway) and the
# gateway with gcloud; destruir.sh deletes them before the module.

# ---------- Logs and audit: 14-day retention in the lab; Data Access only for aiplatform ----------

resource "google_logging_project_bucket_config" "default" {
  project        = var.proyecto
  location       = "global"
  bucket_id      = "_Default"
  retention_days = 14
  depends_on     = [google_project_service.apis]
  lifecycle {
    prevent_destroy = false
  }
}

resource "google_project_iam_audit_config" "aiplatform_data_access" {
  project = var.proyecto
  service = "aiplatform.googleapis.com"
  audit_log_config {
    log_type = "DATA_READ"
  }
  audit_log_config {
    log_type = "DATA_WRITE"
  }
  depends_on = [google_project_service.apis]
}

# The budgets of ADR 0024 section 8 are not here: they outlive every session and need billing permissions, so the
# project's owner creates them once, in activity 5.
