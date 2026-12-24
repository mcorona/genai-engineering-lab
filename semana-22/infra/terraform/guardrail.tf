# Week 22, activity 4: the Model Armor template of ADR 0024 section 5 (us-central1).
# Prompt injection and jailbreak (multi-language detection is enabled on each request), harmful content (RAI) and
# Sensitive Data Protection in the advanced configuration: inspect and de-identify, with email, phone and CURP as
# built-in infoTypes and RFC as a custom regex. The template is referenced by its full name in the worker.

resource "google_data_loss_prevention_inspect_template" "semana22" {
  parent       = "projects/${var.proyecto}/locations/${var.region}"
  display_name = "semana22"
  description  = "LegacyBridge on Google Cloud: email, phone, CURP and RFC for Model Armor"
  template_id  = "semana22"
  inspect_config {
    info_types {
      name = "EMAIL_ADDRESS"
    }
    info_types {
      name = "PHONE_NUMBER"
    }
    info_types {
      name = "MEXICO_CURP_NUMBER"
    }
    custom_info_types {
      info_type {
        name = "RFC_MX"
      }
      likelihood = "LIKELY"
      regex {
        pattern = "[A-Z&Ñ]{3,4}[0-9]{2}(0[1-9]|1[0-2])(0[1-9]|[12][0-9]|3[01])[A-Z0-9]{2}[0-9A]"
      }
    }
  }
  depends_on = [google_project_service.apis]
}

resource "google_data_loss_prevention_deidentify_template" "semana22" {
  parent       = "projects/${var.proyecto}/locations/${var.region}"
  display_name = "semana22"
  description  = "LegacyBridge on Google Cloud: anonymize each finding with its infoType name"
  template_id  = "semana22"
  deidentify_config {
    info_type_transformations {
      transformations {
        primitive_transformation {
          replace_with_info_type_config = true
        }
      }
    }
  }
  depends_on = [google_project_service.apis]
}

resource "google_model_armor_template" "semana22" {
  project     = var.proyecto
  location    = var.region
  template_id = "semana22"
  labels      = local.etiquetas["guardrail"]
  filter_config {
    rai_settings {
      rai_filters {
        filter_type      = "HATE_SPEECH"
        confidence_level = "MEDIUM_AND_ABOVE"
      }
      rai_filters {
        filter_type      = "HARASSMENT"
        confidence_level = "MEDIUM_AND_ABOVE"
      }
      rai_filters {
        filter_type      = "DANGEROUS"
        confidence_level = "MEDIUM_AND_ABOVE"
      }
      rai_filters {
        filter_type      = "SEXUALLY_EXPLICIT"
        confidence_level = "MEDIUM_AND_ABOVE"
      }
    }
    pi_and_jailbreak_filter_settings {
      filter_enforcement = "ENABLED"
      confidence_level   = "LOW_AND_ABOVE"
    }
    sdp_settings {
      advanced_config {
        # The id is the full resource name, which Model Armor asks for; `name` is only its last part.
        inspect_template    = google_data_loss_prevention_inspect_template.semana22.id
        deidentify_template = google_data_loss_prevention_deidentify_template.semana22.id
      }
    }
  }
  depends_on = [google_project_service.apis]
}
