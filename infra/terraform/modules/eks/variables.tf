variable "cluster_name" {
  type        = string
  description = "EKS cluster name."
}

variable "kubernetes_version" {
  type        = string
  description = "EKS control plane Kubernetes version."
  default     = "1.31"
}

variable "vpc_id" {
  type        = string
  description = "VPC to deploy the cluster into (from modules/vpc)."
}

variable "private_subnet_ids" {
  type        = list(string)
  description = "Private subnets for nodes and the cluster ENIs (from modules/vpc)."
}

variable "cluster_endpoint_public_access" {
  type        = bool
  description = "Whether the EKS API server endpoint is reachable from outside the VPC. Off in a real prod setup that has a bastion/VPN into the VPC; on by default here so `kubectl`/Argo CD can reach it without extra network plumbing."
  default     = true
}

variable "kms_key_arn" {
  type        = string
  description = "KMS key ARN used to encrypt Kubernetes Secrets at rest (from modules/kms)."
}

variable "general_node_instance_types" {
  type        = list(string)
  default     = ["m6i.large"]
}

variable "general_node_min_size" {
  type    = number
  default = 2
}

variable "general_node_max_size" {
  type    = number
  default = 6
}

variable "general_node_desired_size" {
  type    = number
  default = 3
}

variable "spot_node_instance_types" {
  type        = list(string)
  description = "Multiple instance types improve Spot availability."
  default     = ["m6i.large", "m6a.large", "m5.large"]
}

variable "spot_node_min_size" {
  type    = number
  default = 0
}

variable "spot_node_max_size" {
  type    = number
  default = 10
}

variable "spot_node_desired_size" {
  type    = number
  default = 2
}

variable "tags" {
  type    = map(string)
  default = {}
}
