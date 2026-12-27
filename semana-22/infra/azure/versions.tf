# Week 22, activity 8: the pins of the Azure design. semana-22/preparar/versiones.json holds the same ones, and the provider's
# checksums are in .terraform.lock.hcl.
terraform {
  required_version = "~> 1.17.2"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "= 5.16.0"
    }
  }
}
