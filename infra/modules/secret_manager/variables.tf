variable "project_id" { type = string }
variable "secret_ids"  {
  type    = list(string)
  default = ["GEMINI_API_KEY", "FIREBASE_ADMIN_KEY", "DB_PASSWORD"]
}
