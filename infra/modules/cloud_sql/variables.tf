variable "name_prefix" {
  type = string
}
variable "region" {
  type    = string
  default = "us-central1"
}
variable "db_name" {
  type    = string
  default = "fbf"
}
variable "db_user" {
  type    = string
  default = "fbf"
}
variable "db_password" {
  type      = string
  sensitive = true
}
variable "deletion_protection" {
  type    = bool
  default = false
}
