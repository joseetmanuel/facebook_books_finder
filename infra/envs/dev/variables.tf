variable "project_id" {
  type = string
}
variable "db_password" {
  type      = string
  sensitive = true
}
variable "github_repo" {
  type    = string
  default = "joseetmanuel/facebook_books_finder"
}





















