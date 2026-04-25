locals {
  sas = {
    api              = "sa-api"
    worker           = "sa-worker"
    tasks_invoker    = "sa-tasks-invoker"
    scheduler        = "sa-scheduler"
    deploy           = "sa-deploy"
  }
}

resource "google_service_account" "sas" {
  for_each     = local.sas
  account_id   = each.value
  display_name = "FBF ${each.key}"
  project      = var.project_id
}

# sa-api roles
resource "google_project_iam_member" "api_roles" {
  for_each = toset([
    "roles/cloudsql.client",
    "roles/secretmanager.secretAccessor",
    "roles/cloudtasks.enqueuer",
    "roles/iam.serviceAccountTokenCreator",
  ])
  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.sas["api"].email}"
}

resource "google_storage_bucket_iam_member" "api_media_viewer" {
  bucket = var.media_bucket_name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.sas["api"].email}"
}

# sa-worker roles
resource "google_project_iam_member" "worker_roles" {
  for_each = toset([
    "roles/cloudsql.client",
    "roles/secretmanager.secretAccessor",
  ])
  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.sas["worker"].email}"
}

resource "google_storage_bucket_iam_member" "worker_media_admin" {
  bucket = var.media_bucket_name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.sas["worker"].email}"
}

# sa-deploy roles (GitHub Actions)
resource "google_project_iam_member" "deploy_roles" {
  for_each = toset([
    "roles/run.admin",
    "roles/storage.admin",
    "roles/artifactregistry.writer",
  ])
  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.sas["deploy"].email}"
}

# Workload Identity Federation para GitHub Actions
resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "github-pool"
  display_name              = "GitHub Actions Pool"
  project                   = var.project_id
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-provider"
  project                            = var.project_id

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }

  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
  }

  attribute_condition = "attribute.repository == '${var.github_repo}'"
}

resource "google_service_account_iam_binding" "deploy_wif" {
  service_account_id = google_service_account.sas["deploy"].name
  role               = "roles/iam.workloadIdentityUser"
  members = [
    "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository/${var.github_repo}",
  ]
}
