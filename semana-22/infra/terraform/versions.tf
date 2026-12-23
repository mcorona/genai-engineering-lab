# Week 22: the pins of the second cloud's Terraform. Activity 4 adds the resources ADR 0024 decides.
# The provider's checksums are in .terraform.lock.hcl; semana-22/preparar/versiones.json holds the same pins and
# semana-22/tests/test_preparacion.py compares them.
terraform {
  required_version = "~> 1.17.2"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "= 8.12.0"
    }
  }
}
