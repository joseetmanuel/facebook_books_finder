output "media_bucket_name" { value = google_storage_bucket.media.name }
output "spa_bucket_name"   { value = google_storage_bucket.spa.name }
output "spa_bucket_url"    { value = "https://storage.googleapis.com/${google_storage_bucket.spa.name}" }
