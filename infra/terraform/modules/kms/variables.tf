variable "name" {
  type        = string
  description = "Used for the key alias (alias/<name>)."
}

variable "tags" {
  type    = map(string)
  default = {}
}
