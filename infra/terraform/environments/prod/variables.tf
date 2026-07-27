variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "name" {
  type        = string
  description = "Base name for all resources in this environment."
  default     = "docforge-prod"
}

variable "cluster_name" {
  type    = string
  default = "docforge-prod"
}

variable "kubernetes_version" {
  type    = string
  default = "1.31"
}

variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "availability_zones" {
  type    = list(string)
  default = ["us-east-1a", "us-east-1b", "us-east-1c"]
}

variable "public_subnet_cidrs" {
  type    = list(string)
  default = ["10.20.0.0/22", "10.20.4.0/22", "10.20.8.0/22"]
}

variable "private_subnet_cidrs" {
  type    = list(string)
  default = ["10.20.32.0/20", "10.20.48.0/20", "10.20.64.0/20"]
}

variable "database_subnet_cidrs" {
  type    = list(string)
  default = ["10.20.128.0/24", "10.20.129.0/24", "10.20.130.0/24"]
}

variable "single_nat_gateway" {
  type        = bool
  description = "One shared NAT gateway instead of one per AZ. Set false for prod HA."
  default     = false
}

variable "cluster_endpoint_public_access" {
  type    = bool
  default = true
}

variable "rds_instance_class" {
  type    = string
  default = "db.r6g.large"
}

variable "rds_multi_az" {
  type    = bool
  default = true
}

variable "redis_node_type" {
  type    = string
  default = "cache.r6g.large"
}

variable "redis_multi_az" {
  type    = bool
  default = true
}

variable "environment" {
  type    = string
  default = "production"
}
