variable "name" {
  type        = string
  description = "Base name used to derive resource names."
}

variable "vpc_id" {
  type = string
}

variable "db_subnet_group_name" {
  type        = string
  description = "From modules/vpc's database_subnet_group_name output."
}

variable "eks_node_security_group_id" {
  type        = string
  description = "EKS node security group - the only thing allowed to reach Postgres."
}

variable "kms_key_arn" {
  type        = string
  description = "KMS key for storage encryption (from modules/kms)."
}

variable "postgres_version" {
  type        = string
  description = "Full RDS Postgres engine version. Check currently-supported versions with `aws rds describe-db-engine-versions --engine postgres` before applying - RDS deprecates minor versions over time."
  default     = "17.4"
}

variable "postgres_major_version" {
  type    = string
  default = "17"
}

variable "db_parameter_group_family" {
  type    = string
  default = "postgres17"
}

variable "instance_class" {
  type    = string
  default = "db.r6g.large"
}

variable "allocated_storage_gb" {
  type    = number
  default = 100
}

variable "max_allocated_storage_gb" {
  type        = number
  description = "Ceiling for RDS storage autoscaling."
  default     = 500
}

variable "database_name" {
  type    = string
  default = "docforge"
}

variable "master_username" {
  type    = string
  default = "docforge"
}

variable "multi_az" {
  type        = bool
  description = "Standby replica in a second AZ for automatic failover. Recommended for prod."
  default     = true
}

variable "backup_retention_days" {
  type    = number
  default = 7
}

variable "deletion_protection" {
  type    = bool
  default = true
}

variable "tags" {
  type    = map(string)
  default = {}
}
