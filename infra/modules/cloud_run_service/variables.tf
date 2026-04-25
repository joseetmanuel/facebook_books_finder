variable "service_name" {
  type = string
}
variable "region" {
  type    = string
  default = "us-central1"
}
variable "project_id" {
  type = string
}
variable "image" {
  type = string
}
variable "service_account_email" {
  type = string
}
variable "min_instances" {
  type    = number
  default = 0
}
variable "max_instances" {
  type    = number
  default = 3
}
variable "cpu" {
  type    = string
  default = "1"
}
variable "memory" {
  type    = string
  default = "512Mi"
}
variable "timeout" {
  type    = string
  default = "60s"
}
variable "cpu_idle" {
  type    = bool
  default = true
}
variable "cpu_boost" {
  type    = bool
  default = false
}
variable "ingress" {
  type    = string
  default = "INGRESS_TRAFFIC_ALL"
}
variable "allow_unauthenticated" {
  type    = bool
  default = false
}
variable "cloudsql_instances" {
  type    = list(string)
  default = []
}
variable "env_vars" {
  type    = map(string)
  default = {}
}
variable "secret_env_vars" {
  type    = map(object({ secret = string, version = string }))
  default = {}
}
