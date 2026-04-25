terraform {
  required_version = ">= 1.6"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
  backend "gcs" {
    # Configurado por workspace: dev o prod
    # terraform init -backend-config=envs/dev/backend.hcl
  }
}
