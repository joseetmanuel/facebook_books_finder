locals {
  env        = "dev"
  project_id = var.project_id
  region     = "us-central1"
  # Placeholder image used on first apply — CI/CD takes over after that
  placeholder = "us-docker.pkg.dev/cloudrun/container/hello:latest"
}

provider "google" {
  project               = local.project_id
  region                = local.region
  user_project_override = true
  billing_project       = local.project_id
}

# ── Enable required APIs ───────────────────────────────────────────────────────
resource "google_project_service" "apis" {
  for_each = toset([
    "run.googleapis.com",
    "sqladmin.googleapis.com",
    "storage.googleapis.com",
    "secretmanager.googleapis.com",
    "cloudtasks.googleapis.com",
    "cloudscheduler.googleapis.com",
    "artifactregistry.googleapis.com",
    "iam.googleapis.com",
    "iamcredentials.googleapis.com",
    "cloudresourcemanager.googleapis.com",
    "monitoring.googleapis.com",
    "logging.googleapis.com",
    "firebase.googleapis.com",
    "identitytoolkit.googleapis.com",
  ])
  service            = each.value
  disable_on_destroy = false
}

# ── Artifact Registry ──────────────────────────────────────────────────────────
resource "google_artifact_registry_repository" "images" {
  depends_on    = [google_project_service.apis]
  location      = local.region
  repository_id = "fbf-images"
  format        = "DOCKER"
  project       = local.project_id
  description   = "Facebook Books Finder Docker images"
}

# ── Storage ────────────────────────────────────────────────────────────────────
module "storage" {
  source        = "../../modules/cloud_storage"
  project_id    = local.project_id
  region        = local.region
  force_destroy = true
  depends_on    = [google_project_service.apis]
}

# ── Cloud SQL ──────────────────────────────────────────────────────────────────
module "sql" {
  source              = "../../modules/cloud_sql"
  name_prefix         = "fbf-${local.env}"
  region              = local.region
  db_password         = var.db_password
  deletion_protection = false
  depends_on          = [google_project_service.apis]
}

# ── Secret Manager ─────────────────────────────────────────────────────────────
module "secrets" {
  source     = "../../modules/secret_manager"
  project_id = local.project_id
  secret_ids = [
    "GEMINI_API_KEY",
    "DATABASE_URL",
    "DB_PASSWORD",
  ]
  depends_on = [google_project_service.apis]
}

# ── IAM + Workload Identity Federation ────────────────────────────────────────
module "iam" {
  source              = "../../modules/iam"
  project_id          = local.project_id
  region              = local.region
  media_bucket_name   = module.storage.media_bucket_name
  github_repo         = var.github_repo
  depends_on          = [google_project_service.apis, module.storage]
}

# ── Cloud Run: Worker (created before API so we get its URL) ──────────────────
module "worker" {
  source                = "../../modules/cloud_run_service"
  service_name          = "worker"
  project_id            = local.project_id
  region                = local.region
  image                 = local.placeholder
  service_account_email = module.iam.sa_worker_email
  min_instances         = 0
  max_instances         = 40
  cpu                   = "2"
  memory                = "4Gi"
  timeout               = "1800s"
  cpu_idle              = false
  cpu_boost             = true
  ingress               = "INGRESS_TRAFFIC_INTERNAL_ONLY"
  allow_unauthenticated = false
  cloudsql_instances    = [module.sql.connection_name]
  env_vars = {
    ENVIRONMENT    = local.env
    GCS_BUCKET     = module.storage.media_bucket_name
    GCP_PROJECT_ID = local.project_id
    GCP_REGION     = local.region
  }
  secret_env_vars = {
    GEMINI_API_KEY = { secret = "GEMINI_API_KEY", version = "latest" }
    DATABASE_URL   = { secret = "DATABASE_URL",   version = "latest" }
  }
  depends_on = [module.iam, module.sql, module.secrets, google_artifact_registry_repository.images]
}

# ── Cloud Run: API ─────────────────────────────────────────────────────────────
module "api" {
  source                = "../../modules/cloud_run_service"
  service_name          = "api"
  project_id            = local.project_id
  region                = local.region
  image                 = local.placeholder
  service_account_email = module.iam.sa_api_email
  min_instances         = 0
  max_instances         = 3
  cpu                   = "1"
  memory                = "512Mi"
  timeout               = "60s"
  allow_unauthenticated = true
  cloudsql_instances    = [module.sql.connection_name]
  env_vars = {
    ENVIRONMENT    = local.env
    GCS_BUCKET     = module.storage.media_bucket_name
    GCP_PROJECT_ID = local.project_id
    GCP_REGION     = local.region
    WORKER_URL     = module.worker.url
    TASKS_SA_EMAIL = module.iam.sa_tasks_invoker_email
  }
  secret_env_vars = {
    GEMINI_API_KEY = { secret = "GEMINI_API_KEY", version = "latest" }
    DATABASE_URL   = { secret = "DATABASE_URL",   version = "latest" }
  }
  depends_on = [module.iam, module.sql, module.secrets, module.worker]
}

# ── Cloud Scheduler ────────────────────────────────────────────────────────────
module "scheduler" {
  source             = "../../modules/cloud_scheduler"
  region             = local.region
  project_id         = local.project_id
  worker_url         = module.worker.url
  scheduler_sa_email = module.iam.sa_scheduler_email
  depends_on         = [module.worker, module.iam]
}

# ── Cloud Run IAM: allow tasks-invoker + scheduler to invoke worker ──────────────
# These are defined here (not in the IAM module) to break the cycle:
# module.worker needs module.iam (SA email), module.iam must NOT need module.worker.
resource "google_cloud_run_service_iam_member" "tasks_invoker" {
  location   = local.region
  project    = local.project_id
  service    = module.worker.name
  role       = "roles/run.invoker"
  member     = "serviceAccount:${module.iam.sa_tasks_invoker_email}"
  depends_on = [module.worker, module.iam]
}

resource "google_cloud_run_service_iam_member" "scheduler_invoker" {
  location   = local.region
  project    = local.project_id
  service    = module.worker.name
  role       = "roles/run.invoker"
  member     = "serviceAccount:${module.iam.sa_scheduler_email}"
  depends_on = [module.worker, module.iam]
}

# ── Cloud Monitoring ───────────────────────────────────────────────────────────
module "monitoring" {
  source     = "../../modules/monitoring"
  project_id = local.project_id
  region     = local.region
  depends_on = [google_project_service.apis]
}

# ── Outputs ───────────────────────────────────────────────────────────────────
output "api_url"             { value = module.api.url }
output "worker_url"          { value = module.worker.url }
output "media_bucket"        { value = module.storage.media_bucket_name }
output "spa_bucket"          { value = module.storage.spa_bucket_name }
output "sql_connection_name" { value = module.sql.connection_name }
output "artifact_registry"   { value = "${local.region}-docker.pkg.dev/${local.project_id}/fbf-images" }
output "sa_deploy_email"     { value = module.iam.sa_deploy_email }
output "sa_api_email"        { value = module.iam.sa_api_email }
output "wif_provider"        { value = module.iam.wif_provider }
