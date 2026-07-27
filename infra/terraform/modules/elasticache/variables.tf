variable "name" {
  type = string
}

variable "vpc_id" {
  type = string
}

variable "database_subnet_ids" {
  type        = list(string)
  description = "Isolated subnets (from modules/vpc's database_subnet_ids output)."
}

variable "eks_node_security_group_id" {
  type = string
}

variable "kms_key_arn" {
  type = string
}

variable "redis_engine_version" {
  type    = string
  default = "7.1"
}

variable "node_type" {
  type    = string
  default = "cache.r6g.large"
}

variable "multi_az" {
  type        = bool
  description = "Automatic failover across 2+ nodes. Recommended for prod."
  default     = true
}

variable "num_cache_clusters" {
  type        = number
  description = "Total nodes (primary + replicas) when multi_az is true."
  default     = 2
}

variable "tags" {
  type    = map(string)
  default = {}
}
