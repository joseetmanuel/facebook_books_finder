variable "project_id" {
  type = string
}
variable "region" {
  type = string
}
variable "api_service_name" {
  type    = string
  default = "api"
}
variable "worker_service_name" {
  type    = string
  default = "worker"
}
variable "notification_channels" {
  type        = list(string)
  default     = []
  description = "List of Cloud Monitoring notification channel IDs"
}
