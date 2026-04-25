locals {
  env        = "prod"
  project_id = var.project_id
  region     = "us-central1"
}

provider "google" {
  project = local.project_id
  region  = local.region
}

module "storage" {
  source      = "../../modules/cloud_storage"
  project_id  = local.project_id
  region      = local.region
  force_destroy = false
}

module "sql" {
  source              = "../../modules/cloud_sql"
  name_prefix         = "fbf-${local.env}"
  region              = local.region
  db_password         = var.db_password
  deletion_protection = false
}

module "secrets" {
  source     = "../../modules/secret_manager"
  project_id = local.project_id
}

module "iam" {
  source              = "../../modules/iam"
  project_id          = local.project_id
  region              = local.region
  media_bucket_name   = module.storage.media_bucket_name
  github_repo         = var.github_repo
}

module "api" {
  source                = "../../modules/cloud_run_service"
  service_name          = "api"
  project_id            = local.project_id
  region                = local.region
  image                 = "${local.region}-docker.pkg.dev/${local.project_id}/fbf-images/api:latest"
  service_account_email = module.iam.sa_api_email
  min_instances         = 0
  max_instances         = 3
  cpu                   = "1"
  memory                = "512Mi"
  timeout               = "60s"
  env_vars = {
    ENVIRONMENT     = local.env
    GCS_BUCKET      = module.storage.media_bucket_name
    CLOUD_SQL_CONN  = module.sql.connection_name
    WORKER_URL      = module.worker.url
  }
  secret_env_vars = {
    GEMINI_API_KEY    = { secret = "GEMINI_API_KEY",    version = "latest" }
    FIREBASE_ADMIN_KEY = { secret = "FIREBASE_ADMIN_KEY", version = "latest" }
    DB_PASSWORD       = { secret = "DB_PASSWORD",       version = "latest" }
  }
}

module "worker" {
  source                = "../../modules/cloud_run_service"
  service_name          = "worker"
  project_id            = local.project_id
  region                = local.region
  image                 = "${local.region}-docker.pkg.dev/${local.project_id}/fbf-images/worker:latest"
  service_account_email = module.iam.sa_worker_email
  min_instances         = 0
  max_instances         = 40
  cpu                   = "2"
  memory                = "4Gi"
  timeout               = "1800s"
  cpu_idle              = false
  cpu_boost             = true
  ingress               = "INGRESS_TRAFFIC_INTERNAL_ONLY"
  env_vars = {
    ENVIRONMENT    = local.env
    GCS_BUCKET     = module.storage.media_bucket_name
    CLOUD_SQL_CONN = module.sql.connection_name
  }
  secret_env_vars = {
    GEMINI_API_KEY    = { secret = "GEMINI_API_KEY",    version = "latest" }
    FIREBASE_ADMIN_KEY = { secret = "FIREBASE_ADMIN_KEY", version = "latest" }
    DB_PASSWORD       = { secret = "DB_PASSWORD",       version = "latest" }
  }
}

module "scheduler" {
  source               = "../../modules/cloud_scheduler"
  region               = local.region
  project_id           = local.project_id
  worker_url           = module.worker.url
  scheduler_sa_email   = module.iam.sa_scheduler_email
  github_repo          = var.github_repo
}

module "monitoring" {
  source     = "../../modules/monitoring"
  project_id = local.project_id
  region     = local.region
}
