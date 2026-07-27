variable "name" {
  type = string
}

variable "kms_key_arn" {
  type = string
}

variable "oidc_provider_arn" {
  type        = string
  description = "EKS cluster's OIDC provider ARN (from modules/eks), for IRSA."
}

variable "tags" {
  type    = map(string)
  default = {}
}
