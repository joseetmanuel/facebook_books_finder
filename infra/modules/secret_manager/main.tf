resource "google_secret_manager_secret" "secrets" {
  for_each  = toset(var.secret_ids)
  secret_id = each.value
  project   = var.project_id

  replication {
    auto {}
  }
}

# Create placeholder versions so Cloud Run can reference "latest" from day one.
# Real values are written by the deploy script (setup.ps1 step 8), which adds a
# new version that becomes the new "latest" — the placeholder is never used at runtime.
resource "google_secret_manager_secret_version" "placeholder" {
  for_each    = toset(var.secret_ids)
  secret      = google_secret_manager_secret.secrets[each.value].id
  secret_data = "PLACEHOLDER_OVERWRITE_ME"

  # Prevent Terraform from rotating the placeholder on every plan once the real
  # value has been written by the deploy script.
  lifecycle {
    ignore_changes = [secret_data]
  }
}
