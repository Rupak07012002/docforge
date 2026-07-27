module "kms" {
  source = "../../modules/kms"

  name = var.name
  tags = local.common_tags
}

module "vpc" {
  source = "../../modules/vpc"

  name                   = var.name
  cluster_name           = var.cluster_name
  vpc_cidr               = var.vpc_cidr
  availability_zones     = var.availability_zones
  public_subnet_cidrs    = var.public_subnet_cidrs
  private_subnet_cidrs   = var.private_subnet_cidrs
  database_subnet_cidrs  = var.database_subnet_cidrs
  single_nat_gateway     = var.single_nat_gateway
  tags                   = local.common_tags
}

module "eks" {
  source = "../../modules/eks"

  cluster_name                   = var.cluster_name
  kubernetes_version              = var.kubernetes_version
  vpc_id                          = module.vpc.vpc_id
  private_subnet_ids              = module.vpc.private_subnet_ids
  cluster_endpoint_public_access  = var.cluster_endpoint_public_access
  kms_key_arn                     = module.kms.key_arn
  tags                             = local.common_tags
}

module "rds" {
  source = "../../modules/rds"

  name                        = var.name
  vpc_id                      = module.vpc.vpc_id
  db_subnet_group_name        = module.vpc.database_subnet_group_name
  eks_node_security_group_id  = module.eks.node_security_group_id
  kms_key_arn                 = module.kms.key_arn
  instance_class               = var.rds_instance_class
  multi_az                     = var.rds_multi_az
  tags                          = local.common_tags
}

module "elasticache" {
  source = "../../modules/elasticache"

  name                         = var.name
  vpc_id                       = module.vpc.vpc_id
  database_subnet_ids           = module.vpc.database_subnet_ids
  eks_node_security_group_id    = module.eks.node_security_group_id
  kms_key_arn                   = module.kms.key_arn
  node_type                      = var.redis_node_type
  multi_az                       = var.redis_multi_az
  tags                            = local.common_tags
}

module "s3" {
  source = "../../modules/s3"

  name               = var.name
  kms_key_arn        = module.kms.key_arn
  oidc_provider_arn  = module.eks.oidc_provider_arn
  tags                = local.common_tags
}

module "external_secrets" {
  source = "../../modules/external-secrets"

  name               = var.name
  kms_key_arn        = module.kms.key_arn
  oidc_provider_arn  = module.eks.oidc_provider_arn
  tags                = local.common_tags
}
