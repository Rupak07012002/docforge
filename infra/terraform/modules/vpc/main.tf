# Wraps the community terraform-aws-modules/vpc module rather than
# hand-rolling subnet/route-table wiring - it's the standard, widely
# reviewed way to provision a VPC for EKS.

module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.13"

  name = "${var.name}-vpc"
  cidr = var.vpc_cidr

  azs = var.availability_zones

  public_subnets  = var.public_subnet_cidrs
  private_subnets = var.private_subnet_cidrs
  # Isolated (no NAT route) subnets for RDS/ElastiCache - stateful
  # services never need outbound internet access.
  database_subnets = var.database_subnet_cidrs

  create_database_subnet_group           = true
  create_database_subnet_route_table     = true
  create_database_internet_gateway_route = false

  enable_nat_gateway     = true
  single_nat_gateway     = var.single_nat_gateway
  one_nat_gateway_per_az = !var.single_nat_gateway

  enable_dns_hostnames = true
  enable_dns_support   = true

  # Required for the AWS Load Balancer Controller / EKS to auto-discover
  # subnets for public/internal load balancers.
  public_subnet_tags = merge(var.tags, {
    "kubernetes.io/role/elb"                     = "1"
    "kubernetes.io/cluster/${var.cluster_name}"  = "shared"
  })
  private_subnet_tags = merge(var.tags, {
    "kubernetes.io/role/internal-elb"            = "1"
    "kubernetes.io/cluster/${var.cluster_name}"  = "shared"
  })

  tags = var.tags
}
