output "sa_api_email"            { value = google_service_account.sas["api"].email }
output "sa_worker_email"         { value = google_service_account.sas["worker"].email }
output "sa_tasks_invoker_email"  { value = google_service_account.sas["tasks_invoker"].email }
output "sa_scheduler_email"      { value = google_service_account.sas["scheduler"].email }
output "sa_deploy_email"         { value = google_service_account.sas["deploy"].email }
output "wif_provider" {
  value = "projects/${var.project_id}/locations/global/workloadIdentityPools/${google_iam_workload_identity_pool.github.workload_identity_pool_id}/providers/${google_iam_workload_identity_pool_provider.github.workload_identity_pool_provider_id}"
}
