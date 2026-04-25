variable "project_id" {
  type = string
}
variable "region" {
  type    = string
  default = "us-central1"
}
variable "media_bucket_name" {
  type = string
}
variable "worker_service_name" {
  type    = string
  default = "worker"
}
variable "github_repo" {
  type        = string
  description = "owner/repo"
}
