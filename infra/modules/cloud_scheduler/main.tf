resource "google_cloud_scheduler_job" "canary" {
  name             = "fbf-canary-test"
  schedule         = "0 */12 * * *"
  time_zone        = "America/Mexico_City"
  region           = var.region
  project          = var.project_id
  attempt_deadline = "320s"

  http_target {
    uri         = "${var.worker_url}/internal/canary"
    http_method = "POST"
    oidc_token {
      service_account_email = var.scheduler_sa_email
      audience              = var.worker_url
    }
  }
  retry_config { retry_count = 1 }
}

# worker_rebuild removed -- GitHub API requires a GitHub PAT, not a GCP OAuth/OIDC token.
# Trigger manually: gh workflow run rebuild-worker.yml
