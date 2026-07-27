variable "name" {
  type        = string
  description = "Base name used to derive resource names (e.g. \"docforge-prod\")."
}

variable "cluster_name" {
  type        = string
  description = "EKS cluster name, used for the kubernetes.io/cluster/<name> subnet discovery tags."
}

variable "vpc_cidr" {
  type        = string
  description = "CIDR block for the VPC."
  default     = "10.20.0.0/16"
}

variable "availability_zones" {
  type        = list(string)
  description = "AZs to spread subnets across. 3 recommended for EKS control plane HA."
}

variable "public_subnet_cidrs" {
  type        = list(string)
  description = "CIDRs for public subnets (one per AZ), used by internet-facing load balancers."
}

variable "private_subnet_cidrs" {
  type        = list(string)
  description = "CIDRs for private subnets (one per AZ), used by EKS nodes."
}

variable "database_subnet_cidrs" {
  type        = list(string)
  description = "CIDRs for isolated database subnets (one per AZ), used by RDS/ElastiCache."
}

variable "single_nat_gateway" {
  type        = bool
  description = "Use one shared NAT gateway instead of one per AZ. Cheaper; less resilient to an AZ outage."
  default     = false
}

variable "tags" {
  type        = map(string)
  description = "Tags applied to all VPC resources."
  default     = {}
}
