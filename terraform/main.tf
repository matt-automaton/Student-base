# ==============================================================================
# StudentBase — Infraestructura como Código (IaC) en Azure
# ==============================================================================
# Este script de Terraform aprovisiona el recurso de Azure Static Web Apps
# para alojar el frontend (React 19 / Vite) en la nube de Azure de forma gratuita.
# ==============================================================================

terraform {
  required_version = ">= 1.5.0"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.90"
    }
  }
}

provider "azurerm" {
  features {}
}

# 1. Grupo de Recursos para StudentBase
resource "azurerm_resource_group" "rg" {
  name     = var.resource_group_name
  location = var.location
  tags = {
    Environment = "Production"
    Project     = "StudentBase"
    Architecture = "Hybrid-Cloud-OnPremise"
  }
}

# 2. Azure Static Web App (Tier Gratuito)
resource "azurerm_static_web_app" "frontend" {
  name                = var.app_name
  resource_group_name = azurerm_resource_group.rg.name
  location            = var.location
  sku_tier            = "Free"
  sku_size            = "Free"

  tags = {
    Environment = "Production"
    Project     = "StudentBase"
  }
}

# ==============================================================================
# Variables
# ==============================================================================

variable "resource_group_name" {
  type        = string
  default     = "rg-studentbase-prod"
  description = "Nombre del Resource Group en Azure"
}

variable "location" {
  type        = string
  default     = "eastus2"
  description = "Región de Azure (eastus2, brazilsouth, etc.)"
}

variable "app_name" {
  type        = string
  default     = "studentbase-web-app"
  description = "Nombre del recurso Azure Static Web App"
}

# ==============================================================================
# Outputs
# ==============================================================================

output "static_web_app_url" {
  value       = "https://${azurerm_static_web_app.frontend.default_host_name}"
  description = "URL pública del Frontend en Azure"
}

output "api_key_instructions" {
  value       = "Obtén el token de despliegue con: az staticwebapp secrets list --name ${var.app_name} --query properties.apiKey -o tsv"
  description = "Comando para obtener el token que debe ir en el Secret AZURE_STATIC_WEB_APPS_API_TOKEN de GitHub"
}
