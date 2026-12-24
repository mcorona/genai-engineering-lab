# Week 22, activity 4: non-sensitive outputs the operator scripts and the next activities read.

output "url_servicio_api" {
  description = "URL of the api Cloud Run service, the API Gateway config's backend address; empty while it is not deployed."
  value       = var.imagenes.api == null ? "" : google_cloud_run_v2_service.api[0].uri
}

output "instancia_bd" {
  description = "Cloud SQL instance name."
  value       = google_sql_database_instance.bd.name
}

output "plantilla_model_armor" {
  description = "Full resource name of the Model Armor template."
  value       = google_model_armor_template.semana22.name
}

output "repositorio_imagenes" {
  description = "Artifact Registry repository that holds the container images."
  value       = google_artifact_registry_repository.semana22.name
}
